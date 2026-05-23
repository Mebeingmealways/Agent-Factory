from collections import defaultdict
from typing import Callable
from .schemas import Message, AgentRole


class MessageBus:
    """Simple synchronous pub/sub message bus for agent communication."""

    def __init__(self):
        self._subscribers: dict[str, list[Callable]] = defaultdict(list)
        self._history: list[Message] = []

    def subscribe(self, agent_role: AgentRole, handler: Callable[[Message], None]) -> None:
        self._subscribers[agent_role].append(handler)

    def publish(self, message: Message) -> None:
        self._history.append(message)
        for handler in self._subscribers.get(message.to_agent, []):
            handler(message)

    @property
    def history(self) -> list[Message]:
        return self._history

    def get_messages_to(self, agent_role: AgentRole) -> list[Message]:
        return [m for m in self._history if m.to_agent == agent_role]

    def get_messages_from(self, agent_role: AgentRole) -> list[Message]:
        return [m for m in self._history if m.from_agent == agent_role]
