from ortools.sat.python import cp_model

from satisfy.exceptions import SchedulerError
from satisfy.execution_graph import ExecutionGraph
from satisfy.resource import Resource
from satisfy.task import Task


class Graph:
    def __init__(self):
        """Initialize an empty constraint graph."""
        self.tasks: dict[str, Task] = {}
        self.resources: dict[str, Resource] = {}
        self.mutex_groups: dict[int, list[str]] = {}
        self._next_mutex_group_id: int = 0

    def add_task(self, id: str, duration: float) -> Task:
        """Create and register a new task.

        Args:
            id: Unique identifier for the task
            duration: How long the task takes to execute

        Returns:
            Task object for further constraint definition

        Raises:
            ValueError: If task ID already exists
        """
        if id in self.tasks:
            raise ValueError(f"Task with id '{id}' already exists")

        task = Task(self, id, duration)
        self.tasks[id] = task
        return task

    def _add_mutex_group(self, *task_ids: str) -> int:
        """Add a mutex constraint group for tasks.

        Args:
            task_ids: Task IDs that are mutually exclusive

        Returns:
            The mutex group ID
        """
        group_id = self._next_mutex_group_id
        self._next_mutex_group_id += 1
        self.mutex_groups[group_id] = list(task_ids)
        return group_id

    def _register_resource(self, resource: Resource) -> None:
        """Register a resource with the graph.

        Args:
            resource: Resource to register
        """
        if resource.id not in self.resources:
            self.resources[resource.id] = resource

    def solve(self) -> ExecutionGraph:
        """Compute an optimal schedule.

        Finds a schedule that:
        1. Satisfies all dependency constraints
        2. Satisfies all mutex constraints
        3. Satisfies all resource constraints
        4. Minimizes total execution duration

        Returns:
            ExecutionGraph that can be queried during execution

        Raises:
            ValueError: If a task requests more than resource.limit
            SchedulerError: If no feasible schedule exists
            RuntimeError: If circular dependencies are detected
        """
        # Handle empty graph case
        if not self.tasks:
            return ExecutionGraph(tasks={}, resources=self.resources)

        # Step 1: Pre-validation
        self._validate_resource_limits()
        self._detect_circular_dependencies()

        # Step 2: Initialize OR-Tools model
        model = cp_model.CpModel()

        # Step 3: Scale values to integers
        SCALING_FACTOR = 100

        # Step 4: Create interval variables for each task
        intervals: dict[str, cp_model.IntVar] = {}
        task_ends: dict[str, cp_model.IntVar] = {}

        for task in self.tasks.values():
            duration_scaled = int(task.duration * SCALING_FACTOR)
            max_time = int(
                sum(t.duration for t in self.tasks.values()) * SCALING_FACTOR
            )

            start_var = model.NewIntVar(0, max_time, f"start_{task.id}")
            end_var = model.NewIntVar(0, max_time + duration_scaled, f"end_{task.id}")

            interval_var = model.NewIntervalVar(
                start=start_var,
                size=duration_scaled,
                end=end_var,
                name=f"interval_{task.id}",
            )

            intervals[task.id] = interval_var
            task_ends[task.id] = end_var

        # Step 5: Add precedence constraints (dependencies)
        for task in self.tasks.values():
            for dep_id in task.dependencies:
                # Task must start after dependency ends
                model.Add(intervals[task.id].StartExpr() >= task_ends[dep_id])

        # Step 6: Add no-overlap constraints (mutexes)
        for mutex_group in self.mutex_groups.values():
            intervals_in_group = [intervals[task_id] for task_id in mutex_group]
            model.AddNoOverlap(intervals_in_group)

        # Step 7: Add cumulative constraints (resources)
        for resource in self.resources.values():
            task_intervals: list[cp_model.IntervalVar] = []
            task_demands: list[int] = []

            for task in self.tasks.values():
                if resource.id in task.resource_usage:
                    task_intervals.append(intervals[task.id])
                    demand_scaled = int(
                        task.resource_usage[resource.id] * SCALING_FACTOR
                    )
                    task_demands.append(demand_scaled)

            if task_intervals:
                capacity_scaled = int(resource.limit * SCALING_FACTOR)
                model.AddCumulative(
                    intervals=task_intervals,
                    demands=task_demands,
                    capacity=capacity_scaled,
                )

        # Step 8: Set objective (minimize makespan)
        all_ends = list(task_ends.values())
        makespan = model.NewIntVar(0, 10000000, "makespan")
        model.AddMaxEquality(makespan, all_ends)
        model.Minimize(makespan)

        # Step 9: Solve the model
        solver = cp_model.CpSolver()
        status = solver.Solve(model)

        # Step 10: Validate solver status
        if status not in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
            raise SchedulerError(f"Cannot schedule tasks: {solver.StatusName(status)}")

        # Step 11: Build and return ExecutionGraph
        return ExecutionGraph(
            tasks=self.tasks, resources=self.resources, mutex_groups=self.mutex_groups
        )

    def _validate_resource_limits(self) -> None:
        """Validate that no task requests more than resource limit.

        Raises:
            ValueError: If a task requests more than resource.limit
        """
        for resource in self.resources.values():
            for task in self.tasks.values():
                if resource.id in task.resource_usage:
                    if task.resource_usage[resource.id] > resource.limit:
                        raise ValueError(
                            f"Task '{task.id}' requests more than resource limit "
                            f"({task.resource_usage[resource.id]} > {resource.limit})"
                        )

    def _detect_circular_dependencies(self) -> None:
        """Detect circular dependencies using DFS.

        Raises:
            RuntimeError: If circular dependencies are detected
        """
        WHITE, GRAY, BLACK = 0, 1, 2
        color: dict[str, int] = {task_id: WHITE for task_id in self.tasks}

        def dfs(task_id: str) -> None:
            if color[task_id] == GRAY:
                raise RuntimeError("circular dependencies detected")

            if color[task_id] == BLACK:
                return

            color[task_id] = GRAY

            for dep_id in self.tasks[task_id].dependencies:
                if dep_id in self.tasks:
                    dfs(dep_id)

            color[task_id] = BLACK

        for task_id in self.tasks:
            dfs(task_id)
