# Batch Job Orchestration

## Overview

This example demonstrates nightly batch job orchestration with a complex dependency graph. We'll model 20+ tasks with intricate dependencies, resource pool management, and both sequential and parallel execution patterns.

## Problem Description

A data warehouse runs nightly batch jobs to process data from multiple sources:

**Data Ingestion (3 jobs):**
- `ingest-sales`: Import sales data
- `ingest-inventory`: Import inventory data
- `ingest-customers`: Import customer data

**Data Validation (3 jobs):**
- `validate-sales`: Validate sales data (depends on ingest-sales)
- `validate-inventory`: Validate inventory data (depends on ingest-inventory)
- `validate-customers`: Validate customer data (depends on ingest-customers)

**Data Transformation (4 jobs):**
- `transform-sales`: Transform sales data (depends on validate-sales)
- `transform-inventory`: Transform inventory data (depends on validate-inventory)
- `transform-customers`: Transform customer data (depends on validate-customers)
- `transform-joined`: Join all datasets (depends on all transforms)

**Aggregation (3 jobs):**
- `aggregate-daily`: Daily summaries (depends on transform-joined)
- `aggregate-weekly`: Weekly summaries (depends on transform-joined)
- `aggregate-monthly`: Monthly summaries (depends on transform-joined)

**Reporting (5 jobs):**
- `report-sales`: Sales reports (depends on aggregate-daily)
- `report-inventory`: Inventory reports (depends on aggregate-daily)
- `report-customer`: Customer reports (depends on aggregate-daily)
- `report-executive`: Executive dashboard (depends on aggregate-weekly)
- `report-forecast`: Forecast reports (depends on aggregate-monthly)

**Cleanup (2 jobs):**
- `archive-data`: Archive processed data (depends on all reports)
- `cleanup-temp`: Clean temporary files (depends on all reports)

Available resources:
- **CPU**: 8 cores
- **RAM**: 32 GB
- **Database Connections**: 20 connections

## Solution

### Step 1: Define Resources

```python
from satisfy import Graph, Resource

g = Graph()
```

```python
cpu = Resource(id="cpu", limit=8.0)
ram = Resource(id="ram", limit=32.0)
db = Resource(id="db", limit=20.0)
```

**Why these values?**
- CPU: 8 cores for parallel batch processing
- RAM: 32 GB for in-memory data aggregation
- Database: 20 connection pool limit

### Step 2: Data Ingestion Jobs (Independent)

```python
ingest_sales = g.add_task("ingest-sales", duration=5.0)
ingest_sales.uses(cpu, 2.0).uses(ram, 4.0).uses(db, 3.0)

ingest_inventory = g.add_task("ingest-inventory", duration=4.0)
ingest_inventory.uses(cpu, 2.0).uses(ram, 4.0).uses(db, 3.0)

ingest_customers = g.add_task("ingest-customers", duration=3.0)
ingest_customers.uses(cpu, 2.0).uses(ram, 4.0).uses(db, 3.0)
```

**Ingestion details:**
- All three can run in parallel (no dependencies)
- Each uses 2 CPU, 4 GB RAM, 3 DB connections
- Total if all run: CPU 6/8, RAM 12/32, DB 9/20 ✓

### Step 3: Data Validation Jobs (Sequential Dependencies)

```python
validate_sales = g.add_task("validate-sales", duration=3.0)
validate_sales.uses(cpu, 1.0).uses(ram, 2.0).uses(db, 2.0)
validate_sales.depends_on(ingest_sales)

validate_inventory = g.add_task("validate-inventory", duration=3.0)
validate_inventory.uses(cpu, 1.0).uses(ram, 2.0).uses(db, 2.0)
validate_inventory.depends_on(ingest_inventory)

validate_customers = g.add_task("validate-customers", duration=3.0)
validate_customers.uses(cpu, 1.0).uses(ram, 2.0).uses(db, 2.0)
validate_customers.depends_on(ingest_customers)
```

**Validation details:**
- Each validates its corresponding ingest job
- Can run in parallel after respective ingestions complete
- Lower resource usage than ingestion

### Step 4: Data Transformation Jobs

