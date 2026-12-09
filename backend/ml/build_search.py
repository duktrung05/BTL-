"""Build the demo collection and evaluate retrieval with held-out test queries."""

import csv
import json
import pickle
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from ml.retrieval import SearchIndex
from ml.corpus import require_vietnamese_documents


BACKEND = Path(__file__).resolve().parents[1]
DATA = BACKEND / "data" / "processed"
REPORTS = BACKEND / "reports"


def load(split):
    rows = [json.loads(line) for line in (DATA / f"{split}.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    require_vietnamese_documents(rows)
    return rows


def main():
    train, validation, test = (load(split) for split in ("train", "validation", "test"))
    reference = train + validation
    index = SearchIndex.build(reference, reference)
    outcomes = []
    for query in test:
        started = perf_counter()
        results = index.search(query["abstract"], k=5, exclude_id=query["id"])
        matching = sum(row["category"] == query["category"] for row in results)
        outcomes.append({
            "id": query["id"], "category": query["category"],
            "returned": len(results), "same_label_at_5": matching / 5,
            "top1_same_label": bool(results and results[0]["category"] == query["category"]),
            "latency_ms": round((perf_counter() - started) * 1000, 3),
        })
    metrics = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "algorithm": "Exact KNN, L2 TF-IDF, cosine similarity, k=5",
        "fit_and_reference_splits": ["train", "validation"],
        "reference_documents": len(reference), "test_queries": len(test),
        "same_label_at_5": round(sum(row["same_label_at_5"] for row in outcomes) / len(outcomes), 6),
        "top1_same_label_rate": round(sum(row["top1_same_label"] for row in outcomes) / len(outcomes), 6),
        "mean_latency_ms": round(sum(row["latency_ms"] for row in outcomes) / len(outcomes), 3),
        "interpretation": "Source-label agreement proxy; not human-judged topical relevance or clinical validation.",
        "per_category": {},
    }
    for category in sorted({row["category"] for row in outcomes}):
        subset = [row for row in outcomes if row["category"] == category]
        metrics["per_category"][category] = {
            "queries": len(subset),
            "same_label_at_5": round(sum(row["same_label_at_5"] for row in subset) / len(subset), 6),
        }
    # Expand the demo collection after evaluation. IDF/vocabulary remain unchanged.
    demo = SearchIndex(index.vectorizer, reference + test)
    artifact = BACKEND / "artifacts" / "search_index.pkl"
    artifact.parent.mkdir(exist_ok=True)
    temporary = artifact.with_suffix(".part")
    with temporary.open("wb") as handle:
        pickle.dump(demo, handle, protocol=pickle.HIGHEST_PROTOCOL)
    temporary.replace(artifact)
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "knn_metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    with (REPORTS / "knn_test_queries.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(outcomes[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(outcomes)
    print(json.dumps({**metrics, "demo_documents": len(demo.documents)}, indent=2))


if __name__ == "__main__":
    main()
