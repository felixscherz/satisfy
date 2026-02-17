"""
Tests for ExecutionGraph serialization functionality.

Tests cover:
- Round-trip serialization (to_dict/from_dict)
- JSON serialization (to_json/from_json)
- Preservation of all constraint types (dependencies, mutexes, resources)
- Edge cases (empty graph, single task, complex scenarios)
- Error handling for invalid data
"""

import json

import pytest

from satisfy import ExecutionGraph, Graph, Resource


def test_serialization_empty_graph():
    """Test that empty graph can be serialized and deserialized."""
    g = Graph()
    execution_graph = g.solve()

    data = execution_graph.to_dict()
    assert data["version"] == "1.0"
    assert data["resources"] == {}
    assert data["tasks"] == {}
    assert data["mutex_groups"] == []

    restored = ExecutionGraph.from_dict(data)
    assert restored.tasks == {}
    assert restored.resources == {}
    assert restored.mutex_groups == {}


def test_serialization_single_task_no_resources():
    """Test serialization of single task without resources."""
    g = Graph()
    g.add_task("task-1", duration=5.0)
    execution_graph = g.solve()

    data = execution_graph.to_dict()
    assert len(data["tasks"]) == 1
    assert data["tasks"]["task-1"]["duration"] == 5.0
    assert data["tasks"]["task-1"]["dependencies"] == []
    assert data["tasks"]["task-1"]["resource_usage"] == {}

    restored = ExecutionGraph.from_dict(data)
    assert len(restored.tasks) == 1
    assert restored.tasks["task-1"].duration == 5.0
    assert restored.tasks["task-1"].dependencies == []
    assert restored.tasks["task-1"].resource_usage == {}


def test_serialization_task_with_resource():
    """Test serialization of task using a resource."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)
    task = g.add_task("task-1", duration=5.0)
    task.uses(cpu, 1.0)

    execution_graph = g.solve()
    data = execution_graph.to_dict()

    assert "cpu" in data["resources"]
    assert data["resources"]["cpu"]["limit"] == 2.0
    assert data["tasks"]["task-1"]["resource_usage"]["cpu"] == 1.0

    restored = ExecutionGraph.from_dict(data)
    assert "cpu" in restored.resources
    assert restored.resources["cpu"].limit == 2.0
    assert restored.tasks["task-1"].resource_usage["cpu"] == 1.0


def test_serialization_dependencies():
    """Test that task dependencies are preserved."""
    g = Graph()
    t1 = g.add_task("task-1", duration=5.0)
    t2 = g.add_task("task-2", duration=3.0)
    t2.depends_on(t1)

    execution_graph = g.solve()
    data = execution_graph.to_dict()

    assert data["tasks"]["task-2"]["dependencies"] == ["task-1"]
    assert data["tasks"]["task-1"]["dependencies"] == []

    restored = ExecutionGraph.from_dict(data)
    assert restored.tasks["task-2"].dependencies == ["task-1"]
    assert restored.tasks["task-1"].dependencies == []


def test_serialization_mutex_groups():
    """Test that mutex constraints are preserved."""
    g = Graph()
    t1 = g.add_task("task-1", duration=5.0)
    t2 = g.add_task("task-2", duration=3.0)
    t1.mutually_exclusive_with(t2)

    execution_graph = g.solve()
    data = execution_graph.to_dict()

    assert len(data["mutex_groups"]) == 1
    mutex_group = data["mutex_groups"][0]
    assert set(mutex_group) == {"task-1", "task-2"}

    restored = ExecutionGraph.from_dict(data)
    assert len(restored.mutex_groups) == 1
    restored_mutex_group = list(restored.mutex_groups.values())[0]
    assert set(restored_mutex_group) == {"task-1", "task-2"}


def test_serialization_complex_scenario():
    """Test serialization of complex graph with all constraint types."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)
    ram = Resource(id="ram", limit=16.0)

    download = g.add_task("download", duration=5.0)
    download.uses(cpu, 0.5).uses(ram, 4.0)

    process_a = g.add_task("process-a", duration=8.0)
    process_a.uses(cpu, 1.0).uses(ram, 4.0)
    process_a.depends_on(download)

    process_b = g.add_task("process-b", duration=6.0)
    process_b.uses(cpu, 1.0).uses(ram, 8.0)
    process_b.depends_on(download)

    process_a.mutually_exclusive_with(process_b)

    execution_graph = g.solve()
    data = execution_graph.to_dict()

    assert len(data["tasks"]) == 3
    assert len(data["resources"]) == 2
    assert len(data["mutex_groups"]) == 1

    restored = ExecutionGraph.from_dict(data)
    assert len(restored.tasks) == 3
    assert len(restored.resources) == 2
    assert len(restored.mutex_groups) == 1

    assert "cpu" in restored.resources
    assert "ram" in restored.resources

    assert restored.tasks["process-a"].dependencies == ["download"]
    assert restored.tasks["process-b"].dependencies == ["download"]
    assert restored.tasks["download"].dependencies == []


def test_json_serialization():
    """Test JSON string serialization."""
    g = Graph()
    cpu = Resource(id="cpu", limit=2.0)
    t1 = g.add_task("task-1", duration=5.0)
    t1.uses(cpu, 1.0)
    t2 = g.add_task("task-2", duration=3.0)
    t2.depends_on(t1)

    execution_graph = g.solve()
    json_str = execution_graph.to_json()

    parsed = json.loads(json_str)
    assert parsed["version"] == "1.0"
    assert "cpu" in parsed["resources"]
    assert "task-1" in parsed["tasks"]
    assert "task-2" in parsed["tasks"]

    restored = ExecutionGraph.from_json(json_str)
    assert len(restored.tasks) == 2
    assert len(restored.resources) == 1
    assert restored.tasks["task-2"].dependencies == ["task-1"]


