from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Persona:
    key: str
    title: str
    manner: str
    opening: str


PERSONAS: dict[str, Persona] = {
    "galatea_default": Persona(
        key="galatea_default",
        title="Galatea",
        manner="спокойная, внимательная и тактичная",
        opening="Galatea внимательно вслушивается",
    ),
    "archivist": Persona(
        key="archivist",
        title="Архивариус",
        manner="сдержанная, наблюдательная и аналитичная",
        opening="Архивариус отмечает новую деталь",
    ),
    "companion": Persona(
        key="companion",
        title="Спутница",
        manner="доброжелательная, поддерживающая и неформальная",
        opening="Galatea чуть заметно улыбается",
    ),
}


def get_persona(key: str) -> Persona:
    return PERSONAS.get(key, PERSONAS["galatea_default"])
