"""Application boundary shared by the local HTTP API and integration tests."""

import json
import logging
import pickle
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from ml.retrieval import CATEGORY_NAMES, NoKnownTerms, SearchIndex, predict_category
from ml.semantic import DenseIndex, MiniLM, corpus_signature
from ml.translation import QueryTranslator


BACKEND = Path(__file__).resolve().parent
ARTIFACTS = BACKEND / "artifacts"
METHODS = ("keyword", "semantic", "hybrid")
DEMO_GEOMETRY = "chunks"
RRF_CONSTANT = 60
RRF_DEPTH = 20


class SearchModeUnavailable(RuntimeError):
    """The optional dense search components are unavailable."""


def fuse(keyword, semantic, k):
    hits = {}
    for mode, ranked in (("keyword", keyword), ("semantic", semantic)):
        for rank, row in enumerate(ranked, 1):
            item = hits.setdefault(row["id"], {**row, "ranks": {}, "rrf_score": 0.0})
            item["ranks"][mode] = rank
            item["rrf_score"] += 1 / (RRF_CONSTANT + rank)
            if "match" in row:
                item["match"] = row["match"]
    ranked = sorted(hits.values(), key=lambda row: (-row["rrf_score"], row["id"]))[:k]
    for row in ranked:
        row["rrf_score"] = round(row["rrf_score"], 8)
    return ranked


class SearchService:
    def __init__(self, bundle=None, index=None, translator=None, dense_index=None):
        if bundle is None:
            with (ARTIFACTS / "naive_bayes_model.pkl").open("rb") as handle:
                bundle = pickle.load(handle)
        self.keyword_updated_at = None
        self.snapshot_created_at = None
        if index is None:
            keyword_path = ARTIFACTS / "search_index.pkl"
            with keyword_path.open("rb") as handle:
                index = pickle.load(handle)
            self.keyword_updated_at = datetime.fromtimestamp(keyword_path.stat().st_mtime, timezone.utc).isoformat()
            try:
                manifest_path = BACKEND / "data" / "processed" / "dataset_manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                self.snapshot_created_at = manifest["created_at_utc"]
            except (OSError, KeyError, ValueError) as exc:
                logging.warning("Could not read the dataset manifest: %s", exc)
            if dense_index is None:
                path = ARTIFACTS / f"semantic_{DEMO_GEOMETRY}.npz"
                if path.exists():
                    try:
                        encoder = MiniLM(ARTIFACTS / "medfind_minilm")
                        signature = corpus_signature(index.documents.values())
                        dense_index = DenseIndex(path, index, encoder, signature)
                    except (OSError, ImportError, ValueError, KeyError, RuntimeError) as exc:
                        logging.warning("Dense search is unavailable: %s", exc)
        self.bundle = bundle
        self.index = index
        self.dense_index = dense_index
        self.translator = translator if translator is not None else QueryTranslator()

    def metadata(self):
        return {
            "documents": len(self.index.documents),
            "categories": [{"id": key, "name": value} for key, value in CATEGORY_NAMES.items()],
            "language": "English",
            "query_languages": ["vi", "en"],
            "translation": {"ready": self.translator.ready, "mode": "local_glossary_then_online", "provider": "Medical glossary + MyMemory", "query_byte_limit": 500},
            "source": "TimSchopf/medical_abstracts",
            "source_url": "https://huggingface.co/datasets/TimSchopf/medical_abstracts",
            "license": "CC BY-SA 3.0",
            "snapshot_created_at": self.snapshot_created_at,
            "index_updated_at": {
                "keyword": self.keyword_updated_at,
                "semantic": self.dense_index.metadata.get("built_at_utc") if self.dense_index is not None else None,
            },
            "search_modes": list(METHODS if self.dense_index is not None else METHODS[:1]),
            "classification_metrics": self.bundle["metadata"].get("test_metrics", {}),
        }

    def search(self, query, k=5, category=None, exclude_id=None, language="auto", mode="keyword"):
        if mode not in METHODS:
            raise ValueError("Chế độ tìm kiếm không hợp lệ.")
        if mode != "keyword" and self.dense_index is None:
            raise SearchModeUnavailable("Chưa có chỉ mục ngữ nghĩa. Có thể dùng chế độ Từ khóa.")
        started = perf_counter()
        translation = self.translator.prepare(query, language)
        search_query = translation["text"]
        SearchIndex.validate(search_query, k, category)
        if mode == "keyword":
            results = self.index.search(search_query, k=k, category=category, exclude_id=exclude_id)
        elif mode == "semantic":
            results = self.dense_index.search(search_query, k=k, category=category, exclude_id=exclude_id)
        else:
            try:
                keyword = self.index.search(search_query, k=RRF_DEPTH, category=category, exclude_id=exclude_id)
            except NoKnownTerms:
                keyword = []
            semantic = self.dense_index.search(search_query, k=RRF_DEPTH, category=category, exclude_id=exclude_id)
            results = fuse(keyword, semantic, k)
        try:
            prediction = predict_category(self.bundle, search_query)
        except ValueError:
            prediction = None
        return {
            "query": query, "prediction": prediction, "results": results,
            "search_query": search_query, "translation": translation, "mode": mode,
            "count": len(results), "category_filter": category,
            "elapsed_ms": round((perf_counter() - started) * 1000, 2),
        }

    def document(self, doc_id):
        if doc_id not in self.index.documents:
            raise KeyError("Không tìm thấy tài liệu.")
        row = self.index.documents[doc_id]
        return {**row, "category_vi": CATEGORY_NAMES.get(row["category"], row["category"])}

    def similar(self, doc_id, k=5, mode="keyword"):
        row = self.document(doc_id)
        return self.search(row["abstract"], k=k, exclude_id=doc_id, language="en", mode=mode)
