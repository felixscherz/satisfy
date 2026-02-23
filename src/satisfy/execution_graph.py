import json

from satisfy.resource import Resource
from satisfy.task import Task
from satisfy.task_info import TaskInfo


class ExecutionGraph:
    def __init__(
        self,
        tasks: dict[str, Task],
        resources: dict[str, Resource],
        mutex_groups: dict[int, list[str]] | None = None,
        additional_dependencies: dict[str, list[str]] | None = None,
        dependency_metadata: dict[str, dict[str, str]] | None = None,
    ):
        """Initialize an execution graph from solved schedule.

        Args:
            tasks: Reference to original tasks
            resources: Resources available
            mutex_groups: Mutex constraint groups mapping group_id to list of task_ids
            additional_dependencies: Combined resource-based and mutex-based ordering
                from solver that ensures constraints are satisfied without runtime tracking
            dependency_metadata: Maps task_id -> {dep_id: "resource" | "mutex"} for
                tracking which constraint created each additional dependency
        """
        self.tasks = tasks
        self.resources = resources
        self.mutex_groups = mutex_groups or {}
        self.additional_dependencies = additional_dependencies or {}
        self.dependency_metadata = dependency_metadata or {}
        self.completed_tasks: set[str] = set()
        self.resource_usage_by_task: dict[str, dict[str, float]] = {
            task_id: task.resource_usage for task_id, task in tasks.items()
        }

    def get_ready_tasks(self) -> list[str]:
        """Get tasks that can start now.

        Returns tasks that can safely execute together without violating resource
        constraints. This is achieved by checking both explicit dependencies and
        additional resource-based dependencies.

        Returns:
            List of task IDs that:
            1. Have all explicit dependencies satisfied (completed)
            2. Have all additional resource dependencies satisfied
            3. Can run together without exceeding resource limits

        Note:
            No runtime resource tracking is needed - the additional dependencies
            guarantee resource satisfaction when followed.
        """
        ready = []

        for task_id, task in self.tasks.items():
            if task_id in self.completed_tasks:
                continue

            deps_met = all(
                dep_id in self.completed_tasks for dep_id in task.dependencies
            )
            if not deps_met:
                continue

            additional_deps_met = all(
                dep_id in self.completed_tasks
                for dep_id in self.additional_dependencies.get(task_id, [])
            )
            if not additional_deps_met:
                continue

            ready.append(task_id)

        return ready

    def mark_complete(self, task_id: str) -> None:
        """Mark a task as completed.

        Frees the resources consumed by the task and unlocks
        dependent tasks.

        Args:
            task_id: The ID of the task to mark complete

        Raises:
            ValueError: If task_id is not found
            RuntimeError: If task has dependencies not completed
        """
        if task_id not in self.tasks:
            raise ValueError(f"Task '{task_id}' not found")

        task = self.tasks[task_id]

        # Check if all dependencies are completed
        for dep_id in task.dependencies:
            if dep_id not in self.completed_tasks:
                raise RuntimeError(
                    f"Task '{task_id}' has dependencies not completed: {dep_id}"
                )

        self.completed_tasks.add(task_id)

    def get_task_info(self, task_id: str) -> TaskInfo:
        """Get information about a task.

        Args:
            task_id: The ID of the task

        Returns:
            TaskInfo with details (duration, resources, etc.)

        Raises:
            ValueError: If task_id is not found
        """
        if task_id not in self.tasks:
            raise ValueError(f"Task '{task_id}' not found")

        task = self.tasks[task_id]
        return TaskInfo(
            id=task.id,
            duration=task.duration,
            resource_requirements=task.resource_usage.copy(),
            dependencies=task.dependencies.copy(),
        )

    def _has_sufficient_resources(self, task: Task) -> bool:
        """Check if task has sufficient resources available.

        Args:
            task: Task to check

        Returns:
            True if sufficient resources are available
        """
        for resource_id, amount in task.resource_usage.items():
            if resource_id not in self.resources:
                return False

            resource_limit = self.resources[resource_id].limit

            if amount > resource_limit:
                return False

        return True

    def to_dict(self) -> dict:
        """Convert execution graph to a serializable dictionary.

        Returns:
            Dictionary containing all plan data without execution state.
            Format:
            {
                "version": "1.0",
                "resources": {"resource_id": {"limit": float}},
                "tasks": {
                    "task_id": {
                        "duration": float,
                        "dependencies": ["dep_id1", ...],
                        "resource_usage": {"resource_id": float}
                    }
                },
                "mutex_groups": [["task1", "task2"], ...],
                "additional_dependencies": {"task_id": ["dep_id1", ...]},
                "dependency_metadata": {"task_id": {"dep_id": "resource|mutex"}}
            }
        """
        return {
            "version": "1.0",
            "resources": {
                resource_id: {"limit": resource.limit}
                for resource_id, resource in self.resources.items()
            },
            "tasks": {
                task_id: {
                    "duration": task.duration,
                    "dependencies": task.dependencies.copy(),
                    "resource_usage": task.resource_usage.copy(),
                }
                for task_id, task in self.tasks.items()
            },
            "mutex_groups": list(self.mutex_groups.values()),
            "additional_dependencies": self.additional_dependencies,
            "dependency_metadata": self.dependency_metadata,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ExecutionGraph":
        """Create an ExecutionGraph from a serialized dictionary.

        Args:
            data: Serialized dictionary from to_dict()

        Returns:
            New ExecutionGraph instance

        Raises:
            ValueError: If data format is invalid or version is unsupported
        """
        if "version" not in data:
            raise ValueError("Missing version in serialized data")

        if data["version"] != "1.0":
            raise ValueError(f"Unsupported version: {data['version']}")

        if "resources" not in data or "tasks" not in data:
            raise ValueError("Missing resources or tasks in serialized data")

        resources = {
            resource_id: Resource(id=resource_id, limit=resource_data["limit"])
            for resource_id, resource_data in data["resources"].items()
        }

        tasks: dict[str, Task] = {}
        mutex_groups: dict[int, list[str]] = {}
        task_to_mutex_groups: dict[str, list[int]] = {}

        for mutex_idx, mutex_group in enumerate(data.get("mutex_groups", [])):
            mutex_groups[mutex_idx] = mutex_group
            for task_id in mutex_group:
                if task_id not in task_to_mutex_groups:
                    task_to_mutex_groups[task_id] = []
                task_to_mutex_groups[task_id].append(mutex_idx)

        for task_id, task_data in data["tasks"].items():
            task = Task.__new__(Task)
            task.id = task_id
            task.duration = task_data["duration"]
            task.dependencies = task_data["dependencies"].copy()
            task.resource_usage = task_data["resource_usage"].copy()
            task.mutex_groups = task_to_mutex_groups.get(task_id, []).copy()
            tasks[task_id] = task

        additional_dependencies = data.get("additional_dependencies", {})
        dependency_metadata = data.get("dependency_metadata", {})

        return cls(
            tasks=tasks,
            resources=resources,
            mutex_groups=mutex_groups,
            additional_dependencies=additional_dependencies,
            dependency_metadata=dependency_metadata,
        )

    def to_json(self) -> str:
        """Convert execution graph to JSON string.

        Returns:
            JSON string representation of the execution plan
        """
        return json.dumps(self.to_dict(), indent=2)

    @classmethod
    def from_json(cls, json_str: str) -> "ExecutionGraph":
        """Create an ExecutionGraph from a JSON string.

        Args:
            json_str: JSON string from to_json()

        Returns:
            New ExecutionGraph instance

        Raises:
            ValueError: If JSON is invalid or data format is incorrect
        """
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON: {e}") from e

        return cls.from_dict(data)
