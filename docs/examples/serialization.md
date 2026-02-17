# Execution Plan Serialization

## Overview

This example demonstrates how to serialize an execution plan to JSON format, enabling you to:
- Calculate a plan on one system
- Save it to a file or transfer it over a network
- Execute it on another system (even in a different programming language)

## Problem Description

In distributed systems, you often need to:
- **Separate planning from execution**: Calculate optimal schedules centrally, execute on edge devices
- **Cross-platform deployment**: Plan in Python, execute in Go, Rust, Java, or other languages
- **Offline scheduling**: Pre-compute schedules when resources are available, execute later
- **Audit and inspection**: Save plans for review, debugging, or compliance requirements

## Solution

The `ExecutionGraph` class provides four methods for serialization:
- `to_dict()` - Convert to a Python dictionary
- `from_dict(data)` - Reconstruct from a dictionary
- `to_json()` - Convert to a JSON string
- `from_json(json_str)` - Reconstruct from a JSON string

The serialized format captures:
- All task definitions (duration, dependencies, resource usage)
- Resource definitions and limits
- Mutex constraints
- **Does not** include execution state or timing information (fresh start)

## Example 1: Basic Serialization

```python
from satisfy import ExecutionGraph, Graph, Resource

g = Graph()

cpu = Resource(id="cpu", limit=2.0)
```

### Step 1: Create Tasks with Constraints

```python
download = g.add_task("download", duration=5.0)
download.uses(cpu, 0.5)

process = g.add_task("process", duration=8.0)
process.uses(cpu, 1.0)
process.depends_on(download)

upload = g.add_task("upload", duration=3.0)
upload.uses(cpu, 0.5)
upload.depends_on(process)
```

### Step 2: Solve and Serialize

```python
execution_graph = g.solve()

# Serialize to JSON
json_plan = execution_graph.to_json()
print(json_plan)
```

**Output:**
```json
{
  "version": "1.0",
  "resources": {
    "cpu": {
      "limit": 2.0
    }
  },
  "tasks": {
    "download": {
      "duration": 5.0,
      "dependencies": [],
      "resource_usage": {
        "cpu": 0.5
      }
    },
    "process": {
      "duration": 8.0,
      "dependencies": [
        "download"
      ],
      "resource_usage": {
        "cpu": 1.0
      }
    },
    "upload": {
      "duration": 3.0,
      "dependencies": [
        "process"
      ],
      "resource_usage": {
        "cpu": 0.5
      }
    }
  },
  "mutex_groups": []
}
```

### Step 3: Deserialize and Verify

```python
restored_graph = ExecutionGraph.from_json(json_plan)

assert len(restored_graph.tasks) == 3
assert "cpu" in restored_graph.resources
assert restored_graph.resources["cpu"].limit == 2.0

# Verify dependencies are preserved
assert restored_graph.tasks["process"].dependencies == ["download"]
assert restored_graph.tasks["upload"].dependencies == ["process"]
```

## Example 2: Complex Plan with Mutex Constraints

```python
g = Graph()
cpu = Resource(id="cpu", limit=4.0)
ram = Resource(id="ram", limit=16.0)

# Extract phase (parallel)
extract_a = g.add_task("extract-a", duration=3.0)
extract_a.uses(cpu, 1.0).uses(ram, 4.0)

extract_b = g.add_task("extract-b", duration=4.0)
extract_b.uses(cpu, 1.0).uses(ram, 6.0)

# Transform phase (parallel but mutually exclusive)
transform_a = g.add_task("transform-a", duration=5.0)
transform_a.uses(cpu, 2.0).uses(ram, 8.0)
transform_a.depends_on(extract_a)

transform_b = g.add_task("transform-b", duration=6.0)
transform_b.uses(cpu, 2.0).uses(ram, 12.0)
transform_b.depends_on(extract_b)

transform_a.mutually_exclusive_with(transform_b)

# Merge phase
merge = g.add_task("merge", duration=2.0)
merge.uses(cpu, 2.0).uses(ram, 16.0)
merge.depends_on(transform_a).depends_on(transform_b)

execution_graph = g.solve()
json_plan = execution_graph.to_json()
```

**Verify serialization preserves all constraints:**

```python
restored = ExecutionGraph.from_json(json_plan)

# Check tasks
assert len(restored.tasks) == 5

# Check resources
assert len(restored.resources) == 2
assert restored.resources["cpu"].limit == 4.0
assert restored.resources["ram"].limit == 16.0

# Check dependencies
assert "extract-a" in restored.tasks["transform-a"].dependencies
assert "extract-b" in restored.tasks["transform-b"].dependencies
assert set(restored.tasks["merge"].dependencies) == {"transform-a", "transform-b"}

# Check mutex groups
assert len(restored.mutex_groups) == 1
mutex_group = list(restored.mutex_groups.values())[0]
assert set(mutex_group) == {"transform-a", "transform-b"}
```

