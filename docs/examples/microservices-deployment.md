# Microservices Deployment

## Overview

This example demonstrates rolling updates for microservices with ordered deployment phases, critical path identification, resource limits, and mutex constraints for database operations.

## Problem Description

A microservices application consists of multiple services that must be deployed in a specific order:

**Deployment Phases:**

1. **Database Layer:**
   - `db-migrate`: Run database migrations
   - `db-seed`: Seed initial data

2. **Core Services:**
   - `auth-service`: Authentication service
   - `user-service`: User management service
   - `config-service`: Configuration service

3. **Business Logic Services:**
   - `order-service`: Order processing service
   - `inventory-service`: Inventory management service
   - `payment-service`: Payment processing service

4. **Frontend Services:**
   - `api-gateway`: API gateway
   - `web-frontend`: Web UI

**Constraints:**
- Services must be deployed in order (core → business → frontend)
- Database operations (`db-migrate`, `db-seed`) must run sequentially (mutex)
- All services depend on database operations
- Limited CPU and RAM during deployment

Available resources:
- **CPU**: 4 cores
- **RAM**: 16 GB
- **Database Connections**: 10 connections

## Solution

### Step 1: Define Resources

```python
from satisfy import Graph, Resource

g = Graph()
```

```python
cpu = Resource(id="cpu", limit=4.0)
ram = Resource(id="ram", limit=16.0)
db = Resource(id="db", limit=10.0)
```

**Why these values?**
- CPU: 4 cores for parallel service deployment
- RAM: 16 GB for service containers
- Database: 10 connection pool limit

### Step 2: Database Operations (Mutex Constraint)

```python
db_migrate = g.add_task("db-migrate", duration=3.0)
db_migrate.uses(cpu, 1.0).uses(ram, 2.0).uses(db, 5.0)

db_seed = g.add_task("db-seed", duration=2.0)
db_seed.uses(cpu, 1.0).uses(ram, 2.0).uses(db, 5.0)
db_seed.mutually_exclusive_with(db_migrate)
```

**Database operation details:**
- `db-migrate`: 3 minutes, runs database schema migrations
- `db-seed`: 2 minutes, seeds initial data
- **Mutex constraint**: These tasks cannot run at the same time
  - Database operations are sensitive and must be sequential
  - Prevents race conditions and data corruption
  - Ensures migrations complete before seeding

### Step 3: Core Services (Phase 1)

```python
auth_service = g.add_task("auth-service", duration=2.0)
auth_service.uses(cpu, 1.0).uses(ram, 3.0).uses(db, 2.0)
auth_service.depends_on(db_migrate)
auth_service.depends_on(db_seed)

config_service = g.add_task("config-service", duration=1.5)
config_service.uses(cpu, 1.0).uses(ram, 2.0).uses(db, 1.0)
config_service.depends_on(db_migrate)
config_service.depends_on(db_seed)

user_service = g.add_task("user-service", duration=2.0)
user_service.uses(cpu, 1.0).uses(ram, 3.0).uses(db, 2.0)
user_service.depends_on(db_migrate)
user_service.depends_on(db_seed)
```

**Core services details:**
- All core services wait for both database operations to complete
- Can deploy in parallel after database is ready
- `auth-service`: 2 minutes, authentication logic
- `config-service`: 1.5 minutes, configuration management
- `user-service`: 2 minutes, user management

**Why wait for both database operations?**
- Migrations update schema
- Seeding populates initial data
- Services need both to function correctly

### Step 4: Business Logic Services (Phase 2)

```python
order_service = g.add_task("order-service", duration=2.5)
order_service.uses(cpu, 1.0).uses(ram, 3.0).uses(db, 2.0)
order_service.depends_on(auth_service)
order_service.depends_on(config_service)
order_service.depends_on(user_service)

inventory_service = g.add_task("inventory-service", duration=2.5)
inventory_service.uses(cpu, 1.0).uses(ram, 3.0).uses(db, 2.0)
inventory_service.depends_on(auth_service)
inventory_service.depends_on(config_service)
inventory_service.depends_on(user_service)

payment_service = g.add_task("payment-service", duration=2.0)
payment_service.uses(cpu, 1.0).uses(ram, 3.0).uses(db, 2.0)
payment_service.depends_on(auth_service)
payment_service.depends_on(config_service)
payment_service.depends_on(user_service)
```

**Business logic services details:**
- All depend on all core services (auth, config, user)
- Can deploy in parallel after core services are ready
- `order-service`: 2.5 minutes, order processing
- `inventory-service`: 2.5 minutes, inventory management
- `payment-service`: 2.0 minutes, payment processing

**Why depend on all core services?**
- Order service needs auth for user authentication
- Inventory service needs config for settings
- Payment service needs user service for user data

### Step 5: Frontend Services (Phase 3)

```python
api_gateway = g.add_task("api-gateway", duration=1.5)
api_gateway.uses(cpu, 1.0).uses(ram, 2.0).uses(db, 1.0)
api_gateway.depends_on(order_service)
api_gateway.depends_on(inventory_service)
api_gateway.depends_on(payment_service)

web_frontend = g.add_task("web-frontend", duration=2.0)
web_frontend.uses(cpu, 1.0).uses(ram, 2.0).uses(db, 0.0)
web_frontend.depends_on(api_gateway)
```