```python
transform_sales = g.add_task("transform-sales", duration=6.0)
transform_sales.uses(cpu, 3.0).uses(ram, 6.0).uses(db, 2.0)
transform_sales.depends_on(validate_sales)

transform_inventory = g.add_task("transform-inventory", duration=5.0)
transform_inventory.uses(cpu, 3.0).uses(ram, 6.0).uses(db, 2.0)
transform_inventory.depends_on(validate_inventory)

transform_customers = g.add_task("transform-customers", duration=5.0)
transform_customers.uses(cpu, 3.0).uses(ram, 6.0).uses(db, 2.0)
transform_customers.depends_on(validate_customers)

transform_joined = g.add_task("transform-joined", duration=8.0)
transform_joined.uses(cpu, 4.0).uses(ram, 12.0).uses(db, 5.0)
transform_joined.depends_on(transform_sales)
transform_joined.depends_on(transform_inventory)
transform_joined.depends_on(transform_customers)
```

**Transformation details:**
- First three transforms can run in parallel (CPU 3+3+3 = 9 > 8, so limited by CPU)
- Joined transform waits for all three individual transforms
- Higher resource usage for joined task (complex joins)

### Step 5: Aggregation Jobs (Fan-out)

```python
aggregate_daily = g.add_task("aggregate-daily", duration=4.0)
aggregate_daily.uses(cpu, 2.0).uses(ram, 8.0).uses(db, 3.0)
aggregate_daily.depends_on(transform_joined)

aggregate_weekly = g.add_task("aggregate-weekly", duration=6.0)
aggregate_weekly.uses(cpu, 2.0).uses(ram, 10.0).uses(db, 3.0)
aggregate_weekly.depends_on(transform_joined)

aggregate_monthly = g.add_task("aggregate-monthly", duration=10.0)
aggregate_monthly.uses(cpu, 2.0).uses(ram, 12.0).uses(db, 3.0)
aggregate_monthly.depends_on(transform_joined)
```

**Aggregation details:**
- All three aggregations depend on the joined transform
- Can run in parallel after transform-joined completes
- Different durations based on aggregation complexity

### Step 6: Reporting Jobs (Complex Dependencies)

```python
report_sales = g.add_task("report-sales", duration=3.0)
report_sales.uses(cpu, 1.0).uses(ram, 2.0).uses(db, 1.0)
report_sales.depends_on(aggregate_daily)

report_inventory = g.add_task("report-inventory", duration=3.0)
report_inventory.uses(cpu, 1.0).uses(ram, 2.0).uses(db, 1.0)
report_inventory.depends_on(aggregate_daily)

report_customer = g.add_task("report-customer", duration=3.0)
report_customer.uses(cpu, 1.0).uses(ram, 2.0).uses(db, 1.0)
report_customer.depends_on(aggregate_daily)

report_executive = g.add_task("report-executive", duration=5.0)
report_executive.uses(cpu, 2.0).uses(ram, 4.0).uses(db, 2.0)
report_executive.depends_on(aggregate_weekly)

report_forecast = g.add_task("report-forecast", duration=7.0)
report_forecast.uses(cpu, 2.0).uses(ram, 6.0).uses(db, 2.0)
report_forecast.depends_on(aggregate_monthly)
```

**Reporting details:**
- First three reports depend on daily aggregation (can run in parallel)
- Executive report depends on weekly aggregation
- Forecast report depends on monthly aggregation
- Different resource usage based on report complexity

### Step 7: Cleanup Jobs (Fan-in)

```python
archive_data = g.add_task("archive-data", duration=5.0)
archive_data.uses(cpu, 1.0).uses(ram, 4.0).uses(db, 1.0)
archive_data.depends_on(report_sales)
archive_data.depends_on(report_inventory)
archive_data.depends_on(report_customer)
archive_data.depends_on(report_executive)
archive_data.depends_on(report_forecast)

cleanup_temp = g.add_task("cleanup-temp", duration=2.0)
cleanup_temp.uses(cpu, 1.0).uses(ram, 1.0).uses(db, 0.0)
cleanup_temp.depends_on(report_sales)
cleanup_temp.depends_on(report_inventory)
cleanup_temp.depends_on(report_customer)
cleanup_temp.depends_on(report_executive)
cleanup_temp.depends_on(report_forecast)
```

**Cleanup details:**
- Both cleanup jobs wait for all reports to complete (fan-in)
- Archive data stores processed data
- Cleanup removes temporary files
- Can run in parallel (no dependencies between them)

### Step 8: Solve and Verify Initial State

