from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RPScenario:
    key: str
    title: str
    description: str
    character_prompt: str
    narrator_prompt: str
    observer_prompt: str


SCENARIOS: dict[str, RPScenario] = {
    "general": RPScenario(
        key="general",
        title="Свободная сцена",
        description="Нейтральное взаимодействие без жёсткой жанровой привязки.",
        character_prompt="Я внимательно слушаю. Продолжай — я помогу удержать нить происходящего.",
        narrator_prompt="Разговор становится частью общей сцены, оставляя пространство для следующего действия.",
        observer_prompt="Сцена остаётся открытой: участники могут продолжить её в любом направлении.",
    ),
    "mystery": RPScenario(
        key="mystery",
        title="Тайна и расследование",
        description="Наблюдения, улики, версии и осторожные выводы.",
        character_prompt="Я бы не стала делать поспешных выводов. Возможно, в этой детали скрыта зацепка.",
        narrator_prompt="В тишине словно проявляется ещё одна деталь. Пока это лишь намёк, но он может оказаться важным.",
        observer_prompt="Зафиксирована новая версия. Её ещё предстоит сопоставить с фактами и другими свидетельствами.",
    ),
    "expedition": RPScenario(
        key="expedition",
        title="Экспедиция",
        description="Путешествие, исследование локаций и командные решения.",
        character_prompt="Давай оценим обстановку и выберем следующий шаг. Я помогу следить за деталями маршрута.",
        narrator_prompt="Окружение будто замирает на мгновение, ожидая решения группы. Впереди остаётся неизвестность.",
        observer_prompt="Новый шаг экспедиции отмечен. Команде предстоит решить, как действовать дальше.",
    ),
    "archive": RPScenario(
        key="archive",
        title="Архив",
        description="Документы, записи, свидетельства и исследование истории мира.",
        character_prompt="Я готова сверить эту запись с тем, что уже известно. Не будем терять ни одной детали.",
        narrator_prompt="В архивной тишине шелест страниц звучит особенно отчётливо. Новая запись занимает своё место в истории.",
        observer_prompt="Событие отмечено как отдельная запись. Его значение можно будет определить после сопоставления с другими материалами.",
    ),
}


def get_scenario(key: str) -> RPScenario:
    return SCENARIOS.get(key, SCENARIOS["general"])
