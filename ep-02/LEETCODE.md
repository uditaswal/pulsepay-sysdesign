# Episode 2 Practice Problems — Networking, Protocols & API Design

> **Getting the answer is the easy part.** Any AI coding agent can write a working textbook snippet or box-and-arrow networking diagram in five seconds. Use these prompts to test whether **you** can spot hidden handshake overhead, head-of-line blocking, stale DNS caches, timeout cascades, and proxy buffering traps that an agent quietly misses.

## Curated LeetCode Design & Networking-Adjacent Problems

| # | Problem | Link | Networking / Systems Angle to Focus On |
| --- | --- | --- | --- |
| 359 | **Logger Rate Limiter** | https://leetcode.com/problems/logger-rate-limiter/ | Edge API Gateway rate-limiting per client IP / API key before traffic reaches backends |
| 362 | **Design Hit Counter** | https://leetcode.com/problems/design-hit-counter/ | Tracking sliding-window RPS & connection-pool saturation inside a reverse proxy |
| 706 | **Design HashMap** | https://leetcode.com/problems/design-hashmap/ | How DNS caches, HTTP/2 HPACK dynamic header tables, and connection pools index active entries |
| 353 | **Design Snake Game** *(or Event Stream Queue)* | https://leetcode.com/problems/design-snake-game/ | Ordered bounded stream buffers vs out-of-order packet arrival & backpressure |
| 146 | **LRU Cache** | https://leetcode.com/problems/lru-cache/ | Designing a bounded DNS resolver cache with TTL expiration and LRU eviction |

## Self-Guided PulsePay Lab Extensions (`ep-02/load_test.py`)
1. **DNS TTL Failover Drill:** Extend `DnsCache` in `pulsepay/network.py` to support **stale-while-revalidate** (serving a cached IP for up to 5 s while asynchronously refreshing) so an upstream DNS hiccup does not stall live checkouts.
2. **TLS 1.2 vs TLS 1.3 Comparison:** Run `simulate_connection_batch(..., tls_version="1.2")` vs `"1.3"` at `120 ms` cross-continent RTT and calculate how much latency TLS 1.3 saves on cold mobile connections.
3. **SSE Heartbeat Simulator:** Add a streaming timeout check to `ep-02/load_test.py` proving how a 60 s proxy idle timeout disconnects a 65 s reasoning LLM call unless a `: ping` heartbeat arrives every 15 s.