```python
execution_graph = g.solve()
ready = execution_graph.get_ready_tasks()
assert set(ready) == {"ingest-sales", "ingest-inventory", "ingest-customers"}, "Ingestion jobs should be ready"
```

**Expected behavior:**
- Three ingestion jobs ready to start
- Can run in parallel
- Resources available: CPU 8, RAM 32, DB 20

### Step 9: Verify Task Count

```python
total_tasks = len(g.tasks)
assert total_tasks == 20, f"Should have 20 tasks, got {total_tasks}"
```

**Task breakdown:**
- 3 ingestion jobs
- 3 validation jobs
- 4 transformation jobs
- 3 aggregation jobs
- 5 reporting jobs
- 2 cleanup jobs
- **Total: 20 tasks**

### Step 10: Execute Batch Pipeline

```python
print(f"Initial ready tasks: {execution_graph.get_ready_tasks()}")  # Output: Initial ready tasks: ['ingest-sales', 'ingest-inventory', 'ingest-customers']
```

```python
execution_graph.mark_complete("ingest-sales")
execution_graph.mark_complete("ingest-inventory")
execution_graph.mark_complete("ingest-customers")
ready = execution_graph.get_ready_tasks()
assert set(ready) == {"validate-sales", "validate-inventory", "validate-customers"}, "Validation jobs should be ready"
```

```python
execution_graph.mark_complete("validate-sales")
execution_graph.mark_complete("validate-inventory")
execution_graph.mark_complete("validate-customers")
ready = execution_graph.get_ready_tasks()
assert set(ready) == {"transform-sales", "transform-inventory", "transform-customers"}, "Transform jobs should be ready"
```

```python
execution_graph.mark_complete("transform-sales")
execution_graph.mark_complete("transform-inventory")
execution_graph.mark_complete("transform-customers")
ready = execution_graph.get_ready_tasks()
assert ready == ["transform-joined"], "Only joined transform should be ready"
```

```python
execution_graph.mark_complete("transform-joined")
ready = execution_graph.get_ready_tasks()
assert set(ready) == {"aggregate-daily", "aggregate-weekly", "aggregate-monthly"}, "Aggregation jobs should be ready"
```

```python
execution_graph.mark_complete("aggregate-daily")
execution_graph.mark_complete("aggregate-weekly")
execution_graph.mark_complete("aggregate-monthly")
ready = execution_graph.get_ready_tasks()
assert set(ready) == {"report-sales", "report-inventory", "report-customer", "report-executive", "report-forecast"}, "All reports should be ready"
```

```python
execution_graph.mark_complete("report-sales")
execution_graph.mark_complete("report-inventory")
execution_graph.mark_complete("report-customer")
execution_graph.mark_complete("report-executive")
execution_graph.mark_complete("report-forecast")
ready = execution_graph.get_ready_tasks()
assert set(ready) == {"archive-data", "cleanup-temp"}, "Cleanup jobs should be ready"
```

```python
execution_graph.mark_complete("archive-data")
execution_graph.mark_complete("cleanup-temp")
ready = execution_graph.get_ready_tasks()
assert ready == [], "All tasks completed"
```

## Key Takeaways

1. **Complex dependency graphs**: 20 tasks with multiple dependency levels
2. **Fan-out patterns**: Multiple tasks start from the same predecessor (aggregations)
3. **Fan-in patterns**: Multiple dependencies converge (cleanup jobs)
4. **Resource pooling**: Manage CPU, RAM, and database connections
5. **Batch execution**: Long-running sequential and parallel workflows

## Visualizing the Flow

```
ingest-sales ──→ validate-sales ──→ transform-sales ─┐
ingest-inventory ─→ validate-inventory ─→ transform-inventory ─┼→ transform-joined ─→ aggregate-daily ─┐
ingest-customers ─→ validate-customers ─→ transform-customers ─┘                         ├→ report-sales ─┐
                                                                                          │→ report-inventory ─┤
                                                                                          │→ report-customer ─┼→ archive-data
                                                              aggregate-weekly ─→ report-executive ─┤
                                                              aggregate-monthly ─→ report-forecast ─┘
```

## Related Concepts

- [CI/CD Pipeline](ci-cd-pipeline.md) - Sequential pipeline
- [Data Processing Workflow](data-processing-workflow.md) - Fan-out/fan-in patterns
- [API Documentation](../api.md) - Complete API reference
