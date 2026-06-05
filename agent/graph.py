from typing import TypedDict
from langgraph.graph import StateGraph, END
from langchain_groq import ChatGroq
from sqlalchemy import text
from db.connection import get_engine
from db.profiler import profile_all_tables
from prompts.builder import build_schema_prompt, select_relevant_tables
from retrieval.tag_store import retrieve_context, format_context_for_prompt, add_past_query
from dotenv import load_dotenv

load_dotenv()

llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)

# ── Ambiguous terms ───────────────────────────────────────────────────────────

AMBIGUOUS_TERMS = {
    "sales": ["order_items.price", "order_payments.payment_value"],
    "revenue": ["order_items.price + freight_value", "order_payments.payment_value"],
    "orders": ["all orders", "only delivered orders"],
    "best": ["highest revenue", "most orders", "highest review score"],
    "recent": ["last 30 days", "last 90 days", "last year"],
}

# ── State ─────────────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    question: str
    schema: str
    tag_context: str
    sql: str
    columns: list
    rows: list
    error: str
    retry_count: int
    final_answer: str
    selected_tables: list
    conversation_history: list
    assumption_note: str
    confidence: float
    grounded_answer: dict

# ── Profiles ──────────────────────────────────────────────────────────────────

PROFILES = None

def load_profiles():
    global PROFILES
    if PROFILES is None:
        print("Profiling database...")
        PROFILES = profile_all_tables()
        print("Ready.")
    return PROFILES

# ── Nodes ─────────────────────────────────────────────────────────────────────

def schema_lookup(state: AgentState) -> AgentState:
    profiles = load_profiles()
    question = state["question"]

    history_context = ""
    if state.get("conversation_history"):
        last = state["conversation_history"][-1]
        history_context = f"Previous question: {last['question']}\nPrevious SQL: {last['sql']}"

    full_question = f"{history_context}\nCurrent question: {question}" if history_context else question

    selected_tables = select_relevant_tables(full_question, profiles)
    schema = build_schema_prompt(profiles, selected_tables)

    return {**state, "schema": schema, "selected_tables": selected_tables}


def ambiguity_check(state: AgentState) -> AgentState:
    question_lower = state["question"].lower()
    detected = []

    for term, interpretations in AMBIGUOUS_TERMS.items():
        if term in question_lower:
            detected.append({
                "term": term,
                "interpretations": interpretations
            })

    if detected:
        assumptions = []
        for item in detected:
            assumption = f"'{item['term']}' interpreted as {item['interpretations'][0]}"
            assumptions.append(assumption)
        assumption_note = "Assumptions: " + "; ".join(assumptions)
        return {**state, "assumption_note": assumption_note}

    return {**state, "assumption_note": ""}


def confidence_scoring(state: AgentState) -> AgentState:
    context = retrieve_context(state["question"], n_results=1)
    confidence = 1.0

    if context["glossary_matches"]:
        distance = context["glossary_matches"][0]["distance"]
        confidence = max(0.0, 1.0 - distance)
    elif context["similar_queries"]:
        distance = context["similar_queries"][0]["distance"]
        confidence = max(0.0, 1.0 - distance)
    else:
        confidence = 0.5

    unknown_signals = ["how many", "what is", "show me", "list"]
    if any(s in state["question"].lower() for s in unknown_signals):
        confidence = min(confidence + 0.2, 1.0)

    return {**state, "confidence": round(confidence, 2)}


def tag_retrieval(state: AgentState) -> AgentState:
    context = retrieve_context(state["question"])
    tag_context = format_context_for_prompt(context)
    return {**state, "tag_context": tag_context}


def sql_generation(state: AgentState) -> AgentState:
    error_hint = ""
    if state.get("error"):
        error_hint = f"\nPrevious SQL failed with error: {state['error']}\nFix the SQL."

    prompt = f"""You are an expert SQL assistant working with a PostgreSQL database.

{state['schema']}

{state['tag_context']}

Rules:
- Return ONLY the SQL query, no explanation, no markdown, no backticks
- Use exact table and column names from the schema
- For date comparisons use CAST(column AS TIMESTAMP)
- Write valid PostgreSQL syntax
{error_hint}

Question: {state['question']}
SQL:"""

    response = llm.invoke(prompt)
    sql = response.content.strip()

    if sql.startswith("```"):
        sql = sql.split("```")[1]
        if sql.startswith("sql"):
            sql = sql[3:]
    sql = sql.strip()

    return {**state, "sql": sql, "error": ""}


