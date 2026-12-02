"""Run a reproducible retrieval pilot and export blind judgments for review."""

import argparse
import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from ml.build_search import load
from ml.build_semantic import ARTIFACTS, MODEL_DIRECTORY
from ml.retrieval import NoKnownTerms, SearchIndex
from ml.semantic import DenseIndex, MiniLM, corpus_signature, sha256_file
from service import RRF_DEPTH, fuse


BACKEND = Path(__file__).resolve().parents[1]
QUERIES = BACKEND / "data" / "evaluation" / "retrieval_queries_vi.json"
OUTPUT = BACKEND / "reports" / "retrieval_review_vi"
METHODS = ("keyword", "keyword_bigram", "keyword_split_hyphens", "semantic_full", "semantic_chunks", "hybrid")


def keyword_hits(index, query):
    try:
        return index.search(query, k=RRF_DEPTH)
    except NoKnownTerms:
        return []


def judge_by_patterns(query, documents):
    """A reproducible proxy: all query-specific concept groups must appear."""
    patterns = [re.compile(item, re.I) for item in query["required_patterns"]]
    return {identifier for identifier, row in documents.items()
            if all(pattern.search(row["abstract"]) for pattern in patterns)}


def scores(hits, relevant):
    retrieved = [hit["id"] in relevant for hit in hits[:10]]
    return {
        "precision_at_5": sum(retrieved[:5]) / 5,
        "mrr_at_10": next((1 / rank for rank, match in enumerate(retrieved, 1) if match), 0.0),
        "recall_at_10": sum(retrieved) / len(relevant) if relevant else None,
    }


def aggregate(runs, split):
    summary = {}
    for mode in METHODS:
        cases = [run["methods"][mode] for run in runs if run["split"] == split]
        if not cases:
            continue
        metrics = {}
        for name in ("precision_at_5", "mrr_at_10", "recall_at_10"):
            values = [case["metrics"][name] for case in cases if case["metrics"][name] is not None]
            metrics[name] = round(mean(values), 6) if values else None
        summary[mode] = {**metrics, "queries": len(cases),
                         "median_latency_ms": round(median(case["latency_ms"] for case in cases), 3)}
    return summary


def load_judgments(path):
    if path is None:
        return {}
    labels = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            grade = row["grade"].strip()
            if not grade:
                continue
            key = (row["query_id"], row["doc_id"])
            if key in labels or grade not in {"0", "1", "2"}:
                raise ValueError(f"Invalid or duplicate judgment: {key}")
            labels[key] = (int(grade), row.get("reason", ""))
    return labels


