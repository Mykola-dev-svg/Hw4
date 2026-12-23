"""
Інтеграція локального FastMCP-сервера (mcp_server.py) у LangChain/LangGraph
через langchain-mcp-adapters (MultiServerMCPClient).
"""

import asyncio
import sys

from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.client import MultiServerMCPClient


async def main() -> None:
    # Підключаємо mcp_server.py як окремий stdio-процес
    client = MultiServerMCPClient(
        {
            "research_server": {
                "transport": "stdio",
                "command": sys.executable,
                "args": ["mcp_server.py"],
            }
        }
    )

    # Динамічно завантажуємо tools із MCP-сервера
    tools = await client.get_tools()
    print(f"Завантажено MCP tools ({len(tools)}): {[t.name for t in tools]}")

    llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")

    agent = create_agent(
        model=llm,
        tools=tools,
        system_prompt=(
            "Ти дослідницький асистент. Використовуй MCP-інструменти "
            "(search_web, read_document, check_facts) для пошуку й перевірки даних. "
            "Не викликай save_report без явного запиту користувача."
        ),
    )

    result = await agent.ainvoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": "Знайди інформацію про топ-5 фреймворків AI-агентів 2026, прочитай DOC-001 і перевір факт про MCP.",
                }
            ]
        }
    )

    print("\n=== ВІДПОВІДЬ АГЕНТА (через MCP) ===")
    print(result["messages"][-1].text)


if __name__ == "__main__":
    asyncio.run(main())