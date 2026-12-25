# Audit This Buggy AI Architecture PR #1 — Per-Request Connections & Missing Timeouts

## Scenario
You asked an AI coding agent to call PulsePay's internal Fraud Scoring and FX Rate microservices during checkout. It runs cleanly on localhost in 15 ms and passes every unit test. In staging across regions (40 ms RTT), checkout P99 jumps past 2 seconds and workers eventually freeze with `Cannot assign requested address`.

```python
import requests

def enrich_checkout(order_ids: list[str], fraud_url: str) -> list[dict]:
    results = []
    for oid in order_ids:
        # AI agent calls bare requests.get() on every iteration with no timeout!
        resp = requests.get(f"{fraud_url}/score/{oid}")
        resp.raise_for_status()
        results.append(resp.json())
    return results
```

## Your Audit Questions
1. What happens at the TCP and TLS layer on every iteration of `for oid in order_ids`?
2. Why does this trigger `Cannot assign requested address` under high RPS?
3. What happens to your PulsePay worker threads if `fraud_url` stalls silently and stops sending packets?

---

<details>
<summary>Reveal Answer & Fix</summary>

1. Bare `requests.get()` creates a brand-new `Session`, opens a fresh TCP 3-way handshake + TLS 1.3 handshake (`2 RTTs`), sends one request (`1 RTT`), and tears down the socket every time. On 20 calls at 40 ms RTT, that wastes `1,600 ms` on redundant handshakes alone.
2. Rapidly opening and closing thousands of short-lived sockets exhausts the host's ephemeral ports (`TIME_WAIT` buckets, ~28k–60k ports) until the OS kernel refuses new outbound connections.
3. With no `timeout=` parameter, `requests` waits **forever** — a single hung upstream socket permanently pins a checkout worker thread until the entire fleet deadlocks.

**Fix:**
```python
import httpx

# Shared module-level client with Keep-Alive connection pool + HTTP/2 + strict timeouts
CLIENT = httpx.Client(
    http2=True,
    timeout=httpx.Timeout(connect=2.0, read=3.0, write=3.0, pool=2.0),
    limits=httpx.Limits(max_connections=100, max_keepalive_connections=40),
)

def enrich_checkout(order_ids: list[str], fraud_url: str) -> list[dict]:
    results = []
    for oid in order_ids:
        resp = CLIENT.get(f"{fraud_url}/score/{oid}")
        resp.raise_for_status()
        results.append(resp.json())
    return results
```
</details>
