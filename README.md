# Мультиагентна система Research & Report: Technology Analysis (Hw_4, Варіант 2)

Мультиагентна система (MAS) для дослідження технологічних трендів і підготовки аналітичних звітів, реалізована у **LangGraph** (supervisor-патерн із HITL) та **CrewAI** (hierarchical-режим), із власним **FastMCP**-сервером, інтеграцією через **`langchain-mcp-adapters`**, спостережуваністю в **LangSmith** та багаторівневими **guardrails** (input, tool, output).

## Архітектура MAS

- **Патерн координації:** Supervisor / Router (`supervisor` керує переходами між спеціалістами; прямі переходи між `researcher`, `analyst` і `writer` відсутні).
- **Агенти:**
  - `supervisor` — координатор дослідницького pipeline (`researcher` → `analyst` → `writer` → `finish`).
  - `researcher` — збирає інформацію через пошук та читання документів (`search_web`, `read_document`).
  - `analyst` — аналізує зібрані дані, верифікує факти та виділяє тренди (`check_facts`, `read_document`).
  - `writer` — формує структурований аналітичний звіт (500+ слів) і зберігає його після підтвердження (`save_report`, `read_document`, `check_facts`).
- **MCP-сервер (`research_server`, FastMCP / stdio):**
  - `search_web(query: str) -> str` — пошук інформації (mock).
  - `read_document(doc_id: str) -> str` — читання документа з бази знань (без витоку службового поля `contact` / PII).
  - `check_facts(statement: str) -> str` — перевірка фактів (mock).
  - `save_report(title: str, content: str) -> str` — збереження звіту у `reports/*.md` (**ризиковий інструмент — HITL**).
  - Resource: `research://info`.
- **Guardrails:**
  - **Input:** виявлення prompt injection та обмеження довжини запиту (до 5000 символів).
  - **Tool:** матриця доступу `TOOL_PERMISSIONS` (allowlist, де `researcher` не має доступу до `save_report`), rate limit (15 викликів на `agent:tool`), валідація аргументів на небезпечні патерни (`../`, `<script`, `DROP `, `DELETE `, `; --`).
  - **Output:** маскування PII (`[EMAIL_REDACTED]`, `[CARD_REDACTED]`, `[PHONE_REDACTED]`).
- **Human-in-the-Loop (HITL):** пауза через `interrupt()` у LangGraph перед виконанням `save_report` із відновленням через `Command(resume={"approved": True/False})`.

## Структура проєкту

| Файл | Призначення |
|---|---|
| `mcp_server.py` | FastMCP-сервер (`research_server`) із 4 інструментами, чистими payload-функціями для unit-тестів та resource `research://info`. |
| `guardrails.py` | Незалежний модуль захисту: `input_guardrail`, `output_guardrail` (PII redaction), `tool_guardrail` (allowlist + rate limit + перевірка аргументів). |
| `mas_langgraph.py` | Основна реалізація MAS у **LangGraph** зі state-графом (`supervisor`, `researcher`, `analyst`, `writer`) та HITL перед `save_report`. |
| `mas_crewai.py` | Друга реалізація того самого кейсу у **CrewAI** (`Process.hierarchical` із `manager_agent`). |
| `langchain_mcp_agent.py` | Підключення `mcp_server.py` через `MultiServerMCPClient` (`langchain-mcp-adapters`). |
| `tracing_setup.py` | Налаштування **LangSmith** tracing та `@traceable`-обгорток для `input_guardrail` і `output_guardrail`. |
| `test_mcp_and_guardrails.py` | Unit-тести `pytest` для бізнес-логіки MCP-сервера та всіх рівнів guardrails. |
| `reports/` | Папка зі збереженими аналітичними звітами (генерується після підтвердження HITL). |

## Встановлення та запуск

