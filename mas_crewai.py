"""
Реалізація Research & Report MAS у CrewAI.
Патерн: hierarchical crew з manager_agent .
"""

from crewai import Agent, Crew, Process, Task

# Supervisor (менеджер)
supervisor_manager = Agent(
    role="Research Pipeline Supervisor",
    goal="Координувати дослідження ринку AI-агентів 2026 та делегувати етапи спеціалістам",
    backstory=(
        "Ти координатор дослідницької команди. "
        "Розподіляєш роботу між researcher, analyst і writer та перевіряєш повноту звіту."
    ),
    llm="gemini/gemini-3.5-flash-lite",
    allow_delegation=True,
    verbose=True,
)

# Researcher 
researcher_agent = Agent(
    role="Technology Researcher",
    goal="Зібрати ключові факти про топ-5 фреймворків AI-агентів у 2026 році та основні тренди",
    backstory=(
        "Ти досвідчений дослідник технологій. "
        "Виділяєш лише конкретні фреймворки, тренди та ризики."
    ),
    llm="gemini/gemini-3.5-flash-lite",
    allow_delegation=False,
    verbose=True,
)

#  Analyst 
analyst_agent = Agent(
    role="Technology Analyst",
    goal="Проаналізувати зібрані дані, перевірити логіку та сформулювати ключові висновки",
    backstory=(
        "Ти системний аналітик технологічного ринку. "
        "Структуруєш тренди, сильні/слабкі сторони фреймворків і безпекові ризики."
    ),
    llm="gemini/gemini-3.5-flash-lite",
    allow_delegation=False,
    verbose=True,
)

# Writer 
writer_agent = Agent(
    role="Technical Report Writer",
    goal="Написати структурований аналітичний звіт українською мовою обсягом 500+ слів",
    backstory=(
        "Ти технічний автор. Перетворюєш аналітичні висновки на чіткий звіт "
        "із розділами: Вступ, Топ-5 фреймворків, Тренди, Безпека та ризики, Висновки."
    ),
    llm="gemini/gemini-3.5-flash-lite",
    allow_delegation=False,
    verbose=True,
)

# Загальна задача для команди
research_task = Task(
    description=(
        "Досліди тему: {query}\n"
        "1. Делегуй збір даних researcher.\n"
        "2. Делегуй аналіз і перевірку трендів analyst.\n"
        "3. Делегуй написання фінального звіту (500+ слів) українською мовою writer.\n"
        "4. Поверни структурований підсумковий звіт."
    ),
    expected_output=(
        "Структурований аналітичний звіт українською мовою (500+ слів) "
        "про топ-5 фреймворків AI-агентів у 2026 році, тренди та ризики."
    ),
    agent=supervisor_manager,
)

crew = Crew(
    agents=[researcher_agent, analyst_agent, writer_agent],
    tasks=[research_task],
    process=Process.hierarchical,
    manager_agent=supervisor_manager,
    verbose=True,
)

if __name__ == "__main__":
    result = crew.kickoff(
        inputs={
            "query": "Стан ринку AI-агентів у 2026 році: топ-5 фреймворків, ключові тренди, ризики."
        }
    )
    print(result)