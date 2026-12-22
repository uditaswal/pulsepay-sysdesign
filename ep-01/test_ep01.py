import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pulsepay.gateway import LoadBalancer, PaymentServer, servers_needed


class TestEp01Scaling(unittest.TestCase):
    def test_n_plus_1_formula(self):
        self.assertEqual(servers_needed(170, 50, spare=1), 5)
        self.assertEqual(servers_needed(200, 50, spare=1), 5)

    def test_stateless_n_plus_1_survives_node_crash(self):
        shared = {"sess-1": "u1"}
        servers = [PaymentServer(f"api-{i}", max_rps=50) for i in range(5)]
        lb = LoadBalancer(servers, shared_sessions=shared)
        ok = 0
        for i in range(170):
            if i == 40:
                servers[0].healthy = False
            success, _ = lb.dispatch(f"r-{i}", "sess-1")
            if success:
                ok += 1
        self.assertEqual(ok, 170)


if __name__ == "__main__":
    unittest.main()
