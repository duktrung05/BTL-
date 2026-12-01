"""Exact k-nearest-neighbour retrieval over L2-normalized TF-IDF vectors."""

from collections import defaultdict
from heapq import nsmallest
from math import sqrt

from ml.simple_ml import SparseTextVectorizer


CATEGORY_NAMES = {
    "Cardiovascular diseases": "Tim mạch",
    "Digestive system diseases": "Hệ tiêu hóa",
    "General pathological conditions": "Bệnh lý chung",
    "Neoplasms": "Khối u",
    "Nervous system diseases": "Hệ thần kinh",
}


def normalize(vector):
    norm = sqrt(sum(value * value for value in vector.values()))
    return {feature: value / norm for feature, value in vector.items()} if norm else {}


def predict_category(bundle, text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Hãy nhập truy vấn hoặc abstract tiếng Anh.")
    vectors = bundle["vectorizer"].transform([text])
    if not vectors[0]:
        raise ValueError("Không nhận ra từ phù hợp. Hãy nhập mô tả y khoa bằng tiếng Anh.")
    probabilities = bundle["classifier"].predict_proba(vectors)[0]
    category = max(probabilities, key=probabilities.get)
    return {
        "category": category,
        "category_vi": CATEGORY_NAMES.get(category, category),
        "probability": probabilities[category],
        "probabilities": probabilities,
    }


class NoKnownTerms(ValueError):
    """The query has no terms in the fitted sparse vocabulary."""


class SearchIndex:
    """Postings accelerate exact cosine scoring; no approximate search or refit per query."""

    def __init__(self, vectorizer, documents):
        self.vectorizer = vectorizer
        self.documents = {row["id"]: row for row in documents}
        if len(self.documents) != len(documents):
            raise ValueError("Document IDs must be unique")
        self.postings = defaultdict(list)
        vectors = vectorizer.transform(row["abstract"] for row in documents)
        for row, vector in zip(documents, vectors, strict=True):
            for feature, weight in normalize(vector).items():
                self.postings[feature].append((row["id"], weight))

    @classmethod
    def build(cls, fit_documents, documents, *, ngram_range=(1, 1), split_hyphens=False):
        # Vocabulary and IDF learn only from the designated reference collection.
        vectorizer = SparseTextVectorizer(mode="tfidf", min_df=2, max_features=40_000,
                                          ngram_range=ngram_range, split_hyphens=split_hyphens)
        vectorizer.fit(row["abstract"] for row in fit_documents)
        return cls(vectorizer, documents)

    @staticmethod
    def validate(text, k, category):
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Hãy nhập truy vấn hoặc abstract tiếng Anh.")
        if len(text) > 20_000:
            raise ValueError("Truy vấn tối đa 20.000 ký tự.")
        if type(k) is not int or not 1 <= k <= 20:
            raise ValueError("Số kết quả phải từ 1 đến 20.")
        if category and category not in CATEGORY_NAMES:
            raise ValueError("Nhóm bệnh không hợp lệ.")

    def search(self, text, k=5, category=None, exclude_id=None):
        self.validate(text, k, category)
        query = normalize(self.vectorizer.transform([text])[0])
        if not query:
            raise NoKnownTerms("Không nhận ra từ phù hợp. Hãy nhập mô tả y khoa bằng tiếng Anh.")
        scores = defaultdict(float)
        for feature, weight in query.items():
            for doc_id, document_weight in self.postings.get(feature, ()):
                if doc_id == exclude_id:
                    continue
                if category and self.documents[doc_id]["category"] != category:
                    continue
                scores[doc_id] += weight * document_weight
        best = nsmallest(k, scores, key=lambda doc_id: (-scores[doc_id], doc_id))
        return [self.summarize(doc_id, min(1.0, scores[doc_id])) for doc_id in best if scores[doc_id] > 0]

    def summarize(self, doc_id, similarity):
        row = self.documents[doc_id]
        return {
            "id": doc_id,
            "title": row["title"],
            "title_is_derived": row.get("title_is_derived", True),
            "category": row["category"],
            "category_vi": CATEGORY_NAMES.get(row["category"], row["category"]),
            "preview": row["abstract"][:420],
            "similarity": round(similarity, 6),
        }
