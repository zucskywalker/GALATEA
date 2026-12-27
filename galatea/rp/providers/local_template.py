from __future__ import annotations

from galatea.rp.personas import get_persona
from galatea.rp.scenarios import get_scenario


class LocalTemplateProvider:
    """Deterministic local provider used until a language-model provider is configured.

    This is deliberately not presented as an AI model: it combines a small set of
    authored RP templates with the participant's prompt.
    """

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
        profile = get_persona(persona)
        scene = get_scenario(scenario)
        excerpt = " ".join(prompt.strip().split())[:360]
        if len(prompt.strip()) > 360:
            excerpt += "…"
        safe_name = " ".join((user_name or "участник").split())[:80]

        if mode == "narrator":
            return (
                f"*{profile.opening}.*\n"
                f"Реплика {safe_name}: «{excerpt}»\n\n"
                f"{scene.narrator_prompt}"
            )
        if mode == "observer":
            return (
                f"*{profile.title} фиксирует ход сцены.*\n"
                f"Ключевая реплика {safe_name}: «{excerpt}»\n\n"
                f"{scene.observer_prompt}"
            )

        return (
            f"*{profile.opening}.*\n"
            f"«{excerpt}»\n\n"
            f"{scene.character_prompt}"
        )
