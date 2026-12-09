"""Verify saved artifacts, held-out NB metrics, and the actual HTTP application."""

import hashlib
import json
import re
import sys
import threading
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from ml.metrics import classification_metrics
from server import make_handler
from service import SearchService


def main():
    data_dir = BACKEND / "data/processed"
    manifest = json.loads((data_dir / "dataset_manifest.json").read_text(encoding="utf-8"))
    assert manifest["language"] == "vi"
    for filename, expected in manifest["files"].items():
        assert hashlib.sha256((data_dir / filename).read_bytes()).hexdigest() == expected["sha256"], filename
    service = SearchService()
    assert service.bundle["metadata"]["language"] == "vi"
    assert all(row["language"] == "vi" for row in service.index.documents.values())
    assert len(service.index.documents) == manifest["total_records"]
    test = [json.loads(line) for line in (data_dir / "test.jsonl").read_text(encoding="utf-8").splitlines()]
    vectors = service.bundle["vectorizer"].transform(row["abstract"] for row in test)
    metrics = classification_metrics([row["category"] for row in test], service.bundle["classifier"].predict(vectors), service.bundle["classifier"].classes_)
    stored = service.bundle["metadata"]["test_metrics"]
    for name in ("accuracy", "macro_f1", "macro_precision", "macro_recall", "weighted_f1"):
        assert metrics[name] == stored[name], name

    examples = [
        ("Tim mạch", "điều trị tăng huyết áp"),
        ("Tiêu hóa", "đau bụng viêm loét dạ dày"),
        ("Dinh dưỡng", "thực phẩm giàu vitamin"),
        ("Mẹ và bé", "chăm sóc trẻ sơ sinh"),
        ("Khỏe đẹp", "chăm sóc da mụn"),
        ("Sức khỏe", "phòng bệnh tiểu đường"),
        ("Vận động", "tập thể dục sức khỏe"),
        ("Thai kỳ", "dinh dưỡng khi mang thai"),
        ("Thần kinh", "đau đầu mất ngủ"),
        ("Hô hấp", "ho sốt viêm phổi"),
    ]
    assert service.metadata()["source"] == "mtue29/vietnamese-medical-dataset"
    assert service.metadata()["language"] == "vi"
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(service))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"

    def get(path):
        with urlopen(base + path, timeout=10) as response:
            return json.load(response)

    def post(path, payload):
        request = Request(
            base + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=30) as response:
            return json.load(response)

    outputs = []
    try:
        assert get("/api/health")["application"] == "medfind"
        for request in (
            lambda: get("/api/search?" + urlencode({"q": "chăm sóc trẻ", "lang": "en"})),
            lambda: post("/api/answer", {"q": "chăm sóc trẻ", "lang": "en"}),
        ):
            try:
                request()
                raise AssertionError("Expected unsupported language rejection")
            except HTTPError as error:
                assert error.code == 400
        for mode in service.metadata()["search_modes"]:
            for topic, query in examples:
                response = get("/api/search?" + urlencode({"q": query, "k": 5, "mode": mode}))
                assert response["search_query"] == query
                assert len(response["results"]) == 5
                assert response["mode"] == mode
                score = "rrf_score" if mode == "hybrid" else "similarity"
                assert all(row[score] > 0 for row in response["results"])
                first = response["results"][0]
                document = get("/api/documents/" + first["id"])
                assert document["abstract"]
                similar = get("/api/similar?" + urlencode({"id": first["id"], "mode": mode}))
                assert first["id"] not in {row["id"] for row in similar["results"]}
                filtered = get("/api/search?" + urlencode({"q": query, "category": first["category"], "mode": mode}))
                assert all(row["category"] == first["category"] for row in filtered["results"])
                outputs.append({"mode": mode, "intended_topic": topic, "query": query, "prediction": response["prediction"], "results": response["results"], "elapsed_ms": response["elapsed_ms"]})
        for query in ("", "!!!", "xyzzyqwerty"):
            try:
                get("/api/search?" + urlencode({"q": query}))
                raise AssertionError("Expected invalid query rejection")
            except HTTPError as error:
                assert error.code == 400
        rag_mode = "hybrid" if service.dense_index is not None else "keyword"
        rag = post("/api/answer", {
            "q": "chăm sóc trẻ sơ sinh",
            "k": 5,
            "mode": rag_mode,
            "generator": "extractive",
        })
        cited = {int(number) for number in re.findall(r"\[(\d+)\]", rag["answer"])}
        available = {source["number"] for source in rag["citations"]}
        assert rag["answer"] and cited and cited <= available
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    reports = BACKEND / "reports"
    (reports / "demo_queries.json").write_text(json.dumps(outputs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    verification = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": manifest["source"], "native_vietnamese_queries": True,
        "all_documents_and_model_vietnamese": True,
        "unsupported_language_rejected_search_and_rag": True,
        "status": "PASS", "python": sys.version.split()[0],
        "manifest_hashes_match": True, "documents": len(service.index.documents),
        "nb_test_predictions_rechecked": len(test), "nb_metrics_match": True,
        "search_modes": service.metadata()["search_modes"],
        "http_demo_queries": len(outputs), "filter_detail_similar_checks": True,
        "rag_answer_and_citations_checked": True,
        "empty_and_oov_rejected": True,
        "manual_relevance_review": "Not performed by a human expert; demo queries are functional checks.",
    }
    (reports / "verification.json").write_text(json.dumps(verification, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(verification, indent=2))


if __name__ == "__main__":
    main()
