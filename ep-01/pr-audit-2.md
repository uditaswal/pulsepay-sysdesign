# Audit This Buggy AI Architecture PR #2 — Unbounded DB Connections on Scale-Out

## Scenario
PulsePay scales from 2 API containers to 16 API containers for a flash sale. Suddenly, Postgres crashes with `FATAL: sorry, too many clients already`. Here is the AI-generated DB helper:

```python
def record_payment(order_id: str, amount_cents: int):
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    with conn.cursor() as cur:
        cur.execute("INSERT INTO payments (order_id, amount_cents) VALUES (%s, %s)", (order_id, amount_cents))
    conn.commit()
    conn.close()
```

## Your Audit Questions
1. Why does opening a fresh TCP + TLS + Postgres connection on every request kill both latency and stability?
2. Even with a pool of `20` connections per container, what happens at `16` containers against a DB with `max_connections = 100`?
3. What two architectural pieces fix this cleanly?

---

<details>
<summary>Reveal Answer & Fix</summary>

1. Every request pays full TCP/TLS/auth handshake overhead + allocates a Postgres backend process (~5–10 MB RAM each); a burst of 150 concurrent requests instantly hits `max_connections`.
2. `16 × 20 = 320` connections > `100` limit — scaling app servers **caused** a DB outage.
3. **Fix:** Use a bounded per-replica connection pool (e.g., `pool_size=5`) **plus** a transaction-mode connection pooler (**PgBouncer**) in front of Postgres.
</details>