def sql_execution(state: AgentState) -> AgentState:
    try:
        engine = get_engine()
        with engine.connect() as conn:
            result = conn.execute(text(state["sql"]))
            rows = [list(row) for row in result.fetchall()]
            columns = list(result.keys())
        return {**state, "columns": columns, "rows": rows, "error": ""}
    except Exception as e:
        return {**state, "columns": [], "rows": [], "error": str(e)}


def error_handler(state: AgentState) -> AgentState:
    retry_count = state.get("retry_count", 0) + 1
    print(f"  [Error Handler] Retry {retry_count}: {state['error']}")
    return {**state, "retry_count": retry_count}


def result_validator(state: AgentState) -> AgentState:
    rows = state.get("rows", [])
    columns = state.get("columns", [])
    warning = ""

    if len(rows) == 0:
        warning = "Query returned no results."
    elif len(rows) == 1 and len(columns) == 1:
        val = rows[0][0]
        if val is None:
            warning = "Query returned NULL."
        elif isinstance(val, (int, float)) and val < 0:
            warning = f"Warning: result is negative ({val}) — verify this is expected."

    if warning:
        print(f"  [Validator] {warning}")

    return {**state, "error": warning if "Warning" in warning else state.get("error", "")}


def response_generator(state: AgentState) -> AgentState:
    rows = state.get("rows", [])
    columns = state.get("columns", [])

    if not rows:
        answer = "No results found. The question may reference data not available in the database."
        grounded = {
            "answer": answer,
            "sql": state["sql"],
            "source_rows": [],
            "confidence": state.get("confidence", 0.0),
            "assumption": state.get("assumption_note", "")
        }
        return {**state, "final_answer": answer, "grounded_answer": grounded}

    prompt = f"""Given this question and SQL result, write a clear 1-2 sentence natural language answer.
Only use numbers and facts that appear in the Results below. Do not add any numbers not present in the data.

Question: {state['question']}
SQL: {state['sql']}
Columns: {columns}
Results (first 5 rows): {rows[:5]}
Total rows: {len(rows)}

Answer:"""

    response = llm.invoke(prompt)
    answer = response.content.strip()

    grounded = {
        "answer": answer,
        "sql": state["sql"],
        "source_rows": rows[:5],
        "columns": columns,
        "total_rows": len(rows),
        "confidence": state.get("confidence", 0.0),
        "assumption": state.get("assumption_note", "")
    }

    history = state.get("conversation_history", [])
    history.append({
        "question": state["question"],
        "sql": state["sql"],
        "rows": rows[:3]
    })

    if rows:
        add_past_query(state["question"], state["sql"], state["selected_tables"])

    return {**state, "final_answer": answer, "grounded_answer": grounded, "conversation_history": history}


# ── Edge logic ────────────────────────────────────────────────────────────────

def should_retry(state: AgentState) -> str:
    if state.get("error") and state.get("retry_count", 0) < 3:
        return "retry"
    return "validate"


# ── Build graph ───────────────────────────────────────────────────────────────

def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("schema_lookup", schema_lookup)
    graph.add_node("ambiguity_check", ambiguity_check)
    graph.add_node("confidence_scoring", confidence_scoring)
    graph.add_node("tag_retrieval", tag_retrieval)
    graph.add_node("sql_generation", sql_generation)
    graph.add_node("sql_execution", sql_execution)
    graph.add_node("error_handler", error_handler)
    graph.add_node("result_validator", result_validator)
    graph.add_node("response_generator", response_generator)

    graph.set_entry_point("schema_lookup")

    graph.add_edge("schema_lookup", "ambiguity_check")
    graph.add_edge("ambiguity_check", "confidence_scoring")
    graph.add_edge("confidence_scoring", "tag_retrieval")
    graph.add_edge("tag_retrieval", "sql_generation")
    graph.add_edge("sql_generation", "sql_execution")
    graph.add_conditional_edges(
        "sql_execution",
        should_retry,
        {"retry": "error_handler", "validate": "result_validator"}
    )
    graph.add_edge("error_handler", "sql_generation")
    graph.add_edge("result_validator", "response_generator")
    graph.add_edge("response_generator", END)

    return graph.compile()


GRAPH = build_graph()