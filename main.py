from agent.graph import GRAPH, load_profiles
from retrieval.tag_store import build_glossary_index
from dotenv import load_dotenv

load_dotenv()

print("Building TAG index...")
build_glossary_index()

print("Ready.\n")


def ask(question: str, history: list = None) -> dict:
    state = {
        "question": question,
        "schema": "",
        "tag_context": "",
        "sql": "",
        "columns": [],
        "rows": [],
        "error": "",
        "retry_count": 0,
        "final_answer": "",
        "selected_tables": [],
        "conversation_history": history or []
    }
    result = GRAPH.invoke(state)
    return result


def chat():
    print("QueryMind Agent ready. Type 'exit' to quit.\n")
    history = []

    while True:
        question = input("You: ").strip()
        if question.lower() == "exit":
            break
        if not question:
            continue

        result = ask(question, history)
        history = result.get("conversation_history", [])
        grounded = result.get("grounded_answer", {})

        print(f"\nSQL: {result['sql']}")
        if grounded.get("assumption"):
            print(f"Assumption: {grounded['assumption']}")
        print(f"Confidence: {grounded.get('confidence', 'N/A')}")
        print(f"Answer: {result['final_answer']}")
        print(f"Rows returned: {len(result.get('rows', []))}\n")


if __name__ == "__main__":
    chat()