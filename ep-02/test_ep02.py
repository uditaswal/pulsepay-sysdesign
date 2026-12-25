import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pulsepay.network import (
    DnsCache,
    PaymentEvent,
    decode_payment_binary,
    decode_payment_json,
    encode_payment_binary,
    encode_payment_json,
    measure_real_loopback_tcp,
    simulate_connection_batch,
    simulate_protocol_batch,
)


class TestEp02Networking(unittest.TestCase):
    def test_dns_cache_respects_ttl_and_refreshes_after_expiry(self):
        dns = DnsCache({"api.pulsepay.internal": ("10.0.1.10", 60.0)})
        self.assertEqual(dns.resolve("api.pulsepay.internal", now=0.0), "10.0.1.10")
        self.assertEqual(dns.resolve("api.pulsepay.internal", now=30.0), "10.0.1.10")
        self.assertEqual(dns.upstream_lookups, 1)
        self.assertEqual(dns.cache_hits, 1)

        # Failover happens at t=40s, but clients with TTL=60s still see stale IP until t=60s
        dns.update_upstream("api.pulsepay.internal", "10.0.2.20", 60.0)
        self.assertEqual(dns.resolve("api.pulsepay.internal", now=50.0), "10.0.1.10")
        self.assertEqual(dns.resolve("api.pulsepay.internal", now=61.0), "10.0.2.20")
        self.assertEqual(dns.upstream_lookups, 2)

    def test_keep_alive_eliminates_handshake_tax(self):
        fresh = simulate_connection_batch(20, rtt_ms=40.0, server_work_ms=10.0, keep_alive=False, tls_version="1.3")
        cold_ka = simulate_connection_batch(20, rtt_ms=40.0, server_work_ms=10.0, keep_alive=True, warm_pool=False, tls_version="1.3")
        warm_ka = simulate_connection_batch(20, rtt_ms=40.0, server_work_ms=10.0, keep_alive=True, warm_pool=True, tls_version="1.3")
        self.assertEqual(fresh.total_ms, 2600.0)
        self.assertEqual(cold_ka.total_ms, 1080.0)
        self.assertEqual(warm_ka.total_ms, 1000.0)
        self.assertEqual(fresh.handshakes, 20)
        self.assertEqual(cold_ka.handshakes, 1)

    def test_http2_eliminates_app_hol_and_http3_eliminates_tcp_hol(self):
        work = [300.0] + [30.0] * 11
        clean = simulate_protocol_batch(work, rtt_ms=10.0, packet_loss_stall_ms=0.0)
        self.assertEqual(clean["http1_1conn"].total_ms, 750.0)
        self.assertEqual(clean["http2"].total_ms, 310.0)
        self.assertEqual(clean["http2"].sockets, 1)

        lossy = simulate_protocol_batch(work, rtt_ms=10.0, packet_loss_stall_ms=120.0, lost_stream_index=0)
        # TCP packet loss stalls all fast streams on HTTP/2 (40 -> 160 ms), but not on HTTP/3 QUIC (stays 40 ms)
        self.assertEqual(lossy["http2"].fast_p99_ms, 160.0)
        self.assertEqual(lossy["http3"].fast_p99_ms, 40.0)

    def test_binary_framing_roundtrip_and_size_savings(self):
        ev = PaymentEvent("pay_9f82a4c1d0", "mrc_pulse_042", "usr_8841209", 149900, 1, 2, 145, 1766534400000)
        j = encode_payment_json(ev)
        b = encode_payment_binary(ev)
        self.assertEqual(decode_payment_json(j), ev)
        self.assertEqual(decode_payment_binary(b), ev)
        self.assertLess(len(b) * 2.5, len(j))

    def test_real_loopback_keep_alive_beats_fresh_sockets(self):
        fresh_ms, ka_ms = measure_real_loopback_tcp(100)
        self.assertGreater(fresh_ms, ka_ms)


if __name__ == "__main__":
    unittest.main()
