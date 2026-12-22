#!/usr/bin/env python3
"""Episode 1 runnable $0 local benchmark: 1 server vs stateful cluster vs N+1 stateless cluster."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pulsepay.gateway import LoadBalancer, PaymentServer, servers_needed


def simulate(label: str, servers: list[PaymentServer], shared: dict[str, str] | None,
             burst_rps: int, kill_first_after: int | None = None) -> tuple[int, int, dict[str, int]]:
    lb = LoadBalancer(servers, shared_sessions=shared)
    ok = 0
    failed = 0
    reasons: dict[str, int] = {}
    for i in range(burst_rps):
        if kill_first_after is not None and i == kill_first_after:
            servers[0].healthy = False
        success, code = lb.dispatch(f"req-{i}", "sess-user-42")
        if success:
            ok += 1
        else:
            failed += 1
            reasons[code] = reasons.get(code, 0) + 1
    pct = (ok / burst_rps) * 100.0
    print(f"{label:<42} | {ok:>3}/{burst_rps:<3} ok ({pct:5.1f}%) | err={reasons or 'none'}")
    return ok, failed, reasons


def main() -> None:
    burst = 170
    n_plus_1 = servers_needed(peak_rps=burst, rps_per_server=50, spare=1)
    print(f"PulsePay Ep 01 Scaling Benchmark (peak burst = {burst} RPS, per-server cap = 50 RPS, N+1 = {n_plus_1} servers)")
    print("-" * 102)

    # 1. Single server (max 50 RPS)
    s1 = [PaymentServer("api-1", max_rps=50, local_sessions={"sess-user-42": "u42"})]
    simulate("1) Single server (1x50 RPS)", s1, None, burst)

    # 2. 4 stateful servers (session only exists on api-1 -> 75% 401 failures!)
    s_stateful = [PaymentServer(f"api-{k}", max_rps=50) for k in range(1, 5)]
    s_stateful[0].local_sessions["sess-user-42"] = "u42"
    simulate("2) 4 stateful servers (local dict bug)", s_stateful, None, burst)

    # 3. 4 stateless servers, 1 node crashes mid-burst (only 150 RPS capacity left -> drops 20!)
    s4 = [PaymentServer(f"api-{k}", max_rps=50) for k in range(1, 5)]
    simulate("3) 4 stateless servers + 1 node crash", s4, {"sess-user-42": "u42"}, burst, kill_first_after=40)

    # 4. 5 stateless servers (N+1) + 1 node crashes mid-burst -> 100% success!
    s5 = [PaymentServer(f"api-{k}", max_rps=50) for k in range(1, n_plus_1 + 1)]
    simulate("4) 5 stateless servers (N+1) + 1 crash", s5, {"sess-user-42": "u42"}, burst, kill_first_after=40)
    print("-" * 102)


if __name__ == "__main__":
    main()
