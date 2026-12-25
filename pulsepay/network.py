"""Episode 2: Networking primitives for PulsePay (DNS TTL cache, TCP/TLS vs Keep-Alive,
HTTP/1.1 HoL vs HTTP/2 multiplexing vs HTTP/3 QUIC, and JSON vs compact binary gRPC framing).
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import socket
import struct
import threading
import time


@dataclass
class DnsRecord:
    hostname: str
    ip: str
    ttl_seconds: float
    stored_at: float


class DnsCache:
    """Minimal TTL-aware DNS cache illustrating cache hits vs stale-IP risks."""

    def __init__(self, resolver: dict[str, tuple[str, float]]) -> None:
        self._upstream = dict(resolver)
        self._cache: dict[str, DnsRecord] = {}
        self.upstream_lookups = 0
        self.cache_hits = 0

    def resolve(self, hostname: str, now: float) -> str:
        rec = self._cache.get(hostname)
        if rec is not None and (now - rec.stored_at) < rec.ttl_seconds:
            self.cache_hits += 1
            return rec.ip
        if hostname not in self._upstream:
            raise KeyError(f"NXDOMAIN: {hostname}")
        ip, ttl = self._upstream[hostname]
        self.upstream_lookups += 1
        self._cache[hostname] = DnsRecord(hostname=hostname, ip=ip, ttl_seconds=ttl, stored_at=now)
        return ip

    def update_upstream(self, hostname: str, new_ip: str, ttl: float) -> None:
        self._upstream[hostname] = (new_ip, ttl)


@dataclass(frozen=True)
class BatchLatencyResult:
    label: str
    requests: int
    handshakes: int
    total_ms: float
    avg_ms: float


def simulate_connection_batch(
    requests: int,
    rtt_ms: float = 40.0,
    server_work_ms: float = 10.0,
    *,
    keep_alive: bool,
    warm_pool: bool = False,
    tls_version: str = "1.3",
) -> BatchLatencyResult:
    """Model deterministic WAN RTT cost of fresh TCP+TLS handshakes vs Keep-Alive reuse.

    - TCP 3-way handshake costs 1 RTT (SYN -> SYN-ACK -> ACK; client sends TLS ClientHello with ACK).
    - TLS 1.3 handshake costs 1 RTT (TLS 1.2 costs 2 RTTs).
    - HTTP request + response costs 1 RTT + server_work_ms.
    """
    if requests <= 0:
        raise ValueError("requests must be positive")
    tls_rtts = 1 if tls_version == "1.3" else 2
    handshake_ms = (1 + tls_rtts) * rtt_ms
    req_ms = rtt_ms + server_work_ms

    if not keep_alive:
        handshakes = requests
        total_ms = requests * (handshake_ms + req_ms)
        label = f"Fresh TCP + TLS {tls_version} per request"
    elif warm_pool:
        handshakes = 0
        total_ms = requests * req_ms
        label = "HTTP Keep-Alive (warm pool)"
    else:
        handshakes = 1
        total_ms = handshake_ms + requests * req_ms
        label = f"HTTP Keep-Alive (1 TLS {tls_version} handshake)"

    return BatchLatencyResult(
        label=label,
        requests=requests,
        handshakes=handshakes,
        total_ms=round(total_ms, 1),
        avg_ms=round(total_ms / requests, 1),
    )


@dataclass(frozen=True)
class ProtocolResult:
    protocol: str
    sockets: int
    fast_p99_ms: float
    total_ms: float


def simulate_protocol_batch(
    work_ms_list: list[float],
    rtt_ms: float = 10.0,
    packet_loss_stall_ms: float = 0.0,
    lost_stream_index: int = 0,
) -> dict[str, ProtocolResult]:
    """Compare HTTP/1.1 (1 conn), HTTP/1.1 (6 conns), HTTP/2 (1 conn), and HTTP/3 QUIC (1 conn).

    Under packet loss on one stream:
    - HTTP/2 over TCP stalls ALL active streams on that TCP connection until retransmission arrives.
    - HTTP/3 over QUIC/UDP isolates the stall strictly to the affected stream.
    """
    if not work_ms_list:
        raise ValueError("work_ms_list must be non-empty")

    # 1. HTTP/1.1 over 1 persistent connection (strict sequential HoL blocking)
    elapsed = 0.0
    h1_1_latencies: list[float] = []
    for idx, w in enumerate(work_ms_list):
        stall = packet_loss_stall_ms if idx == lost_stream_index else 0.0
        elapsed += rtt_ms + w + stall
        h1_1_latencies.append(elapsed)
    h1_1_total = elapsed

    # 2. HTTP/1.1 over 6 parallel browser connections (earliest-free lane scheduling)
    lanes = [0.0] * min(6, len(work_ms_list))
    h1_6_latencies: list[float] = []
    for idx, w in enumerate(work_ms_list):
        lane = min(range(len(lanes)), key=lambda i: lanes[i])
        stall = packet_loss_stall_ms if idx == lost_stream_index else 0.0
        lanes[lane] += rtt_ms + w + stall
        h1_6_latencies.append(lanes[lane])
    h1_6_total = max(lanes)

    # 3. HTTP/2 over 1 TCP connection (multiplexed streams, but TCP-level HoL on packet loss)
    h2_latencies = [rtt_ms + w + packet_loss_stall_ms for w in work_ms_list]
    h2_total = max(h2_latencies)

    # 4. HTTP/3 over QUIC/UDP (multiplexed + independent stream recovery on packet loss)
    h3_latencies = [
        rtt_ms + w + (packet_loss_stall_ms if idx == lost_stream_index else 0.0)
        for idx, w in enumerate(work_ms_list)
    ]
    h3_total = max(h3_latencies)

    def fast_max(latencies: list[float]) -> float:
        fast_vals = [lat for idx, lat in enumerate(latencies) if idx != lost_stream_index]
        return round(max(fast_vals) if fast_vals else latencies[0], 1)

    return {
        "http1_1conn": ProtocolResult("HTTP/1.1 (1 conn)", 1, fast_max(h1_1_latencies), round(h1_1_total, 1)),
        "http1_6conn": ProtocolResult("HTTP/1.1 (6 conns)", len(lanes), fast_max(h1_6_latencies), round(h1_6_total, 1)),
        "http2": ProtocolResult("HTTP/2 (1 TCP conn)", 1, fast_max(h2_latencies), round(h2_total, 1)),
        "http3": ProtocolResult("HTTP/3 (QUIC / UDP)", 1, fast_max(h3_latencies), round(h3_total, 1)),
    }


@dataclass(frozen=True)
class PaymentEvent:
    payment_id: str
    merchant_id: str
    user_id: str
    amount_cents: int
    currency_code: int     # 1=USD, 2=INR, 3=EUR
    status_code: int       # 1=AUTHORIZED, 2=CAPTURED, 3=FAILED
    fraud_score_bps: int   # 0..10000 basis points
    timestamp_ms: int


def encode_payment_json(ev: PaymentEvent) -> bytes:
    """Compact JSON encoding (what REST APIs send over the wire)."""
    return json.dumps(
        {
            "payment_id": ev.payment_id,
            "merchant_id": ev.merchant_id,
            "user_id": ev.user_id,
            "amount_cents": ev.amount_cents,
            "currency_code": ev.currency_code,
            "status_code": ev.status_code,
            "fraud_score_bps": ev.fraud_score_bps,
            "timestamp_ms": ev.timestamp_ms,
        },
        separators=(",", ":"),
    ).encode("utf-8")


def decode_payment_json(raw: bytes) -> PaymentEvent:
    d = json.loads(raw.decode("utf-8"))
    return PaymentEvent(
        payment_id=d["payment_id"],
        merchant_id=d["merchant_id"],
        user_id=d["user_id"],
        amount_cents=d["amount_cents"],
        currency_code=d["currency_code"],
        status_code=d["status_code"],
        fraud_score_bps=d["fraud_score_bps"],
        timestamp_ms=d["timestamp_ms"],
    )


_HEADER_FMT = ">BBBBIHHQ"  # 3 string lengths (1B each), status/currency (1B), amount (4B), fraud (2B), pad (2B), ts (8B)


def encode_payment_binary(ev: PaymentEvent) -> bytes:
    """Compact schema-driven binary wire frame (Protobuf/gRPC principle: no repeated field names)."""
    p = ev.payment_id.encode("utf-8")
    m = ev.merchant_id.encode("utf-8")
    u = ev.user_id.encode("utf-8")
    flags = ((ev.currency_code & 0x0F) << 4) | (ev.status_code & 0x0F)
    header = struct.pack(_HEADER_FMT, len(p), len(m), len(u), flags, ev.amount_cents, ev.fraud_score_bps, 0, ev.timestamp_ms)
    return header + p + m + u


def decode_payment_binary(raw: bytes) -> PaymentEvent:
    hdr_size = struct.calcsize(_HEADER_FMT)
    lp, lm, lu, flags, amount_cents, fraud_bps, _pad, ts_ms = struct.unpack(_HEADER_FMT, raw[:hdr_size])
    pos = hdr_size
    payment_id = raw[pos:pos + lp].decode("utf-8"); pos += lp
    merchant_id = raw[pos:pos + lm].decode("utf-8"); pos += lm
    user_id = raw[pos:pos + lu].decode("utf-8")
    return PaymentEvent(
        payment_id=payment_id,
        merchant_id=merchant_id,
        user_id=user_id,
        amount_cents=amount_cents,
        currency_code=(flags >> 4) & 0x0F,
        status_code=flags & 0x0F,
        fraud_score_bps=fraud_bps,
        timestamp_ms=ts_ms,
    )


def measure_real_loopback_tcp(num_requests: int = 200) -> tuple[float, float]:
    """Run a real local OS TCP loopback benchmark: fresh socket per request vs 1 Keep-Alive socket.

    Returns (fresh_ms, keep_alive_ms).
    """
    ready = threading.Event()
    port_holder: list[int] = []
    stop_flag = threading.Event()

    def server_loop() -> None:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", 0))
        srv.listen(128)
        srv.settimeout(0.2)
        port_holder.append(srv.getsockname()[1])
        ready.set()
        try:
            while not stop_flag.is_set():
                try:
                    conn, _ = srv.accept()
                except socket.timeout:
                    continue
                with conn:
                    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    while True:
                        data = conn.recv(64)
                        if not data:
                            break
                        conn.sendall(b"OK\n")
        finally:
            srv.close()

    t = threading.Thread(target=server_loop, daemon=True)
    t.start()
    ready.wait(timeout=2.0)
    port = port_holder[0]

    try:
        # Fresh TCP connection per request
        t0 = time.perf_counter()
        for _ in range(num_requests):
            with socket.create_connection(("127.0.0.1", port), timeout=2.0) as s:
                s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                s.sendall(b"PING\n")
                s.recv(64)
        fresh_ms = (time.perf_counter() - t0) * 1000.0

        # Single Keep-Alive connection reused across all requests
        t1 = time.perf_counter()
        with socket.create_connection(("127.0.0.1", port), timeout=2.0) as s:
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            for _ in range(num_requests):
                s.sendall(b"PING\n")
                s.recv(64)
        keep_alive_ms = (time.perf_counter() - t1) * 1000.0
    finally:
        stop_flag.set()
        t.join(timeout=2.0)

    return round(fresh_ms, 2), round(keep_alive_ms, 2)
