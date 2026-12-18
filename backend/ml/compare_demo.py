"""Compare the demo retrieval paths on one frozen corpus, excluding private uploads."""
import json
from statistics import mean

from ml.evaluate_search import QUERIES, judge_by_patterns, scores
from ml.ingestion import UploadedStore
from service import BACKEND, SearchService


def compare(service, cases):
    modes = ["knn", "predicted", "keyword"]
    if service.dense_index is not None:
        modes.extend(["semantic", "hybrid"])
    documents = service.index.documents
    rows = []
    for case in cases:
        if case["split"] != "test":
            continue
        relevant = judge_by_patterns(case, documents)
        metrics = {}
        for mode in modes:
            filtered = mode == "predicted"
            hits = service.search(case["query"], mode="knn" if filtered else mode,
                                  category="predicted" if filtered else None, k=10)["results"]
            metrics[mode] = scores(hits, relevant)
        rows.append({"query": case["query"], "metrics": metrics})
    summary = {}
    for mode in modes:
        summary[mode] = {}
        for key in ("precision_at_5", "recall_at_10", "mrr_at_10"):
            values = [row["metrics"][mode][key] for row in rows]
            valid = [v for v in values if v is not None]
            summary[mode][key] = round(mean(valid), 6) if valid else None
    return {"documents": len(documents), "summary": summary, "rows": rows}


if __name__ == "__main__":
    report = compare(SearchService(upload_store=UploadedStore()), json.loads(QUERIES.read_text(encoding="utf-8")))
    path = BACKEND / "reports" / "demo_comparison.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(report["summary"])
