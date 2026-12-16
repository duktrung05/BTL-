import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ml.evaluate_search import scores
from ml.retrieval import SearchIndex
from ml.semantic import Span, chunk_spans
from service import SearchModeUnavailable, SearchService, fuse


class DenseStub:
    metadata = {"built_at_utc": "2026-11-24T13:00:00Z"}

    def __init__(self, index):
        self.index = index

    def search(self, text, k=5, category=None, exclude_id=None):
        return [
            {**self.index.summarize(key, 0.6), "match": {"start": 0, "end": 4, "text": row["abstract"][:4]}}
            for key, row in reversed(list(self.index.documents.items()))
            if key != exclude_id and (not category or category == row["category"])
        ][:k]


class HybridTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {"id": "a", "abstract": "trẻ ngủ", "title": "Heart attack", "category": "me_va_be"},
            {"id": "b", "abstract": "trẻ khỏe", "title": "Heart disease", "category": "me_va_be"},
            {"id": "c", "abstract": "ăn khỏe", "title": "Gut disease", "category": "dinh-duong"},
        ]
        self.index = SearchIndex.build(self.rows, self.rows)
        self.bundle = {"vectorizer": self.index.vectorizer, "classifier": self, "metadata": {}}

    def predict_proba(self, vectors):
        return [{"me_va_be": 1.0} for _ in vectors]

    def test_default_and_unavailable_dense(self):
        service = SearchService(self.bundle, self.index)
        self.assertEqual(service.search("trẻ", language="vi")["mode"], "knn")
        with self.assertRaises(SearchModeUnavailable):
            service.search("trẻ", language="vi", mode="semantic")
        self.assertEqual(service.metadata()["search_modes"], ["knn", "keyword"])
        self.assertEqual(service.answer("trẻ", generator="extractive")["retrieval"]["mode"], "keyword")

    def test_hybrid_deduplicates_and_tracks_two_branch_ranks(self):
        service = SearchService(self.bundle, self.index, dense_index=DenseStub(self.index))
        result = service.search("trẻ", language="vi", mode="hybrid", category="me_va_be")
        self.assertEqual(len(result["results"]), 2)
        self.assertEqual({item["id"] for item in result["results"]}, {"a", "b"})
        self.assertEqual(result["results"][0]["ranks"], {"keyword": 1, "semantic": 2})
        self.assertIn("match", result["results"][0])
        self.assertAlmostEqual(result["results"][0]["rrf_score"], 1 / 61 + 1 / 62)
        self.assertNotIn("a", [row["id"] for row in service.similar("a", mode="hybrid")["results"]])

    def test_hybrid_handles_no_keyword_terms_without_hiding_input_errors(self):
        service = SearchService(self.bundle, self.index, dense_index=DenseStub(self.index))
        result = service.search("xyzzy", language="vi", mode="hybrid")
        self.assertEqual(result["results"][0]["ranks"], {"semantic": 1})
        self.assertIsNone(result["prediction"])
        with self.assertRaises(ValueError):
            service.search("xyzzy", language="vi", mode="hybrid", category="unknown")

    def test_hard_split_covers_each_token_and_makes_progress(self):
        text = "One fine day. Two fine days. Three very fine days."
        import re
        offsets = [match.span() for match in re.finditer(r"\w+", text)]
        spans = chunk_spans(text, offsets, budget=3)
        self.assertEqual(spans[0].start, 0)
        self.assertEqual(spans[-1].end, len(text))
        self.assertTrue(all(any(span.start <= start < end <= span.end for span in spans) for start, end in offsets))
        self.assertTrue(all(sum(span.start <= start < end <= span.end for start, end in offsets) <= 3
                            for span in spans))
        self.assertEqual(chunk_spans("short", [(0, 5)]), [Span(0, 5)])

    def test_recall_denominator_and_empty_queries(self):
        self.assertEqual(scores([{"id": "x"}, {"id": "b"}], {"a", "b"}),
                         {"precision_at_5": 0.2, "mrr_at_10": 0.5, "recall_at_10": 0.5})
        self.assertIsNone(scores([], set())["recall_at_10"])

    def test_equal_rrf_scores_are_tied_by_document_id(self):
        left = {"id": "a", "similarity": 0.1}
        right = {"id": "b", "similarity": 0.9}
        self.assertEqual([row["id"] for row in fuse([right], [left], 2)], ["a", "b"])
