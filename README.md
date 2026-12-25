# PulsePay — System Design for the AI Era (30-Episode Python Companion Repo)

> **From 1 server to 100k RPS: real distributed-systems architecture, benchmarks & AI-PR audits — 100% runnable locally for $0.**

This is the official companion repository for the **System Design for the AI Era** YouTube series (building on our earlier 37-lesson System Design overview video).
While the videos teach architecture visually with side-by-side Pseudocode, Python, and JavaScript snippets, this repository maintains one clean, runnable **Python** codebase (`pulsepay/`) that evolves across 30 episodes into a resilient payments, notifications & AI fraud-scoring platform.

## What You Get Every Episode

Each episode (`ep-01/`, `ep-02/`, …) contains:
- **`CHEATSHEET.md`** — 1-page architecture, trade-offs & prompting cheat sheet
- **`load_test.py`** — runnable $0 local simulation/benchmark proving real latency, throughput & failover numbers
- **`pr-audit-1.md` & `pr-audit-2.md`** — 2 realistic "Audit this buggy AI architecture PR" exercises
- **`quiz.py`** — interactive terminal quiz with explanations (`python3 ep-02/quiz.py`)
- **`PRACTICE.md` / `LEETCODE.md`** — curated LeetCode Design & System Design practice prompts

> **How to use the practice problems:** Getting a textbook diagram or passing snippet is the easy part — any AI agent can draw boxes and arrows in 5 seconds. Use these prompts to test whether **you** can spot the real bottleneck, size servers + connection pools, and audit the trade-offs an agent misses.

## Quickstart

```bash
git clone https://github.com/uditaswal/pulsepay-sysdesign.git
cd pulsepay-sysdesign

# Episode 1 — Scaling Roadmap & Stateless Load Balancing
python3 ep-01/load_test.py
python3 -m unittest discover -s ep-01 -v

# Episode 2 — Networking (TCP/TLS vs Keep-Alive, HTTP/2 vs HTTP/3, JSON vs Binary gRPC)
python3 ep-02/load_test.py
python3 ep-02/quiz.py
python3 -m unittest discover -s ep-02 -v
```

## Course Progress

| Episode | Topic | Folder |
| --- | --- | --- |
| **Ep 01** | From 1 Server to 100k RPS: The Real Scaling Roadmap | [`ep-01/`](ep-01/) |
| **Ep 02** | Networking for System Designers: DNS, TCP/TLS, HTTP/2, HTTP/3 & gRPC | [`ep-02/`](ep-02/) |
| **Ep 03** | Latency Numbers, Tail Latency (P99) & Capacity/Cost Estimation *(coming next)* | — |
