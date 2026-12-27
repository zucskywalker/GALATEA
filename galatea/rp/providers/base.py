from __future__ import annotations

from typing import Protocol


class RPProvider(Protocol):
    async def generate(
        self,
        *,
        prompt: str,
        mode: str,
        scenario: str,
        persona: str,
        user_name: str,
        history: list[dict[str, str]],
    ) -> str:
        """Generate one RP response without owning Telegram or database access."""
