"""Help desk backend."""
from dataclasses import dataclass, field


@dataclass
class HelpDesk:
    escalated: list[str] = field(default_factory=list)

    def escalate(self, ticket_id: str) -> None:
        """Page the on-call engineer about a ticket."""
        self.escalated.append(ticket_id)