**Frontend services details:**
- `api-gateway`: 1.5 minutes, routes requests to backend services
  - Depends on all business logic services
  - Entry point for all API requests
- `web-frontend`: 2.0 minutes, web UI
  - Depends on api-gateway
  - Final layer of deployment

### Step 6: Solve and Verify Initial State

```python
execution_graph = g.solve()
ready = execution_graph.get_ready_tasks()
assert len(ready) == 1, "Only one database operation should be ready"
assert ready[0] in {"db-migrate", "db-seed"}, "Either db-migrate or db-seed should be ready"
```

**Expected behavior:**
- Only one database operation is initially ready (mutex constraint encoded as dependency)
- The other database operation will become ready after the first completes
- No other tasks can start until database operations complete

### Step 7: Execute Database Phase

```python
print(f"Initial ready tasks: {execution_graph.get_ready_tasks()}")  # Output: Initial ready tasks: ['db-migrate']
```

```python
first_db_task = ready[0]
execution_graph.mark_complete(first_db_task)
ready = execution_graph.get_ready_tasks()
assert len(ready) == 1, "The other database operation should be ready"
assert ready[0] in {"db-migrate", "db-seed"} and ready[0] != first_db_task, "Should be the other database task"
```

**After first database operation:**
- The other database operation is now ready
- Mutex constraint ensures they run sequentially (encoded as additional dependencies)
- All other services still wait for both database operations

```python
execution_graph.mark_complete(ready[0])
ready = execution_graph.get_ready_tasks()
assert set(ready) == {"auth-service", "config-service", "user-service"}, "Core services should be ready"
```

**After second database operation:**
- All core services become ready
- Can deploy in parallel
- Database is now ready for use

### Step 8: Execute Core Services Phase

```python
execution_graph.mark_complete("auth-service")
execution_graph.mark_complete("config-service")
execution_graph.mark_complete("user-service")
ready = execution_graph.get_ready_tasks()
assert set(ready) == {"order-service", "inventory-service", "payment-service"}, "Business logic services should be ready"
```

**After core services:**
- All business logic services become ready
- Can deploy in parallel
- Core services are now available

### Step 9: Execute Business Logic Services Phase

```python
execution_graph.mark_complete("order-service")
execution_graph.mark_complete("inventory-service")
execution_graph.mark_complete("payment-service")
ready = execution_graph.get_ready_tasks()
assert ready == ["api-gateway"], "Only api-gateway should be ready"
```

**After business logic services:**
- `api-gateway` becomes ready
- Depends on all business logic services
- Frontend layer starts

### Step 10: Execute Frontend Services Phase

```python
execution_graph.mark_complete("api-gateway")
ready = execution_graph.get_ready_tasks()
assert ready == ["web-frontend"], "Only web-frontend should be ready"
```

```python
execution_graph.mark_complete("web-frontend")
ready = execution_graph.get_ready_tasks()
assert ready == [], "All deployment tasks completed"
```

**Final state:**
- All services deployed successfully
- Deployment complete

### Step 11: Verify Task Count

```python
total_tasks = len(g.tasks)
assert total_tasks == 10, f"Should have 10 tasks, got {total_tasks}"
```

**Task breakdown:**
- 2 database operations
- 3 core services
- 3 business logic services
- 2 frontend services
- **Total: 10 tasks**

## Key Takeaways

1. **Mutex constraints**: Use `mutually_exclusive_with()` for tasks that cannot run simultaneously
2. **Ordered deployment phases**: Dependencies ensure services deploy in the correct order
3. **Critical path identification**: Database → Core → Business → Frontend is the critical path
4. **Parallel deployment**: Independent services within each phase can deploy in parallel
5. **Resource limits**: Respect CPU, RAM, and database connection limits

## Visualizing the Flow

```
db-migrate ↕ (mutex)
db-seed    ↕
    ↓
auth-service ─┐
config-service ├──→ order-service ─┐
user-service  └─→ inventory-service ─┼→ api-gateway → web-frontend
               └→ payment-service ─┘
```

- **Mutex constraint**: db-migrate and db-seed run sequentially
- **Phase 1**: Core services (auth, config, user) deploy in parallel
- **Phase 2**: Business logic services (order, inventory, payment) deploy in parallel
- **Phase 3**: Frontend services (api-gateway, web-frontend) deploy sequentially

## Deployment Strategy

**Rolling Update Benefits:**
- Zero downtime deployment
- Gradual rollout allows monitoring
- Easy rollback if issues detected
- Services remain available during update

**Mutex Constraint Importance:**
- Database operations are critical and sensitive
- Sequential execution prevents race conditions
- Ensures data consistency
- Prevents service failures due to incomplete migrations

## Related Concepts

- [CI/CD Pipeline](ci-cd-pipeline.md) - Build and test pipelines
- [Batch Job Orchestration](batch-job-orchestration.md) - Complex dependency graphs
- [API Documentation](../api.md) - Complete API reference
