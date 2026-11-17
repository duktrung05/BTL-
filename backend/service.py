"""Application boundary shared by the local HTTP API and integration tests."""

import pickle
from pathlib import Path
from time import perf_counter

from ml.retrieval import CATEGORY_NAMES, predict_category
from ml.translation import QueryTranslator


BACKEND = Path(__file__).resolve().parent


class SearchService:
    def __init__(self, bundle=None, index=None, translator=None):
        if bundle is None:
            with (BACKEND / "artifacts" / "naive_bayes_model.pkl").open("rb") as handle:
                bundle = pickle.load(handle)
        if index is None:
            with (BACKEND / "artifacts" / "search_index.pkl").open("rb") as handle:
                index = pickle.load(handle)
        self.bundle = bundle
        self.index = index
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
            "classification_metrics": self.bundle["metadata"].get("test_metrics", {}),
        }

    def search(self, query, k=5, category=None, exclude_id=None, language="auto"):
        started = perf_counter()
        translation = self.translator.prepare(query, language)
        search_query = translation["text"]
        results = self.index.search(search_query, k=k, category=category, exclude_id=exclude_id)
        try:
            prediction = predict_category(self.bundle, search_query)
        except ValueError:
            prediction = None
        return {
            "query": query, "prediction": prediction, "results": results,
            "search_query": search_query, "translation": translation,
            "count": len(results), "category_filter": category,
            "elapsed_ms": round((perf_counter() - started) * 1000, 2),
        }

    def document(self, doc_id):
        if doc_id not in self.index.documents:
            raise KeyError("Không tìm thấy tài liệu.")
        row = self.index.documents[doc_id]
        return {**row, "category_vi": CATEGORY_NAMES.get(row["category"], row["category"])}

    def similar(self, doc_id, k=5):
        row = self.document(doc_id)
        return self.search(row["abstract"], k=k, exclude_id=doc_id, language="en")
