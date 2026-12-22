# Episode 1 Cheat Sheet — From 1 Server to 100k RPS

## 1. Vertical vs Horizontal Scaling
- **Vertical (scale up):** Bigger CPU/RAM on one box. Fast to start, hits a hard hardware & cost ceiling, and remains a **Single Point of Failure (SPOF)**.
- **Horizontal (scale out):** Add stateless servers behind a load balancer. Survives node crashes and scales linearly — **only if your app servers hold zero local session state**.

## 2. The Stateless Rule
- Never store user sessions, shopping carts, or rate-limit counters in a Python global `dict` inside an API server.
- Externalize state into a shared store (Redis / PostgreSQL) so **any** server behind the load balancer can serve **any** request.

## 3. N+1 Capacity Sizing Formula
```text
servers_needed = ceil(peak_rps / per_server_rps) + spare
Example: ceil(170 / 50) + 1 = 4 + 1 = 5 servers
```
- Provisioning `N + 1` means losing one server during peak traffic still leaves 100% capacity (`4 × 50 = 200 RPS >= 170 RPS`) with **zero dropped requests**.

## 4. Connection Pool Math (The Hidden Bottleneck)
- Scaling from 1 app server to 20 app servers with 20 DB connections each = **400 DB connections** — instantly exhausting Postgres default `max_connections = 100`.
- Always bound per-worker pool size AND put a connection pooler (PgBouncer / RDS Proxy) in front of the database.

## 5. Scale-Bounded Prompt Template for Your AI Agent
```text
Design the PulsePay checkout API service to handle 200 peak RPS across 5 stateless replicas behind an L7 load balancer.
Constraints:
- Zero in-memory session state (store sessions in Redis with TTL).
- Expose GET /healthz checking DB + Redis readiness.
- Cap SQLAlchemy pool_size=5, max_overflow=5 per replica so 5 replicas never exceed 50 DB connections.
- Never open a new DB connection per request.
```