def evaluate(queries, sparse, dense, reference, judgments):
    reference_ids = set(reference)
    trace, review_rows, judged_runs = [], [], []
    dense["full"].encoder.encode(["tìm tài liệu sức khỏe"])
    for query in queries:
        text = query["query"]
        relevant = judge_by_patterns(query, reference)
        methods, prepared, elapsed = {}, {}, {}

        for name, index in sparse.items():
            started = perf_counter()
            prepared[name] = keyword_hits(index, text)
            elapsed[name] = (perf_counter() - started) * 1000

        started = perf_counter()
        vector = dense["full"].encoder.encode([text])[0]
        encoding_ms = (perf_counter() - started) * 1000
        for name, index in dense.items():
            started = perf_counter()
            mode = f"semantic_{name}"
            prepared[mode] = index.rank(vector, RRF_DEPTH, allowed_ids=reference_ids)
            elapsed[mode] = encoding_ms + (perf_counter() - started) * 1000

        started = perf_counter()
        prepared["hybrid"] = fuse(prepared["keyword"], prepared["semantic_chunks"], RRF_DEPTH)
        elapsed["hybrid"] = elapsed["keyword"] + elapsed["semantic_chunks"] + (perf_counter() - started) * 1000

        for mode, hits in prepared.items():
            methods[mode] = {
                "latency_ms": round(elapsed[mode], 3),
                "metrics": scores(hits, relevant),
                "hits": [
                    {"id": hit["id"], "score": hit.get("rrf_score", hit["similarity"]),
                     "matches_patterns": hit["id"] in relevant,
                     **({"branch_ranks": hit["ranks"]} if "ranks" in hit else {}),
                     **({"span": [hit["match"]["start"], hit["match"]["end"]]} if "match" in hit else {})}
                    for hit in hits
                ],
            }

        pool = sorted({hit["id"] for hits in prepared.values() for hit in hits[:10]})
        query_id = query["id"]
        trace.append({"query_id": query_id, "split": query["split"], "kind": query["kind"],
                      "query": text, "proxy_relevant_in_reference": len(relevant),
                      "pooled_top10": len(pool), "methods": methods})
        reviewed_ids = {identifier for identifier in pool if (query_id, identifier) in judgments}
        for identifier in pool:
            review_rows.append({"query_id": query_id, "split": query["split"], "query": text,
                                "intent": query["intent"], "doc_id": identifier,
                                "abstract": reference[identifier]["abstract"],
                                "grade": judgments.get((query_id, identifier), ("", ""))[0],
                                "reason": judgments.get((query_id, identifier), ("", ""))[1]})
        if pool and len(reviewed_ids) == len(pool):
            reviewed_relevant = {identifier for identifier in pool if judgments[query_id, identifier][0] >= 1}
            judged_runs.append({"split": query["split"], "methods": {
                mode: {"metrics": scores(hits, reviewed_relevant), "latency_ms": elapsed[mode]}
                for mode, hits in prepared.items()
            }})
    return trace, review_rows, judged_runs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--judgments", type=Path, help="Optional reviewed CSV with query_id,doc_id,grade")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    train, validation, test = [load(split) for split in ("train", "validation", "test")]
    reference = train + validation
    documents = {row["id"]: row for row in reference}
    queries = json.loads(QUERIES.read_text(encoding="utf-8-sig"))
    judgments = load_judgments(args.judgments)
    unknown = {doc_id for _, doc_id in judgments} - documents.keys()
    if unknown:
        parser.error("Judgments belong to another corpus or split; create a Vietnamese review pool first.")
    sparse = {
        "keyword": SearchIndex.build(reference, reference),
        "keyword_bigram": SearchIndex.build(reference, reference, ngram_range=(1, 2)),
        "keyword_split_hyphens": SearchIndex.build(reference, reference, split_hyphens=True),
    }
    demo = SearchIndex(sparse["keyword"].vectorizer, reference + test)
    signature = corpus_signature(demo.documents.values())
    encoder = MiniLM(MODEL_DIRECTORY)
    dense = {name: DenseIndex(ARTIFACTS / f"semantic_{name}.npz", demo, encoder, signature)
             for name in ("full", "chunks")}
    trace, review_rows, judged = evaluate(queries, sparse, dense, documents, judgments)
    validation_scores = aggregate(trace, "validation")
    preferred = max(METHODS, key=lambda mode: (validation_scores[mode]["precision_at_5"],
                                               validation_scores[mode]["mrr_at_10"]))
    test_scores = aggregate(trace, "test")
    report = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": reference[0].get("source"),
        "query_spec_sha256": sha256_file(QUERIES),
        "reference_documents": len(reference),
        "reference_sha256": corpus_signature(reference),
        "reference_splits": ["train", "validation"],
        "labeling": "Concept regex co-occurrence on all reference abstracts. Screening proxy, not human relevance.",
        "demo_modes": ["keyword", "semantic_chunks", "hybrid"],
        "best_proxy_mode_on_validation": preferred,
        "dense_indexes": {name: {**index.metadata, "size_bytes": (ARTIFACTS / f"semantic_{name}.npz").stat().st_size}
                          for name, index in dense.items()},
        "proxy": {"validation": validation_scores, "test": test_scores},
        "pooled_pairs": len(review_rows),
        "pooled_pairs_reviewed": sum(row["grade"] != "" for row in review_rows),
        "complete_review_queries": len(judged),
        "judged_pool": {split: aggregate(judged, split) for split in ("validation", "test")} if judged else None,
        "no_proxy_relevant_queries": [row["query_id"] for row in trace if not row["proxy_relevant_in_reference"]],
    }
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "review_pool.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(review_rows[0]))
        writer.writeheader()
        writer.writerows(review_rows)
    with (args.output / "query_trace.jsonl").open("w", encoding="utf-8") as stream:
        for row in trace:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    (args.output / "metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