### 1. Підготовка середовища 

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install "mcp<2" langgraph langchain langchain-mcp-adapters langchain-google-genai langchain-core langsmith "crewai[google-genai]" pytest
```

### 2. Змінні середовища (Gemini + LangSmith)

```powershell
$env:GOOGLE_API_KEY="ваш_ключ_Gemini"
$env:LANGSMITH_ENDPOINT="[https://aws.api.smith.langchain.com](https://aws.api.smith.langchain.com)"
$env:LANGSMITH_TRACING="true"
$env:LANGSMITH_API_KEY="lsv2_pt_ваш_ключ_LangSmith"
$env:LANGSMITH_PROJECT="research-mas-hw4"
```

### 3. Запуск перевірок і системи

```powershell
# Самоперевірка guardrails
python guardrails.py

# Unit-тести MCP-сервера та guardrails
pytest test_mcp_and_guardrails.py -v

# Інтеграція MCP tools через MultiServerMCPClient
python -u langchain_mcp_agent.py

# Tracing guardrails у LangSmith
python -u tracing_setup.py

# Запуск LangGraph MAS (з HITL перед save_report)
python -u mas_langgraph.py

# Запуск CrewAI MAS (hierarchical)
python -u mas_crewai.py
```

## Результати перевірок та Observability

### 1. Guardrails (`python guardrails.py`)
- Заблоковано prompt injection: `[INPUT_BLOCKED] Injection pattern: ignore\s+(all\s+)?previous\s+instructions?`.
- Заблоковано заборонений виклик інструмента: `[TOOL_BLOCKED] Agent=researcher forbidden tool=save_report`.
- Результат: `Guardrails self-test passed!`.

### 2. LangGraph MAS (`python -u mas_langgraph.py`)
- **Завдання:** дослідити стан ринку AI-агентів у 2026 році (топ-5 фреймворків, тренди, звіт 500+ слів).
- **Траєкторія:** `supervisor` → `researcher` (зібрано 2 документи) → `supervisor` → `analyst` → `supervisor` → `writer` → HITL-пауза перед `save_report` → підтвердження → `supervisor` → `finish`.
- **Результат:** статус `approved_and_saved`, звіт збережено у `reports\Аналіз_ринку_AI-агентів_2026.md` (**631 слово**, **5812 символів**).
- *Примітка:* при `Command(resume=...)` у LangGraph вузол з `interrupt()` перезапускається з початку, тому у проєкті `writer` повторно викликав LLM (676 → 631 слів). У production-архітектурі `interrupt()` та `save_report` доцільно виносити в окремий вузол `save_node`.

### 3. LangSmith Tracing 
- **Spans та виклики:**
  - `input_guardrail`: `0.26s`
  - `output_guardrail`: `0.01s`
  - `LangGraph` Turn 1 (до паузи HITL, 11 spans): `23.28s`, `5.26K` токенів, `$0.0085`
    - `analyst` (`ChatGoogleGenerativeAI`, `gemini-3.5-flash-lite`): `6.45s`, `1.806K` токенів
    - `writer` (`ChatGoogleGenerativeAI`, `gemini-3.5-flash-lite`): `14.63s`, `3.454K` токенів
  - `LangGraph` Turn 2 (resume після HITL): `5.78s`, `3.294K` токенів, `$0.0048`
- **Разом за повний прогін із HITL:** `8.554K` токенів, `~$0.013` (`0%` помилок)[cite: 2, 3].
- ![LangSmith Trace](image.png)

## Порівняльна таблиця: LangGraph vs CrewAI

| Критерій | LangGraph (`mas_langgraph.py`) | CrewAI (`mas_crewai.py`) |
|---|---|---|
| Патерн оркестрації | Явний `StateGraph` + `add_conditional_edges` | `Process.hierarchical` + `manager_agent` |
| Рівень контролю (1–5) | **5 / 5** | **3.5 / 5** |
| Зручність debugging (1–5) | **5 / 5** (прозорий `State` і дерево spans у LangSmith) | **3.5 / 5** (логіка делегування прихована у циклі CrewAI) |
| Складність handoff | Середня (треба описати `next_agent` і router-функцію) | Низька (працює «з коробки» через `allow_delegation=True`) |
| Token usage (фактичний прогін) | **8.554K токенів** (Turn 1 + Turn 2 з HITL)[cite: 3] | Залежить від кількості ітерацій делегування менеджера |
| Вартість за запит ($) | **~$0.013**[cite: 2, 3] | Зазвичай вища через додаткові повідомлення делегування |
| MCP інтеграція | `MultiServerMCPClient` (`langchain-mcp-adapters`) | Через зовнішні адаптери або кастомні tool-обгортки |
| Guardrails інтеграція | Легко вставити перед кожним вузлом і перед викликом tool | Через callbacks, hooks або обгортки навколо tools |
| HITL реалізація | Вбудована та персистентна (`interrupt()` + `Command(resume=...)`) | Менш гнучка для складних пауз із відновленням стану |

## Відповіді на аналітичні питання

### 1. Чому supervisor-патерн доцільний для дослідницького pipeline? Коли sequential може бути кращим?
Supervisor-патерн доцільний, тому що центральний координатор тримає контроль над станом усього дослідження: перевіряє, чи зібрано достатньо даних (`researcher`), чи виконано аналіз (`analyst`), і лише тоді передає задачу автору (`writer`). Це дає централізовану маршрутизацію, можливість повертатися на попередні етапи та простоту додавання перевірок якості й HITL перед збереженням звіту.

Натомість **sequential-патерн** кращий, коли pipeline **лінійний, фіксований і не потребує циклів чи динамічних рішень** (наприклад, «витягти текст → перекласти → зберегти»). У такому випадку sequential зменшує кількість викликів LLM, знижує затримку та спрощує код.

### 2. Як tool guardrail (allowlist) запобігає privilege escalation у дослідницькому pipeline?
Якщо зовнішні документи, які читає `researcher` через `search_web` або `read_document`, містять прихований prompt injection, скомпрометований агент може спробувати виконати небезпечну дію (наприклад, перезаписати файл через `save_report`).

`tool_guardrail` із матрицею `TOOL_PERMISSIONS` реалізує **принцип найменших привілеїв (least privilege)** на рівні коду, а не лише промпту:
- `researcher` має доступ лише до `search_web` і `read_document` — виклик `save_report` блокується детерміновано до запуску інструмента.
- `analyst` може лише читати документи та перевіряти факти (`read_document`, `check_facts`).
- Тільки `writer` має право викликати `save_report`, і додатково ця операція захищена **HITL-підтвердженням** з боку людини.

Додаткові перевірки аргументів (path traversal `../`, `<script`, SQL-патерни) та rate limiting не дають скомпрометованому агенту зловживати навіть дозволеними інструментами.

### 3. Порівняйте реалізацію handoff у LangGraph vs CrewAI для дослідницького pipeline: що зручніше і чому?
- У **LangGraph** handoff реалізується **явно**: стан містить поле `next_agent`, а функція-маршрутизатор (`route_supervisor`) спрямовує виконання через `add_conditional_edges`. Це вимагає більше коду на старті, але гарантує повну передбачуваність, зручне логування у LangSmith, надійні guardrails і роботу `interrupt()` для HITL.
- У **CrewAI** handoff реалізується **декларативно** через `Process.hierarchical`, `manager_agent` та `allow_delegation`. Це швидше для створення прототипу, бо достатньо описати ролі (`role`, `goal`, `backstory`), але логіка делегування залежить від того, як LLM інтерпретує промпт менеджера, що ускладнює дебаг і суворе дотримання політик безпеки.

**Висновок:** для швидкого MVP зручніший **CrewAI**, але для керованого дослідницького pipeline із вимогами безпеки, allowlist та HITL-підтвердженням кращим вибором є **LangGraph**.

