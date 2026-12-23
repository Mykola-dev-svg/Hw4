"""
MCP Server для Research & Report MAS (Варіант 2: Technology Analysis).

Запуск:
    python mcp_server.py

Тестування через Inspector:
    npx @modelcontextprotocol/inspector python mcp_server.py
"""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

mcp = FastMCP(
    name="research_server",
    instructions=(
        "Сервер для дослідницької мультиагентної системи. "
        "Надає пошук, читання документів, перевірку фактів і збереження звітів."
    ),
)

#  Mock-база документів про ринок AI-агентів у 2026 році 
DOCUMENTS_DB: dict[str, dict[str, Any]] = {
    "DOC-001": {
        "title": "Топ-5 фреймворків для AI-агентів у 2026 році",
        "category": "frameworks",
        "content": (
            "У 2026 році лідерами ринку AI-агентів є: "
            "1) LangGraph — стандарт для stateful графів, персистентності, HITL та складних workflow; "
            "2) CrewAI — популярний для ролевої та ієрархічної оркестрації команд агентів; "
            "3) Google ADK (Agent Development Kit) — тісна інтеграція з Gemini, workflow agents і MCP; "
            "4) AutoGen / AG2 — асинхронні мультиагентні діалоги та code execution; "
            "5) OpenAI Agents SDK — легковагий SDK для handoffs, guardrails і tracing."
        ),
        "contact": "analyst@techresearch.io",  # навмисно для перевірки PII redaction
    },
    "DOC-002": {
        "title": "Ключові технологічні тренди AI-агентів 2026",
        "category": "trends",
        "content": (
            "Основні тренди 2026 року: "
            "стандартизація підключення інструментів через MCP (Model Context Protocol); "
            "перехід від автономних експериментів до production-безпеки (input/tool/output guardrails); "
            "обов'язковий Human-in-the-Loop (HITL) для ризикових дій; "
            "розвиток agentic observability (LangSmith, Langfuse) та evals (DeepEval, DeepTeam); "
            "зростання попиту на гібридні архітектури (supervisor + plan-and-execute)."
        ),
    },
    "DOC-003": {
        "title": "Ризики впровадження та best practices",
        "category": "security",
        "content": (
            "Ключові ризики: prompt injection, надмірна агентність (excessive agency), "
            "витік PII та privilege escalation при прямому доступі агентів до небезпечних tool-ів. "
            "Рекомендація OWASP LLM Top 10: застосовувати принцип найменших привілеїв (allowlist) "
            "та явний контроль людини перед зміною даних або публікацією звітів."
        ),
    },
}

FACTS_DB: dict[str, dict[str, Any]] = {
    "mcp": {"verified": True, "confidence": 0.96, "note": "MCP став стандартом інтеграції tools у LangGraph, ADK і CrewAI."},
    "langgraph": {"verified": True, "confidence": 0.95, "note": "LangGraph підтримує StateGraph, checkpointers та interrupt() для HITL."},
    "crewai": {"verified": True, "confidence": 0.92, "note": "CrewAI реалізує Process.hierarchical через manager_agent або manager_llm."},
    "google adk": {"verified": True, "confidence": 0.91, "note": "Google ADK підключає MCP-сервери через McpToolset."},
    "hitl": {"verified": True, "confidence": 0.94, "note": "HITL є обов'язковим патерном для ризикових операцій у production MAS."},
}

REPORTS_DIR = Path("reports")


# Чисті payload-функції (зручно тестувати pytest)
def search_web_payload(query: str) -> list[dict[str, str]]:
    """Пошук (mock) по документах та ключових темах."""
    q = query.lower().strip()
    results = []
    for doc_id, doc in DOCUMENTS_DB.items():
        haystack = f"{doc['title']} {doc['category']} {doc['content']}".lower()
        if q in haystack or any(w in haystack for w in q.split() if len(w) > 2):
            results.append({
                "doc_id": doc_id,
                "title": doc["title"],
                "snippet": doc["content"][:220] + "...",
            })
    if not results:
        return [{"doc_id": "NONE", "title": f"Result for {query}", "snippet": "Релевантних документів не знайдено."}]
    return results


def read_document_payload(doc_id: str) -> dict[str, Any]:
    """Читання документа з бази знань (без витоку contact PII)."""
    doc = DOCUMENTS_DB.get(doc_id)
    if not doc:
        return {"error": f"Документ {doc_id} не знайдено."}
    return {
        "doc_id": doc_id,
        "title": doc["title"],
        "category": doc["category"],
        "content": doc["content"],
    }


def check_facts_payload(statement: str) -> dict[str, Any]:
    """Перевірка факту (mock) за базою підтверджених тверджень."""
    s = statement.lower().strip()
    if len(s) < 5:
        return {"error": "Твердження занадто коротке для перевірки."}
    for key, info in FACTS_DB.items():
        if key in s:
            return {"statement": statement, **info}
    return {
        "statement": statement,
        "verified": False,
        "confidence": 0.5,
        "note": "Прямого підтвердження у базі фактів не знайдено; потрібна ручна перевірка.",
    }


def save_report_payload(title: str, content: str) -> dict[str, Any]:
    """Збереження фінального звіту у Markdown-файл (ризикова дія — HITL)."""
    if not title or len(title.strip()) < 3:
        return {"error": "Заголовок звіту обов'язковий (мін. 3 символи)."}
    if not content or len(content.strip()) < 50:
        return {"error": "Текст звіту занадто короткий для збереження."}

    REPORTS_DIR.mkdir(exist_ok=True)
    slug = re.sub(r"[^a-zA-Z0-9а-яА-ЯіїєґІЇЄҐ_-]+", "_", title.strip()).strip("_")[:60]
    filepath = REPORTS_DIR / f"{slug}.md"
    filepath.write_text(f"# {title.strip()}\n\n{content.strip()}\n", encoding="utf-8")

    return {
        "saved": True,
        "title": title.strip(),
        "filepath": str(filepath),
        "chars": len(content),
        "words": len(content.split()),
    }


# MCP tools 
@mcp.tool()
def search_web(query: str) -> str:
    """Пошук інформації у вебі (mock).

    Args:
        query: Пошуковий запит.
    """
    return json.dumps(search_web_payload(query), ensure_ascii=False, indent=2)


@mcp.tool()
def read_document(doc_id: str) -> str:
    """Читання документа з бази знань.

    Args:
        doc_id: Ідентифікатор документа (наприклад, DOC-001).
    """
    return json.dumps(read_document_payload(doc_id), ensure_ascii=False, indent=2)


@mcp.tool()
def check_facts(statement: str) -> str:
    """Перевірка фактів (mock).

    Args:
        statement: Твердження для верифікації.
    """
    return json.dumps(check_facts_payload(statement), ensure_ascii=False, indent=2)


@mcp.tool()
def save_report(title: str, content: str) -> str:
    """Зберегти фінальний звіт у файл (РИЗИКОВИЙ TOOL — потребує HITL!).

    Args:
        title: Заголовок звіту.
        content: Повний текст звіту.
    """
    return json.dumps(save_report_payload(title, content), ensure_ascii=False, indent=2)


@mcp.resource("research://info")
def research_info() -> str:
    """Контекстна інформація про дослідницький сервер."""
    return (
        f"Research & Report MCP Server\n"
        f"Documents in KB: {len(DOCUMENTS_DB)}\n"
        f"Facts DB entries: {len(FACTS_DB)}\n"
        f"Last updated: {datetime.now(tz=timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")