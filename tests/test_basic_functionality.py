"""
Basic functionality tests for the satisfy scheduler.

Tests cover core features like:
- Task dependencies
- Mutually exclusive tasks
- Resource constraints
- Execution graph iteration
- Fluent interface patterns
"""

import pytest

from satisfy import Graph, Resource


def test_basic_dependency_two_tasks():
    """Test that task B depends on task A and only A is ready initially."""
    g = Graph()

    t1 = g.add_task("task-1", duration=5.0)
    t2 = g.add_task("task-2", duration=3.0)
    t2.depends_on(t1)

    execution_graph = g.solve()

    ready = execution_graph.get_ready_tasks()
    assert ready == ["task-1"], (
        "Only task-1 should be ready initially (no dependencies)"
    )

    execution_graph.mark_complete("task-1")

    ready = execution_graph.get_ready_tasks()
    assert ready == ["task-2"], "task-2 should be ready after task-1 completes"


def test_dependency_chain():
    """Test a chain of dependencies: A → B → C."""
    g = Graph()

    t1 = g.add_task("task-1", duration=2.0)
    t2 = g.add_task("task-2", duration=3.0)
    t3 = g.add_task("task-3", duration=1.0)
    t2.depends_on(t1)
    t3.depends_on(t2)

    execution_graph = g.solve()

    ready = execution_graph.get_ready_tasks()
    assert ready == ["task-1"], "Only task-1 should be ready initially"

    execution_graph.mark_complete("task-1")

    ready = execution_graph.get_ready_tasks()
    assert ready == ["task-2"], "task-2 should be ready after task-1 completes"

    execution_graph.mark_complete("task-2")

    ready = execution_graph.get_ready_tasks()
    assert ready == ["task-3"], "task-3 should be ready after task-2 completes"


def test_fluent_interface_returns_self():
    """Test that constraint methods return self for method chaining."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)

    t1 = g.add_task("task-1", duration=5.0)
    t2 = g.add_task("task-2", duration=3.0)

    result = t1.depends_on(t2)
    assert result is t1, "depends_on should return self for chaining"

    result = t1.mutually_exclusive_with(t2)
    assert result is t1, "mutually_exclusive_with should return self for chaining"

    result = t1.uses(cpu, 1.0)
    assert result is t1, "uses should return self for chaining"


def test_resource_constraints_simple():
    """Test resource constraints with insufficient capacity."""
    g = Graph()
    cpu = Resource(id="cpu", limit=1.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 2.0)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 1.0)

    with pytest.raises(ValueError):
        g.solve()


def test_resource_constraints_sufficient():
    """Test resource constraints with sufficient capacity."""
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
    assert len(ready) == 3, "All tasks should be ready with sufficient resources"


def test_mutex_tasks():
    """Test that mutually exclusive tasks cannot run simultaneously."""
    g = Graph()

    t1 = g.add_task("task-1", duration=5.0)
    t2 = g.add_task("task-2", duration=3.0)
    t1.mutually_exclusive_with(t2)

    execution_graph = g.solve()

    ready = execution_graph.get_ready_tasks()
    assert ready == ["task-1", "task-2"], (
        "Both tasks should be ready initially (no dependencies)"
    )

    execution_graph.mark_complete("task-1")

    ready = execution_graph.get_ready_tasks()
    assert ready == ["task-2"], "task-2 should be ready after task-1 completes"


def test_complex_scenario_with_mutex_and_chain():
    """Test complex scenario: download → process_a | process_b (mutually exclusive)."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)
    ram = Resource(id="ram", limit=16.0)

    download = g.add_task("download", duration=5.0)
    download.uses(cpu, 0.5)
    download.uses(ram, 4.0)

    process_a = g.add_task("process-a", duration=8.0)
    process_a.uses(cpu, 1.0)
    process_a.uses(ram, 4.0)
    process_a.depends_on(download)

    process_b = g.add_task("process-b", duration=6.0)
    process_b.uses(cpu, 1.0)
    process_b.uses(ram, 8.0)
    process_b.depends_on(download)

    process_a.mutually_exclusive_with(process_b)

    execution_graph = g.solve()

    ready = execution_graph.get_ready_tasks()
    assert ready == ["download"], "Only download should be ready initially"

    execution_graph.mark_complete("download")

    ready = execution_graph.get_ready_tasks()
    assert ready == ["process-a", "process-b"], (
        "Both process tasks should be ready after download completes"
    )

    execution_graph.mark_complete("process-a")

    ready = execution_graph.get_ready_tasks()
    assert ready == ["process-b"], "process-b should be ready after process-a completes"


