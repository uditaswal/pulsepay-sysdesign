# Episode 2 Cheat Sheet — Networking for System Designers (DNS, TCP/TLS, HTTP/2, HTTP/3 & gRPC)

## 1. DNS Resolution & TTL Trade-offs
- **Resolution chain:** Browser/OS cache → Recursive Resolver (ISP / 1.1.1.1 / CoreDNS) → Root (`.`) → TLD (`.com`) → Authoritative Nameserver → `A`/`AAAA` IP.
- **TTL trap:** Long TTL (24h) reduces lookup load but slows disaster failover. Short TTL (30–60s) speeds failover but raises DNS QPS. Never ignore TTL in long-running clients (e.g., JVM or custom pools caching IPs forever).

## 2. TCP + TLS 1.3 Handshake Cost vs HTTP Keep-Alive
- **Fresh HTTPS connection:** `1 RTT` (TCP SYN / SYN-ACK / ACK) + `1 RTT` (TLS 1.3 key exchange) + `1 RTT` (HTTP request/response) = **3 RTTs** before payload arrives (4 RTTs on TLS 1.2).
- **Warm Keep-Alive pool:** **1 RTT** + server work. On 20 sequential calls at 40 ms RTT, Keep-Alive cuts latency from **2,600 ms → 1,000 ms (2.6× faster)** and eliminates **95–100%** of handshakes & ephemeral port exhaustion (`TIME_WAIT`).
- **Rule:** Never call bare `requests.get()` inside a service loop. Reuse one `requests.Session()` or `httpx.Client(http2=True)` with explicit `(connect_timeout, read_timeout)`.

## 3. HTTP/1.1 vs HTTP/2 vs HTTP/3 (QUIC)
| Protocol | Transport | Multiplexing | Head-of-Line (HoL) Blocking | Best For |
| --- | --- | --- | --- | --- |
| **HTTP/1.1** | TCP | None (browsers open 6 conns) | Application + TCP HoL | Legacy webhooks, simple proxies |
| **HTTP/2** | TCP | Yes (binary frames, 1 conn, HPACK) | TCP HoL on packet loss | Microservices, gRPC, datacenter APIs |
| **HTTP/3** | QUIC (UDP) | Yes (independent streams, QPACK) | **None** + Wi-Fi→5G migration | Mobile clients, lossy WAN edges, CDNs |

## 4. REST vs gRPC vs GraphQL
- **REST (JSON over HTTP/1.1 or HTTP/2):** Public APIs, browser-friendly, easy caching, verbose repeated field names (~192 B per PulsePay event).
- **gRPC (Protobuf binary over HTTP/2):** Internal service-to-service (East-West), strict `.proto` contracts, **3.31× smaller payloads (58 B vs 192 B JSON)**, native bidirectional streaming.
- **GraphQL:** Flexible client-driven queries for complex BFF UIs — watch out for N+1 queries and lost HTTP GET caching.

## 5. AI Era Streaming Traps (SSE vs gRPC)
- **LLM token streaming** uses **SSE (`text/event-stream`)** to browsers and **gRPC server-streaming** internally.
- **Proxy pitfalls:** Default Nginx `proxy_buffering on` swallows tokens until the buffer fills; default `proxy_read_timeout 60s` kills slow reasoning models. Fix: disable buffering (`X-Accel-Buffering: no`), set explicit streaming read timeouts, and send `: ping\n\n` heartbeats every 15s.

## 6. Network-Safe Prompt Template for Your AI Agent
```text
Build the PulsePay fraud-scoring client and LLM explanation stream:
- Reuse a single shared httpx.Client(http2=True, limits=httpx.Limits(max_connections=50)) — zero per-request connections.
- Always set explicit connect=2.0s and read=5.0s timeouts on internal RPCs; never leave timeouts unbounded.
- Use Protobuf/gRPC (or compact binary framing) for internal payment-to-fraud RPCs; keep public /v1/payments REST JSON.
- For SSE token streaming: set Content-Type: text/event-stream, Cache-Control: no-cache, X-Accel-Buffering: no, and emit a heartbeat comment every 15s.
```
