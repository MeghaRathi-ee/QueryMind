import chromadb
from chromadb.utils import embedding_functions
from prompts.glossary import GLOSSARY

CHROMA_PATH = "./chroma_store"
GLOSSARY_COLLECTION = "business_glossary"
QUERY_COLLECTION = "past_queries"

embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"
)

def get_client():
    return chromadb.PersistentClient(path=CHROMA_PATH)

def build_glossary_index():
    client = get_client()

    try:
        client.delete_collection(GLOSSARY_COLLECTION)
    except:
        pass

    collection = client.create_collection(
        name=GLOSSARY_COLLECTION,
        embedding_function=embedding_fn
    )

    documents = []
    metadatas = []
    ids = []

    for i, entry in enumerate(GLOSSARY):
        doc = f"{entry['term']}: {entry['definition']}. SQL pattern: {entry['sql']}"
        documents.append(doc)
        metadatas.append({
            "term": entry["term"],
            "sql": entry["sql"],
            "tables": ", ".join(entry["tables"])
        })
        ids.append(f"glossary_{i}")

    collection.add(documents=documents, metadatas=metadatas, ids=ids)
    print(f"Glossary index built: {len(documents)} terms")


def add_past_query(question: str, sql: str, tables: list):
    client = get_client()

    try:
        collection = client.get_collection(
            name=QUERY_COLLECTION,
            embedding_function=embedding_fn
        )
    except:
        collection = client.create_collection(
            name=QUERY_COLLECTION,
            embedding_function=embedding_fn
        )

    import hashlib
    doc_id = "query_" + hashlib.md5(question.encode()).hexdigest()[:8]

    collection.upsert(
        documents=[question],
        metadatas=[{"sql": sql, "tables": ", ".join(tables)}],
        ids=[doc_id]
    )


def retrieve_context(question: str, n_results: int = 3) -> dict:
    client = get_client()
    context = {"glossary_matches": [], "similar_queries": []}

    try:
        glossary_col = client.get_collection(
            name=GLOSSARY_COLLECTION,
            embedding_function=embedding_fn
        )
        results = glossary_col.query(query_texts=[question], n_results=n_results)
        for i, doc in enumerate(results["documents"][0]):
            context["glossary_matches"].append({
                "text": doc,
                "metadata": results["metadatas"][0][i],
                "distance": results["distances"][0][i]
            })
    except Exception as e:
        print(f"Glossary retrieval error: {e}")

    try:
        query_col = client.get_collection(
            name=QUERY_COLLECTION,
            embedding_function=embedding_fn
        )
        results = query_col.query(query_texts=[question], n_results=n_results)
        for i, doc in enumerate(results["documents"][0]):
            context["similar_queries"].append({
                "question": doc,
                "sql": results["metadatas"][0][i]["sql"],
                "distance": results["distances"][0][i]
            })
    except:
        pass  # No past queries yet — that's fine

    return context


def format_context_for_prompt(context: dict) -> str:
    lines = []

    if context["glossary_matches"]:
        lines.append("=== BUSINESS GLOSSARY (relevant terms) ===")
        for match in context["glossary_matches"]:
            if match["distance"] < 1.0:  # Only include close matches
                lines.append(f"  {match['text']}")
        lines.append("")

    if context["similar_queries"]:
        lines.append("=== SIMILAR PAST QUERIES (few-shot examples) ===")
        for match in context["similar_queries"]:
            if match["distance"] < 0.8:  # Only include very close matches
                lines.append(f"  Q: {match['question']}")
                lines.append(f"  SQL: {match['sql']}")
                lines.append("")

    return "\n".join(lines)


if __name__ == "__main__":
    print("Building glossary index...")
    build_glossary_index()
    print("\nTesting retrieval for 'show me churn rate':")
    context = retrieve_context("show me churn rate")
    print(format_context_for_prompt(context))