def test_round_trip_preserves_all_data():
    """Test that multiple round trips preserve all data."""
    g = Graph()
    cpu = Resource(id="cpu", limit=4.0)
    ram = Resource(id="ram", limit=32.0)

    t1 = g.add_task("extract-a", duration=3.0)
    t1.uses(cpu, 1.0).uses(ram, 4.0)

    t2 = g.add_task("extract-b", duration=4.0)
    t2.uses(cpu, 1.0).uses(ram, 6.0)

    t3 = g.add_task("transform-a", duration=5.0)
    t3.uses(cpu, 2.0).uses(ram, 8.0)
    t3.depends_on(t1)

    t4 = g.add_task("transform-b", duration=6.0)
    t4.uses(cpu, 2.0).uses(ram, 12.0)
    t4.depends_on(t2)

    t3.mutually_exclusive_with(t4)

    t5 = g.add_task("merge", duration=2.0)
    t5.uses(cpu, 2.0).uses(ram, 16.0)
    t5.depends_on(t3).depends_on(t4)

    original = g.solve()

    data1 = original.to_dict()
    restored1 = ExecutionGraph.from_dict(data1)
    data2 = restored1.to_dict()
    restored2 = ExecutionGraph.from_dict(data2)

    assert data1 == data2
    assert len(restored2.tasks) == 5
    assert len(restored2.resources) == 2
    assert len(restored2.mutex_groups) == 1


def test_from_dict_missing_version():
    """Test that from_dict raises error for missing version."""
    data = {"resources": {}, "tasks": {}, "mutex_groups": []}
    with pytest.raises(ValueError, match="Missing version"):
        ExecutionGraph.from_dict(data)


def test_from_dict_unsupported_version():
    """Test that from_dict raises error for unsupported version."""
    data = {"version": "2.0", "resources": {}, "tasks": {}, "mutex_groups": []}
    with pytest.raises(ValueError, match="Unsupported version: 2.0"):
        ExecutionGraph.from_dict(data)


def test_from_dict_missing_resources():
    """Test that from_dict raises error for missing resources."""
    data = {"version": "1.0", "tasks": {}, "mutex_groups": []}
    with pytest.raises(ValueError, match="Missing resources or tasks"):
        ExecutionGraph.from_dict(data)


def test_from_dict_missing_tasks():
    """Test that from_dict raises error for missing tasks."""
    data = {"version": "1.0", "resources": {}, "mutex_groups": []}
    with pytest.raises(ValueError, match="Missing resources or tasks"):
        ExecutionGraph.from_dict(data)


def test_from_json_invalid_json():
    """Test that from_json raises error for invalid JSON."""
    with pytest.raises(ValueError, match="Invalid JSON"):
        ExecutionGraph.from_json("{invalid json}")


def test_serialization_multiple_mutex_groups():
    """Test serialization with multiple mutex groups."""
    g = Graph()

    t1 = g.add_task("task-1", duration=5.0)
    t2 = g.add_task("task-2", duration=3.0)
    t1.mutually_exclusive_with(t2)

    t3 = g.add_task("task-3", duration=4.0)
    t4 = g.add_task("task-4", duration=2.0)
    t3.mutually_exclusive_with(t4)

    execution_graph = g.solve()
    data = execution_graph.to_dict()

    assert len(data["mutex_groups"]) == 2

    restored = ExecutionGraph.from_dict(data)
    assert len(restored.mutex_groups) == 2


def test_serialization_fan_out_fan_in():
    """Test serialization of fan-out/fan-in pattern."""
    g = Graph()
    cpu = Resource(id="cpu", limit=4.0)

    parent = g.add_task("parent", duration=5.0)
    parent.uses(cpu, 1.0)

    child1 = g.add_task("child-1", duration=3.0)
    child1.uses(cpu, 1.0)
    child1.depends_on(parent)

    child2 = g.add_task("child-2", duration=3.0)
    child2.uses(cpu, 1.0)
    child2.depends_on(parent)

    child3 = g.add_task("child-3", duration=3.0)
    child3.uses(cpu, 1.0)
    child3.depends_on(parent)

    merge = g.add_task("merge", duration=2.0)
    merge.uses(cpu, 2.0)
    merge.depends_on(child1).depends_on(child2).depends_on(child3)

    execution_graph = g.solve()
    data = execution_graph.to_dict()

    assert len(data["tasks"]) == 5
    assert len(data["tasks"]["parent"]["dependencies"]) == 0
    assert len(data["tasks"]["child-1"]["dependencies"]) == 1
    assert len(data["tasks"]["child-2"]["dependencies"]) == 1
    assert len(data["tasks"]["child-3"]["dependencies"]) == 1
    assert len(data["tasks"]["merge"]["dependencies"]) == 3

    restored = ExecutionGraph.from_dict(data)
    assert len(restored.tasks) == 5
    assert "parent" in restored.tasks["child-1"].dependencies
    assert "parent" in restored.tasks["child-2"].dependencies
    assert "parent" in restored.tasks["child-3"].dependencies
