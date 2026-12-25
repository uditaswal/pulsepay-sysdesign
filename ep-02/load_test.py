#!/usr/bin/env python3
"""Episode 2 runnable $0 local networking benchmark for PulsePay.

Measures:
  1. TCP + TLS 1.3 handshake cost vs HTTP Keep-Alive reuse (WAN RTT model + real OS loopback sockets)
  2. HTTP/1.1 head-of-line blocking vs HTTP/2 multiplexing vs HTTP/3 QUIC under packet loss
  3. REST JSON vs compact schema-driven binary wire framing (gRPC/Protobuf principle)
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pulsepay.network import (
    PaymentEvent,
    decode_payment_binary,
    decode_payment_json,
    encode_payment_binary,
    encode_payment_json,
    measure_real_loopback_tcp,
    simulate_connection_batch,
    simulate_protocol_batch,
)


def main() -> None:
    print("=== 1) TCP + TLS 1.3 Handshake vs Keep-Alive (20 calls, 40 ms RTT, 10 ms work) ===")
    fresh_13 = simulate_connection_batch(20, rtt_ms=40.0, server_work_ms=10.0, keep_alive=False, tls_version="1.3")
    ka_cold = simulate_connection_batch(20, rtt_ms=40.0, server_work_ms=10.0, keep_alive=True, warm_pool=False, tls_version="1.3")
    ka_warm = simulate_connection_batch(20, rtt_ms=40.0, server_work_ms=10.0, keep_alive=True, warm_pool=True, tls_version="1.3")
    for res in (fresh_13, ka_cold, ka_warm):
        print(f"  {res.label:<42} | handshakes={res.handshakes:>2} | total={res.total_ms:>6.1f} ms | avg={res.avg_ms:>5.1f} ms")
    print(f"  -> Keep-Alive warm speedup: {fresh_13.total_ms / ka_warm.total_ms:.2f}x faster ({100 - ka_cold.handshakes / fresh_13.handshakes * 100:.0f}% fewer handshakes)")

    fresh_lo, ka_lo = measure_real_loopback_tcp(200)
    print(f"  [Real local OS loopback, 200 TCP calls] fresh={fresh_lo:.2f} ms vs keep-alive={ka_lo:.2f} ms ({fresh_lo / max(ka_lo, 0.01):.1f}x faster)\n")

    print("=== 2) HTTP/1.1 HoL vs HTTP/2 Multiplexing vs HTTP/3 QUIC (12 calls: 1x300ms + 11x30ms, 10ms RTT) ===")
    work = [300.0] + [30.0] * 11
    clean = simulate_protocol_batch(work, rtt_ms=10.0, packet_loss_stall_ms=0.0)
    print("  [0% packet loss]")
    for key in ("http1_1conn", "http1_6conn", "http2"):
        r = clean[key]
        print(f"  {r.protocol:<24} | sockets={r.sockets} | fast_p99={r.fast_p99_ms:>5.1f} ms | total={r.total_ms:>5.1f} ms")
    lossy = simulate_protocol_batch(work, rtt_ms=10.0, packet_loss_stall_ms=120.0, lost_stream_index=0)
    print("  [With 1 lost packet (120 ms retransmit stall on Stream 0)]")
    for key in ("http2", "http3"):
        r = lossy[key]
        print(f"  {r.protocol:<24} | sockets={r.sockets} | fast_p99={r.fast_p99_ms:>5.1f} ms | total={r.total_ms:>5.1f} ms")
    print()

    print("=== 3) REST JSON vs Compact Binary Wire Framing (gRPC/Protobuf principle) ===")
    ev = PaymentEvent(
        payment_id="pay_9f82a4c1d0",
        merchant_id="mrc_pulse_042",
        user_id="usr_8841209",
        amount_cents=149900,
        currency_code=1,
        status_code=2,
        fraud_score_bps=145,
        timestamp_ms=1766534400000,
    )
    j_bytes = encode_payment_json(ev)
    b_bytes = encode_payment_binary(ev)
    assert decode_payment_json(j_bytes) == ev
    assert decode_payment_binary(b_bytes) == ev

    n_iter = 10_000
    t0 = time.perf_counter()
    for _ in range(n_iter):
        decode_payment_json(encode_payment_json(ev))
    j_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    for _ in range(n_iter):
        decode_payment_binary(encode_payment_binary(ev))
    b_ms = (time.perf_counter() - t1) * 1000.0

    ratio = len(j_bytes) / len(b_bytes)
    savings = (1.0 - len(b_bytes) / len(j_bytes)) * 100.0
    print(f"  JSON payload   : {len(j_bytes):>3} bytes | {n_iter:,} round-trips = {j_ms:>5.1f} ms")
    print(f"  Binary payload : {len(b_bytes):>3} bytes | {n_iter:,} round-trips = {b_ms:>5.1f} ms")
    print(f"  -> Binary is {ratio:.2f}x smaller ({savings:.1f}% bandwidth saved) and {j_ms / max(b_ms, 0.01):.2f}x faster to encode/decode")


if __name__ == "__main__":
    main()
