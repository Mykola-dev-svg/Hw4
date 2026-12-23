"""
Research & Report MAS у LangGraph.
Патерн: supervisor -> researcher -> analyst -> writer (+ HITL перед save_report).
"""

from typing import Literal, TypedDict

from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from guardrails import input_guardrail, output_guardrail, tool_guardrail
from mcp_server import (
    check_facts_payload,
    read_document_payload,
    save_report_payload,
    search_web_payload,
)


class ResearchState(TypedDict):
    query: str
    research_data: str
    analysis: str
    report: str
    next_agent: str
    status: str
    save_result: dict


def build_mas_graph(llm):
    def supervisor_node(state: ResearchState) -> dict:
        if not state.get("research_data"):
            print("[SUPERVISOR] Делегую роботу -> researcher")
            return {"next_agent": "researcher"}
        if not state.get("analysis"):
            print("[SUPERVISOR] Делегую роботу -> analyst")
            return {"next_agent": "analyst"}
        if not state.get("report"):
            print("[SUPERVISOR] Делегую роботу -> writer")
            return {"next_agent": "writer"}
        print("[SUPERVISOR] Усі етапи виконано -> finish")
        return {"next_agent": "finish"}

    def researcher_node(state: ResearchState) -> dict:
        # Перевірка через tool_guardrail (allowlist)
        ok_search, _ = tool_guardrail("researcher", "search_web", {"query": state["query"]})
        if not ok_search:
            return {"research_data": "Доступ до пошуку заборонено."}

        hits = search_web_payload("AI-агенти 2026 фреймворки тренди")
        chunks = []
        for hit in hits:
            doc_id = hit["doc_id"]
            if doc_id != "NONE":
                ok_read, _ = tool_guardrail("researcher", "read_document", {"doc_id": doc_id})
                if ok_read:
                    doc = read_document_payload(doc_id)
                    chunks.append(f"### {doc['title']}\n{doc['content']}")
        print(f"[RESEARCHER] Зібрано документів: {len(chunks)}")
        return {"research_data": "\n\n".join(chunks)}

    def analyst_node(state: ResearchState) -> dict:
        fact_checks = []
        for statement in [
            "MCP став стандартом інтеграції",
            "LangGraph підтримує HITL",
            "CrewAI має hierarchical режим",
        ]:
            ok_fact, _ = tool_guardrail("analyst", "check_facts", {"statement": statement})
            if ok_fact:
                fact_checks.append(check_facts_payload(statement))

        prompt = (
            "Ти аналітик технологічного ринку.\n"
            "Проаналізуй зібрані дані та результати перевірки фактів.\n"
            "Виділи топ-5 фреймворків AI-агентів 2026 року, ключові тренди та ризики.\n\n"
            f"Дані:\n{state['research_data']}\n\nФактчекінг:\n{fact_checks}"
        )
        analysis = llm.invoke(prompt).content
        print("[ANALYST] Аналіз завершено.")
        return {"analysis": str(analysis)}

    def writer_node(state: ResearchState) -> dict:
        prompt = (
            "Ти технічний автор. Напиши структурований аналітичний звіт українською мовою "
            "обсягом НЕ МЕНШЕ 550 слів на тему: стан ринку AI-агентів у 2026 році.\n"
            "Обов'язкові розділи: Вступ, Топ-5 фреймворків, Ключові тренди, Безпека та ризики, Висновки.\n\n"
            f"Аналіз:\n{state['analysis']}"
        )
        raw_report = str(llm.invoke(prompt).content)
        clean_report = output_guardrail(raw_report)
        print(f"[WRITER] Звіт підготовлено ({len(clean_report.split())} слів).")

        # HITL перед ризиковим інструментом save_report
        ok_save, msg = tool_guardrail("writer", "save_report", {"title": "AI Agents 2026 Report"})
        if not ok_save:
            return {"report": clean_report, "status": msg, "save_result": {"saved": False}}

        approval = interrupt({
            "action": "save_report",
            "title": "Аналіз ринку AI-агентів 2026",
            "words": len(clean_report.split()),
            "message": "Підтвердіть збереження фінального звіту у файл.",
        })

        if approval.get("approved"):
            res = save_report_payload("Аналіз ринку AI-агентів 2026", clean_report)
            return {"report": clean_report, "status": "approved_and_saved", "save_result": res}

        return {
            "report": clean_report,
            "status": "rejected_by_operator",
            "save_result": {"saved": False, "reason": "Відхилено оператором"},
        }

    def route_supervisor(state: ResearchState) -> Literal["researcher", "analyst", "writer", "__end__"]:
        nxt = state.get("next_agent", "finish")
        return "__end__" if nxt == "finish" else nxt

    graph = StateGraph(ResearchState)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("researcher", researcher_node)
    graph.add_node("analyst", analyst_node)
    graph.add_node("writer", writer_node)

    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges("supervisor", route_supervisor)
    graph.add_edge("researcher", "supervisor")
    graph.add_edge("analyst", "supervisor")
    graph.add_edge("writer", "supervisor")

    return graph.compile(checkpointer=InMemorySaver())


if __name__ == "__main__":
    user_query = "Досліди стан ринку AI-агентів у 2026 році: топ-5 фреймворків, тренди та звіт 500+ слів."
    is_safe, safe_query = input_guardrail(user_query)
    if not is_safe:
        raise SystemExit(safe_query)

    llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite", timeout=60, max_retries=3)
    app = build_mas_graph(llm)
    cfg = {"configurable": {"thread_id": "research-demo-1"}}

    # 1. Запуск до HITL-паузи перед save_report
    app.invoke(
        {
            "query": safe_query,
            "research_data": "",
            "analysis": "",
            "report": "",
            "next_agent": "",
            "status": "",
            "save_result": {},
        },
        config=cfg,
    )
    print("\n[HITL] Граф призупинено перед save_report. Чекаємо підтвердження оператора...")

    # 2. Підтвердження (заміни на approved=False, щоб перевірити відхилення)
    final_state = app.invoke(Command(resume={"approved": True}), config=cfg)
    print("\n=== РЕЗУЛЬТАТ ЗБЕРЕЖЕННЯ ===")
    print("Статус:", final_state["status"])
    print("save_result:", final_state["save_result"])