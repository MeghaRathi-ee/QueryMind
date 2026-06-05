import time
import json
from agent.graph import GRAPH, load_profiles
from retrieval.tag_store import build_glossary_index
from eval.benchmark import BENCHMARK
from dotenv import load_dotenv

load_dotenv()

def check_sql_keywords(sql: str, must_contain: list) -> bool:
    sql_lower = sql.lower()
    return all(kw.lower() in sql_lower for kw in must_contain)


def run_single(item: dict, retries: int = 3) -> dict:
    for attempt in range(retries):
        try:
            state = {
                "question": item["question"],
                "schema": "",
                "tag_context": "",
                "sql": "",
                "columns": [],
                "rows": [],
                "error": "",
                "retry_count": 0,
                "final_answer": "",
                "selected_tables": [],
                "conversation_history": [],
                "assumption_note": "",
                "confidence": 0.0,
                "grounded_answer": {}
            }
            return GRAPH.invoke(state), None
        except Exception as e:
            if "rate_limit_exceeded" in str(e) or "429" in str(e):
                wait = 60 * (attempt + 1)
                print(f"  Rate limit hit. Waiting {wait}s before retry {attempt+1}/{retries}...")
                time.sleep(wait)
            else:
                return None, str(e)
    return None, "Rate limit: max retries exceeded"


def run_benchmark(subset=None):
    print("Building TAG index...")
    build_glossary_index()
    load_profiles()

    questions = BENCHMARK if subset is None else [q for q in BENCHMARK if q["difficulty"] in subset]
    results = []

    total = len(questions)
    passed = 0
    execution_errors = 0
    keyword_failures = 0
    retries_needed = 0

    print(f"\nRunning {total} benchmark questions...\n")

    for i, item in enumerate(questions):
        print(f"[{i+1}/{total}] {item['id']} ({item['difficulty']}): {item['question']}")

        start = time.time()
        result, crash_error = run_single(item)
        elapsed = round(time.time() - start, 2)

        if result is None:
            print(f"  CRASH: {crash_error}")
            execution_errors += 1
            results.append({
                "id": item["id"],
                "difficulty": item["difficulty"],
                "question": item["question"],
                "sql": "",
                "status": "CRASH",
                "execution_ok": False,
                "keyword_ok": False,
                "row_count": 0,
                "confidence": 0.0,
                "retry_count": 0,
                "latency_s": elapsed,
                "error": crash_error
            })
            continue

        sql = result.get("sql", "")
        rows = result.get("rows", [])
        error = result.get("error", "")
        retry_count = result.get("retry_count", 0)
        confidence = result.get("confidence", 0.0)

        execution_ok = not error
        keyword_ok = check_sql_keywords(sql, item["must_contain"])

        status = "PASS" if (execution_ok and keyword_ok) else "FAIL"
        if status == "PASS":
            passed += 1
        if not execution_ok:
            execution_errors += 1
        if not keyword_ok:
            keyword_failures += 1
        if retry_count > 0:
            retries_needed += 1

        print(f"  Status: {status} | Exec: {'OK' if execution_ok else 'FAIL'} | Keywords: {'OK' if keyword_ok else 'FAIL'} | Rows: {len(rows)} | Confidence: {confidence} | Time: {elapsed}s | Retries: {retry_count}")

        results.append({
            "id": item["id"],
            "difficulty": item["difficulty"],
            "question": item["question"],
            "sql": sql,
            "status": status,
            "execution_ok": execution_ok,
            "keyword_ok": keyword_ok,
            "row_count": len(rows),
            "expected_rows": item.get("expected_rows"),
            "confidence": confidence,
            "retry_count": retry_count,
            "latency_s": elapsed,
            "error": error
        })

    print(f"\n{'='*60}")
    print(f"BENCHMARK RESULTS")
    print(f"{'='*60}")
    print(f"Total questions:     {total}")
    print(f"Passed:              {passed} ({round(passed/total*100, 1)}%)")
    print(f"Execution errors:    {execution_errors}")
    print(f"Keyword failures:    {keyword_failures}")
    print(f"Needed retries:      {retries_needed}")
    avg_latency = round(sum(r["latency_s"] for r in results) / len(results), 2)
    print(f"Avg latency:         {avg_latency}s")

    print(f"\nBy difficulty:")
    for diff in ["simple", "medium", "hard", "ambiguous"]:
        subset_results = [r for r in results if r["difficulty"] == diff]
        if subset_results:
            subset_passed = sum(1 for r in subset_results if r["status"] == "PASS")
            print(f"  {diff:12} {subset_passed}/{len(subset_results)} ({round(subset_passed/len(subset_results)*100, 1)}%)")

    with open("eval/benchmark_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nFull results saved to eval/benchmark_results.json")

    return results


if __name__ == "__main__":
    run_benchmark()