## Example 3: Save to File and Load Later

```python
import json

g = Graph()
cpu = Resource(id="cpu", limit=2.0)

task1 = g.add_task("task-1", duration=5.0)
task1.uses(cpu, 1.0)

task2 = g.add_task("task-2", duration=3.0)
task2.uses(cpu, 1.0)

execution_graph = g.solve()

# Save to file
with open("execution_plan.json", "w") as f:
    f.write(execution_graph.to_json())

print("Plan saved to execution_plan.json")
```

**Later, on another system or at another time:**

```python
from satisfy import ExecutionGraph

# Load from file
with open("execution_plan.json", "r") as f:
    json_plan = f.read()

restored_graph = ExecutionGraph.from_json(json_plan)

# Execute the plan
ready_tasks = restored_graph.get_ready_tasks()
print(f"Ready to execute: {ready_tasks}")

assert "task-1" in ready_tasks
assert "task-2" in ready_tasks
```

## Example 4: Cross-Language Compatibility

The JSON format is designed to be language-agnostic. Any programming language can:

**1. Parse the JSON to extract plan structure:**

```javascript
// Example in JavaScript/Node.js
const plan = JSON.parse(jsonPlan);

console.log("Tasks:", Object.keys(plan.tasks));
console.log("Resources:", Object.keys(plan.resources));
console.log("Mutex groups:", plan.mutex_groups.length);
```

**2. Build a task execution engine:**

```javascript
function executePlan(plan) {
    const completedTasks = new Set();
    const taskData = plan.tasks;
    const resourceLimits = {};

    for (const [id, res] of Object.entries(plan.resources)) {
        resourceLimits[id] = res.limit;
    }

    function getReadyTasks() {
        const ready = [];
        for (const [taskId, task] of Object.entries(taskData)) {
            if (completedTasks.has(taskId)) continue;

            // Check dependencies
            const depsMet = task.dependencies.every(depId =>
                completedTasks.has(depId)
            );
            if (!depsMet) continue;

            ready.push(taskId);
        }
        return ready;
    }

    // Main execution loop
    while (true) {
        const ready = getReadyTasks();
        if (ready.length === 0) break;

        console.log("Ready tasks:", ready);

        // Execute first ready task
        const taskId = ready[0];
        console.log(`Executing ${taskId} (duration: ${taskData[taskId].duration})`);

        completedTasks.add(taskId);
    }

    console.log("All tasks completed!");
}
```

**3. Execute the serialized plan:**

```javascript
executePlan(plan);
// Output:
// Ready tasks: ["task-1", "task-2"]
// Executing task-1 (duration: 5)
// Ready tasks: ["task-2"]
// Executing task-2 (duration: 3)
// All tasks completed!
```

## JSON Schema

The serialized format follows this schema:

```json
{
  "version": "1.0",
  "resources": {
    "<resource_id>": {
      "limit": <float>
    }
  },
  "tasks": {
    "<task_id>": {
      "duration": <float>,
      "dependencies": ["<dep_id>", ...],
      "resource_usage": {
        "<resource_id>": <float>
      }
    }
  },
  "mutex_groups": [["<task_id>", ...], ...]
}
```

**Fields:**
- `version`: Format version for forward compatibility
- `resources`: Dictionary of resource IDs to their limits
- `tasks`: Dictionary of task IDs to their definitions
- `mutex_groups`: List of lists, where each inner list contains mutually exclusive task IDs

## Key Takeaways

1. **Format choice**: JSON provides human-readable, cross-platform compatibility
2. **Plan vs execution**: Serialization captures the plan (constraints), not execution state
3. **Fresh start**: Deserialized plans always start from the beginning (no completed tasks)
4. **Cross-language**: Any language can parse the JSON and implement task execution logic
5. **Versioning**: The version field enables future format changes with backward compatibility

## Use Cases

- **Edge computing**: Plan on cloud, execute on edge devices with limited resources
- **Batch processing**: Pre-compute overnight, execute during business hours
- **Multi-tenant scheduling**: Central scheduler, distributed workers in different languages
- **Audit trails**: Save plans for compliance, debugging, or performance analysis

## Related Concepts

- [Data Processing Workflow](data-processing-workflow.md) - Shows fan-out/fan-in patterns that can be serialized
- [CI/CD Pipeline](ci-cd-pipeline.md) - Sequential pipeline that benefits from plan separation
- [API Documentation](../api.md) - Complete API reference for ExecutionGraph methods
