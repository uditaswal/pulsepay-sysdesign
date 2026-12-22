"""Episode 1: Stateless API servers, round-robin load balancer, health checks, and N+1 capacity."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PaymentServer:
    """One PulsePay API server with a bounded concurrent capacity and optional local state."""

    name: str
    max_rps: int = 50
    healthy: bool = True
    local_sessions: dict[str, str] = field(default_factory=dict)
    handled: int = 0
    rejected: int = 0

    def handle(self, req_id: str, session_id: str, shared_store: dict[str, str] | None = None) -> tuple[bool, str]:
        if not self.healthy:
            self.rejected += 1
            return False, "503_unhealthy"
        if self.handled >= self.max_rps:
            self.rejected += 1
            return False, "429_overloaded"
        store = shared_store if shared_store is not None else self.local_sessions
        if session_id not in store:
            self.rejected += 1
            return False, "401_session_missing"
        self.handled += 1
        return True, f"200_ok:{self.name}:{req_id}"


class LoadBalancer:
    """Health-checked round-robin L7 load balancer."""

    def __init__(self, servers: list[PaymentServer], shared_sessions: dict[str, str] | None = None) -> None:
        self.servers = servers
        self.shared_sessions = shared_sessions
        self._cursor = 0

    def _next_healthy(self) -> PaymentServer | None:
        n = len(self.servers)
        for _ in range(n):
            srv = self.servers[self._cursor % n]
            self._cursor += 1
            if srv.healthy:
                return srv
        return None

    def dispatch(self, req_id: str, session_id: str) -> tuple[bool, str]:
        srv = self._next_healthy()
        if srv is None:
            return False, "503_no_healthy_backends"
        return srv.handle(req_id, session_id, shared_store=self.shared_sessions)


def servers_needed(peak_rps: int, rps_per_server: int = 50, spare: int = 1) -> int:
    """N+1 horizontal capacity formula: ceil(peak_rps / rps_per_server) + spare."""
    if peak_rps <= 0 or rps_per_server <= 0:
        raise ValueError("peak_rps and rps_per_server must be positive")
    base = (peak_rps + rps_per_server - 1) // rps_per_server
    return base + max(0, spare)