def test_get_task_info():
    """Test that get_task_info returns correct task details."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.0)

    execution_graph = g.solve()

    info = execution_graph.get_task_info("task-1")
    assert info.id == "task-1"
    assert info.duration == 5.0
    assert len(info.dependencies) == 0
    assert "cpu" in info.resource_requirements
    assert info.resource_requirements["cpu"] == 1.0


def test_mark_complete_with_dependencies():
    """Test that marking a task complete before its dependencies fail."""
    g = Graph()

    t1 = g.add_task("task-1", duration=5.0)
    t2 = g.add_task("task-2", duration=3.0)
    t2.depends_on(t1)

    execution_graph = g.solve()

    with pytest.raises(RuntimeError, match="dependencies not completed"):
        execution_graph.mark_complete("task-2")


def test_circular_dependencies():
    """Test that circular dependencies are detected."""
    g = Graph()

    t1 = g.add_task("task-1", duration=2.0)
    t2 = g.add_task("task-2", duration=3.0)
    t1.depends_on(t2)
    t2.depends_on(t1)

    with pytest.raises(RuntimeError, match="circular dependencies"):
        g.solve()


def test_resource_limit_exceeded():
    """Test that tasks requesting more than resource limit fail at solve time."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 3.0)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 1.0)

    with pytest.raises(ValueError, match="requests more than resource limit"):
        g.solve()


def test_empty_graph():
    """Test that solving an empty graph returns empty execution graph."""
    g = Graph()

    execution_graph = g.solve()

    ready = execution_graph.get_ready_tasks()
    assert ready == []


def test_single_task():
    """Test that a single task can be scheduled and executed."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.0)

    execution_graph = g.solve()

    ready = execution_graph.get_ready_tasks()
    assert ready == ["task-1"], "Single task should be ready initially"

    execution_graph.mark_complete("task-1")

    ready = execution_graph.get_ready_tasks()
    assert ready == [], "No tasks should be ready after completion"


def test_multiple_resources():
    """Test tasks using multiple resources."""
    g = Graph()
    cpu = Resource(id="cpu", limit=4.0)
    ram = Resource(id="ram", limit=16.0)

    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.0).uses(ram, 4.0)

    t2 = g.add_task("task-2", duration=3.0)
    t2.uses(cpu, 2.0).uses(ram, 8.0)

    t3 = g.add_task("task-3", duration=2.0)
    t3.uses(cpu, 1.0).uses(ram, 2.0)

    execution_graph = g.solve()

    ready = execution_graph.get_ready_tasks()
    assert len(ready) == 3, "All tasks should be ready with sufficient resources"


def test_complex_nested_dependencies():
    """Test complex nested dependency patterns."""
    g = Graph()

    t1 = g.add_task("task-1", duration=2.0)
    t2 = g.add_task("task-2", duration=3.0)
    t3 = g.add_task("task-3", duration=1.0)
    t4 = g.add_task("task-4", duration=2.0)
    t5 = g.add_task("task-5", duration=1.0)

    t2.depends_on(t1)
    t3.depends_on(t1)
    t4.depends_on(t2).depends_on(t3)
    t5.depends_on(t4)

    execution_graph = g.solve()

    ready = execution_graph.get_ready_tasks()
    assert ready == ["task-1"], "Only task-1 should be ready initially"

    execution_graph.mark_complete("task-1")

    ready = execution_graph.get_ready_tasks()
    assert ready == ["task-2", "task-3"], (
        "task-2 and task-3 should be ready after task-1"
    )

    execution_graph.mark_complete("task-2")
    execution_graph.mark_complete("task-3")

    ready = execution_graph.get_ready_tasks()
    assert ready == ["task-4"], (
        "task-4 should be ready after task-2 and task-3 complete"
    )

    execution_graph.mark_complete("task-4")

    ready = execution_graph.get_ready_tasks()
    assert ready == ["task-5"], "task-5 should be ready after task-4 completes"
