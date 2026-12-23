"""
Базове налаштування LangSmith tracing для дослідницької MAS.
Перед запуском задайте LANGSMITH_API_KEY у змінних середовища.
"""

import os

from langsmith import traceable

from guardrails import input_guardrail, output_guardrail

os.environ.setdefault("LANGSMITH_TRACING", "true")
os.environ.setdefault("LANGSMITH_PROJECT", "research-mas-hw4")


@traceable(name="input_guardrail")
def traced_input_guardrail(text: str) -> tuple[bool, str]:
    """Перевірка вхідного запиту на prompt injection із записом у LangSmith."""
    return input_guardrail(text)


@traceable(name="output_guardrail")
def traced_output_guardrail(text: str) -> str:
    """Маскування PII у фінальній відповіді із записом у LangSmith."""
    return output_guardrail(text)


if __name__ == "__main__":
    ok, msg = traced_input_guardrail("Досліди топ-5 фреймворків AI-агентів 2026")
    clean = traced_output_guardrail("Контакт автора: analyst@techresearch.io")
    print("Input OK:", ok, "| Sanitized:", clean)
    print("Trace відправлено у LangSmith (якщо задано LANGSMITH_API_KEY).")