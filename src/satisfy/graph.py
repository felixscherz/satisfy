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

        # Step 4: Transform durations for unique end times
        transformed_durations = self._transform_durations()

        # Step 5: Create interval variables for each task
        intervals: dict[str, cp_model.IntervalVar] = {}
        task_ends: dict[str, cp_model.IntVar] = {}

        for task in self.tasks.values():
            duration_scaled = int(transformed_durations[task.id] * SCALING_FACTOR)
            max_time = int(sum(transformed_durations.values()) * SCALING_FACTOR)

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

        # Step 11: Extract resource-based dependencies
        resource_deps = self._extract_resource_based_dependencies(
            solver, intervals, task_ends
        )

        # Step 12: Extract mutex-based dependencies
        mutex_deps = self._extract_mutex_based_dependencies(
            solver, intervals, task_ends
        )

        # Step 13: Merge dependencies without duplicates
        additional_dependencies = {**resource_deps}
        for task_id, deps in mutex_deps.items():
            if task_id not in additional_dependencies:
                additional_dependencies[task_id] = []
            additional_dependencies[task_id].extend(
                d for d in deps if d not in additional_dependencies[task_id]
            )

        # Step 14: Extract dependency metadata
        dependency_metadata = self._extract_dependency_metadata(
            resource_deps, mutex_deps
        )

        # Step 15: Build and return ExecutionGraph
        return ExecutionGraph(
            tasks=self.tasks,
            resources=self.resources,
            mutex_groups=self.mutex_groups,
            additional_dependencies=additional_dependencies,
            dependency_metadata=dependency_metadata,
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

    def _transform_durations(self) -> dict[str, float]:
        """Transform durations to ensure unique end times.

        Uses micro-offset approach for minimal distortion.
        Each task gets a tiny unique offset to ensure
        no duration is representable as sum of others.

        Returns:
            Dictionary mapping task_id to transformed duration
        """
        epsilon = 0.001
        transformed = {}

        for i, (task_id, task) in enumerate(self.tasks.items()):
            transformed[task_id] = task.duration + (i * epsilon)

        return transformed

    def _extract_resource_based_dependencies(
        self,
        solver: cp_model.CpSolver,
        intervals: dict[str, cp_model.IntervalVar],
        task_ends: dict[str, cp_model.IntVar],
    ) -> dict[str, list[str]]:
        """Extract and create additional dependencies from solved schedule.

        Analyzes OR-Tools solution to find tasks that are ordered
        due to resource constraints (not explicit dependencies or mutexes).
        These additional dependencies are added to the execution graph
        to guarantee resource satisfaction without runtime tracking.

        Args:
            solver: OR-Tools CpSolver instance
            intervals: Dictionary of task_id to IntervalVar
            task_ends: Dictionary of task_id to end variable

        Returns:
            Dictionary mapping task_id to list of additional resource-based dependencies
        """
        implicit_deps: dict[str, list[str]] = {}

        task_start_times = {
            task_id: solver.Value(interval.StartExpr())
            for task_id, interval in intervals.items()
        }
        task_end_times = {
            task_id: solver.Value(task_end) for task_id, task_end in task_ends.items()
        }

        for task_id in self.tasks:
            deps = []

            for potential_dep_id in self.tasks:
                if task_id == potential_dep_id:
                    continue

                task_start = task_start_times[task_id]
                potential_end = task_end_times[potential_dep_id]

                if abs(task_start - potential_end) < 0.002:
                    if potential_dep_id not in self.tasks[task_id].dependencies:
                        if self._tasks_share_resource_conflict(
                            task_id, potential_dep_id
                        ):
                            deps.append(potential_dep_id)

            if deps:
                implicit_deps[task_id] = deps

        return implicit_deps

    def _extract_mutex_based_dependencies(
        self,
        solver: cp_model.CpSolver,
        intervals: dict[str, cp_model.IntervalVar],
        task_ends: dict[str, cp_model.IntVar],
    ) -> dict[str, list[str]]:
        """Extract mutex-based ordering from solved schedule.

        Analyzes OR-Tools solution to find tasks that are ordered
        due to mutex constraints. These additional dependencies are
        added to the execution graph to achieve stateless execution.

        Args:
            solver: OR-Tools CpSolver instance
            intervals: Dictionary of task_id to IntervalVar
            task_ends: Dictionary of task_id to end variable

        Returns:
            Dictionary mapping task_id to list of additional mutex-based dependencies
        """
        implicit_deps: dict[str, list[str]] = {}

        task_start_times = {
            task_id: solver.Value(interval.StartExpr())
            for task_id, interval in intervals.items()
        }
        task_end_times = {
            task_id: solver.Value(task_end) for task_id, task_end in task_ends.items()
        }

        for task_id in self.tasks:
            deps = []

            for potential_dep_id in self.tasks:
                if task_id == potential_dep_id:
                    continue

                if not self._tasks_are_mutually_exclusive(task_id, potential_dep_id):
                    continue

                task_start = task_start_times[task_id]
                potential_end = task_end_times[potential_dep_id]

                if abs(task_start - potential_end) < 0.002:
                    if potential_dep_id not in self.tasks[task_id].dependencies:
                        deps.append(potential_dep_id)

            if deps:
                implicit_deps[task_id] = deps

        return implicit_deps

    def _extract_dependency_metadata(
        self,
        resource_deps: dict[str, list[str]],
        mutex_deps: dict[str, list[str]],
    ) -> dict[str, dict[str, str]]:
        """Create metadata tracking dependency sources.

        Tracks which constraint type (resource or mutex) created each
        additional dependency for debugging and analysis purposes.

        Args:
            resource_deps: Resource-based dependencies from solver
            mutex_deps: Mutex-based dependencies from solver

        Returns:
            Dictionary mapping task_id to dict of {dep_id: source}
        """
        metadata: dict[str, dict[str, str]] = {}

        for task_id, deps in resource_deps.items():
            if task_id not in metadata:
                metadata[task_id] = {}
            for dep_id in deps:
                metadata[task_id][dep_id] = "resource"

        for task_id, deps in mutex_deps.items():
            if task_id not in metadata:
                metadata[task_id] = {}
            for dep_id in deps:
                metadata[task_id][dep_id] = "mutex"

        return metadata

    def _tasks_share_resource_conflict(self, task_id_1: str, task_id_2: str) -> bool:
        """Check if two tasks have resource conflicts.

        Returns True if the tasks share resources and their combined usage
        would exceed the resource limit.

        Args:
            task_id_1: First task ID
            task_id_2: Second task ID

        Returns:
            True if tasks have resource conflict
        """
        task1 = self.tasks[task_id_1]
        task2 = self.tasks[task_id_2]

        for resource_id in self.resources:
            usage1 = task1.resource_usage.get(resource_id, 0.0)
            usage2 = task2.resource_usage.get(resource_id, 0.0)

            if usage1 + usage2 > self.resources[resource_id].limit:
                return True

        return False

    def _tasks_are_mutually_exclusive(self, task_id_1: str, task_id_2: str) -> bool:
        """Check if two tasks are in the same mutex group.

        Args:
            task_id_1: First task ID
            task_id_2: Second task ID

        Returns:
            True if tasks are mutually exclusive
        """
        task1 = self.tasks[task_id_1]
        task2 = self.tasks[task_id_2]

        return bool(set(task1.mutex_groups) & set(task2.mutex_groups))
