from satisfy.resource import Resource
from satisfy.task import Task
from satisfy.task_info import TaskInfo


class ExecutionGraph:
    def __init__(self, tasks: dict[str, Task], resources: dict[str, Resource]):
        """Initialize an execution graph from solved schedule.

        Args:
            tasks: Reference to original tasks
            resources: Resources available
        """
        self.tasks = tasks
        self.resources = resources
        self.completed_tasks: set[str] = set()
        self.resource_usage_by_task: dict[str, dict[str, float]] = {
            task_id: task.resource_usage for task_id, task in tasks.items()
        }

    def get_ready_tasks(self) -> list[str]:
        """Get tasks that can start now.

        Returns:
            List of task IDs that:
            1. Have all dependencies satisfied (completed)
            2. Have sufficient resources available

        Note:
            Resource availability is tracked based on completed tasks.
        """
        ready = []

        for task_id, task in self.tasks.items():
            if task_id in self.completed_tasks:
                continue

            # Check if all dependencies are completed
            deps_met = all(
                dep_id in self.completed_tasks for dep_id in task.dependencies
            )
            if not deps_met:
                continue

            # Check resource availability
            if self._has_sufficient_resources(task):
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
