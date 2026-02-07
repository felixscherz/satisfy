# The principles

The satisfy project is about building a scheduling algorithm to optimize task execution.

## Use case

Users should be able to model the tasks that they want to execute together with any constraints that need to be satisfied
during execution.
These constraints can be:
- Dependency relationships: one task needs to run before another
- Conditional execution: a task only needs to run if a previous one failed <-- actually no, this is a runtime concern, not something to plan for
- Resource constraints: a fixed resource quota is given, each task occupies ressources while it is running (e.g. CPU, RAM)
- Mutexes: tasks that can't be run at the same time


## Exploring the syntax

These are examples of me exploring with possible syntax.
We need a way to build the graph while defining tasks. Maybe we can use a pattern like `tkinter` and pass the owner object (`Graph`) in this case:

```python
from satisfy import Task, Graph


# will build the constraints in the background while tasks are defined
g = Graph()

# tasks are associated with a graph
t = Task(g, id="task-1")
t2 = TasK(g, id="task-2")

# defining constraints can be done on a task level with expressive language

# create a mutex constraint
t.mutually_exclusive_with(t2)

# create a dependency constraint
t.depends_on(t2)
```







Up to now we have explored only the part where we describe the problem. We have yet to come up with a representation of the solution.
What we want from the solution is which tasks to start first and which ones to start next once a task finishes.



```python
from satisfy import Task, Graph


g = Graph()
# define tasks, resources and constraints
...



# optimize
execution_graph = g.solve()

# The execution graph might have mulutiple root nodes that can start independently but the different root nodes might converge later.
# We can model this as a graph where the nodes know about which other nodes they depend on.
# We need to think of this in terms of which questions an execution engine might ask of the execution graph.
```
