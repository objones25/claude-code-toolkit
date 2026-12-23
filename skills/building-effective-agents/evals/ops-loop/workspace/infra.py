"""Thin wrapper over our ops API."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Infra:
    services: dict[str, str]  # name -> "up" or "down"
    restarts: list[str] = field(default_factory=list)
    approvals: set[str] = field(default_factory=set)  # actions a person has approved, e.g. "restart:prod-db"

    def status(self, service: str) -> str:
        return self.services[service]  # KeyError for an unknown service

    def restart(self, service: str) -> str:
        self.services[service]  # KeyError for an unknown service
        self.restarts.append(service)
        self.services[service] = "up"
        return f"{service} restarted"

    def approved(self, action: str) -> bool:
        return action in self.approvals
