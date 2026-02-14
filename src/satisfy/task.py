from typing import TYPE_CHECKING

from satisfy.resource import Resource

if TYPE_CHECKING:
    from satisfy.graph import Graph


class Task:
    def __init__(self, graph: "Graph", id: str, duration: float):
        """Initialize a task.

        Args:
            graph: The Graph this task belongs to
            id: Unique identifier for this task
            duration: How long the task takes to execute
        """
        self.id = id
        self.duration = duration
        self.graph = graph
        self.dependencies: list[str] = []
        self.mutex_groups: list[int] = []
        self.resource_usage: dict[str, float] = {}

    def depends_on(self, task: "Task") -> "Task":
        """Add a dependency constraint.

        This task cannot start until `task` completes.
        Returns self for method chaining.
        """
        self.dependencies.append(task.id)
        return self

    def mutually_exclusive_with(self, task: "Task") -> "Task":
        """Add a mutex constraint.

        This task and `task` cannot run at the same time.
        Returns self for method chaining.
        """
        mutex_group_id = self.graph._add_mutex_group(self.id, task.id)
        self.mutex_groups.append(mutex_group_id)
        task.mutex_groups.append(mutex_group_id)
        return self

    def uses(self, resource: Resource, amount: float) -> "Task":
        """Declare resource usage.

        This task consumes `amount` of `resource` while running.
        The resource is released when the task completes.
        No validation happens here - validation occurs at solve time.
        Returns self for method chaining.
        """
        self.resource_usage[resource.id] = amount
        self.graph._register_resource(resource)
        return self
