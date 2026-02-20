"""Tests for resource constraints as additional dependencies feature.

Tests cover:
- Duration transform with micro-offsets
- Additional dependency extraction from solver solution
- ExecutionGraph behavior with additional dependencies
- Serialization of additional dependencies
- End-to-end integration scenarios
"""

from satisfy import Graph, Resource
from satisfy.execution_graph import ExecutionGraph


def test_transform_micro_offset_unique():
    """Test that micro-offset transform ensures all durations are unique."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.5)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 1.5)

    t3 = g.add_task("task-3", duration=4.0)
    t3.uses(cpu, 1.5)

    t4 = g.add_task("task-4", duration=2.0)
    t4.uses(cpu, 1.5)

    g.solve()

    transformed_durations = g._transform_durations()
    duration_values = list(transformed_durations.values())

    assert len(set(duration_values)) == len(duration_values), (
        "All transformed durations should be unique"
    )


def test_transform_preserves_order():
    """Test that duration transform preserves approximate order."""
    g = Graph()
    cpu = Resource(id="cpu", limit=3.0)

    tasks = []
    durations = [5.0, 3.0, 4.0, 2.0, 1.0]
    for i, duration in enumerate(durations):
        task = g.add_task(f"task-{i}", duration=duration)
        task.uses(cpu, 1.0)
        tasks.append(task)

    g.solve()

    transformed_durations = g._transform_durations()

    for i, task_id in enumerate(transformed_durations):
        original_duration = durations[i]
        transformed_duration = transformed_durations[task_id]

        assert abs(transformed_duration - original_duration) < 0.01, (
            f"Transformed duration {transformed_duration} should be close to original {original_duration}"
        )


def test_transform_minimal_distortion():
    """Test that max distortion is small (micro-offset approach)."""
    g = Graph()
    cpu = Resource(id="cpu", limit=10.0)

    for i in range(10):
        task = g.add_task(f"task-{i}", duration=5.0)
        task.uses(cpu, 1.0)

    g.solve()

    transformed_durations = g._transform_durations()

    for task_id, transformed_duration in transformed_durations.items():
        assert abs(transformed_duration - 5.0) < 0.01, (
            f"Transformed duration {transformed_duration} should be close to original 5.0"
        )


def test_additional_deps_from_resources():
    """Test that additional dependencies are detected from resource constraints."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.5)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 1.5)

    execution_graph = g.solve()

    assert execution_graph.additional_dependencies is not None, (
        "Additional dependencies should be created"
    )
    assert len(execution_graph.additional_dependencies) > 0, (
        "At least one additional dependency should be created"
    )


def test_additional_deps_no_false_positives():
    """Test that additional dependencies don't duplicate explicit dependencies."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.0)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 1.0)
    t2.depends_on(t1)

    execution_graph = g.solve()

    if "task-2" in execution_graph.additional_dependencies:
        for dep_id in execution_graph.additional_dependencies["task-2"]:
            assert dep_id != "task-1", (
                "Additional dependencies should not duplicate explicit dependencies"
            )


def test_additional_deps_multiple_resources():
    """Test that additional dependencies work with multiple resource types."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)
    ram = Resource(id="ram", limit=8.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.5).uses(ram, 4.0)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 1.5).uses(ram, 4.0)

    execution_graph = g.solve()

    assert execution_graph.additional_dependencies is not None, (
        "Additional dependencies should be created"
    )


def test_additional_deps_complex():
    """Test complex scenario with both explicit and additional dependencies."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)

    t1 = g.add_task("task-1", duration=2.0)
    t1.uses(cpu, 1.0)

    t2 = g.add_task("task-2", duration=2.0)
    t2.uses(cpu, 1.0)
    t2.depends_on(t1)

    t3 = g.add_task("task-3", duration=2.0)
    t3.uses(cpu, 1.5)

    execution_graph = g.solve()

    assert execution_graph.additional_dependencies is not None, (
        "Additional dependencies should be created"
    )


def test_ready_tasks_respects_additional_deps():
    """Test that get_ready_tasks() respects additional resource dependencies."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.5)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 1.5)

    execution_graph = g.solve()

    ready = execution_graph.get_ready_tasks()

    assert len(ready) == 1, (
        "Only one task should be ready due to additional resource dependencies"
    )


def test_ready_tasks_allows_parallel_safe():
    """Test that get_ready_tasks() returns tasks that can run together."""
    g = Graph()
    cpu = Resource(id="cpu", limit=3.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.0)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 1.0)

    execution_graph = g.solve()

    ready = execution_graph.get_ready_tasks()

    assert len(ready) == 2, "Both tasks should be ready (sufficient resources)"


def test_ready_tasks_block_on_resource():
    """Test that tasks are blocked by additional resource dependencies."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.5)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 1.5)

    execution_graph = g.solve()

    ready = execution_graph.get_ready_tasks()

    if len(ready) == 1:
        task_to_complete = ready[0]
        execution_graph.mark_complete(task_to_complete)

        ready_after = execution_graph.get_ready_tasks()

        assert len(ready_after) == 1, (
            "One task should become ready after the other completes"
        )


def test_serialization_includes_additional_deps():
    """Test that serialization includes additional dependencies."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.5)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 1.5)

    execution_graph = g.solve()

    serialized = execution_graph.to_dict()

    assert "additional_dependencies" in serialized, (
        "Serialized data should include additional_dependencies"
    )


def test_deserialization_restores_additional_deps():
    """Test that deserialization restores additional dependencies correctly."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.5)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 1.5)

    original_graph = g.solve()

    restored_graph = ExecutionGraph.from_dict(original_graph.to_dict())

    assert restored_graph.additional_dependencies is not None, (
        "Restored graph should have additional_dependencies"
    )
    assert (
        restored_graph.additional_dependencies == original_graph.additional_dependencies
    ), "Additional dependencies should match"


def test_round_trip_preserves_additional_deps():
    """Test that round-trip serialization preserves additional dependencies."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.5)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 1.5)

    original_graph = g.solve()

    json_str = original_graph.to_json()
    restored_graph = ExecutionGraph.from_json(json_str)

    assert (
        restored_graph.additional_dependencies == original_graph.additional_dependencies
    ), "Round-trip should preserve additional dependencies"


def test_end_to_end_resource_scheduling():
    """Test full workflow with resource constraints."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.5)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 1.5)

    execution_graph = g.solve()

    assert len(execution_graph.get_ready_tasks()) == 1

    ready_task = execution_graph.get_ready_tasks()[0]
    execution_graph.mark_complete(ready_task)

    ready_tasks = execution_graph.get_ready_tasks()
    assert len(ready_tasks) == 1
    assert ready_tasks[0] != ready_task


def test_no_runtime_resource_tracking_needed():
    """Test that execution can happen without runtime resource tracking."""
    g = Graph()
    cpu = Resource(id="cpu", limit=3.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.0)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 1.0)

    t3 = g.add_task("task-3", duration=2.0)
    t3.uses(cpu, 1.0)

    execution_graph = g.solve()

    ready = execution_graph.get_ready_tasks()

    assert len(ready) == 3, "All tasks should be ready"

    for task_id in ready:
        execution_graph.mark_complete(task_id)

    assert len(execution_graph.get_ready_tasks()) == 0
