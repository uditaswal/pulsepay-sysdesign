# Episode 1 Curated Practice Problems (LeetCode Design & System Design)

> **Important mindset:** Getting a textbook box-and-arrow diagram or working snippet is the easy part — any AI agent can generate one in 5 seconds.
> Use these problems to test whether **you** can spot the statefulness trap, calculate `N+1` capacity + connection-pool limits, and design for node failures.

## Recommended Problems for Episode 1 (Scaling Roadmap & Load Balancing)

| # | Problem | Link | What to Focus On |
| --- | --- | --- | --- |
| 362 | **Design Hit Counter** | https://leetcode.com/problems/design-hit-counter/ | Single-node vs distributed request counting across multiple replicas |
| 359 | **Logger Rate Limiter** | https://leetcode.com/problems/logger-rate-limiter/ | Why in-memory maps break when scaled horizontally |
| 146 | **LRU Cache** | https://leetcode.com/problems/lru-cache/ | Protecting your DB when stateless app servers scale out |
| SD | **Design a Load Balancer & Health-Check Fleet** | Self-guided in `ep-01/load_test.py` | Extend `LoadBalancer` with weighted round-robin and automatic recovery probes |
