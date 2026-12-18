import math
import unittest

from ml.retrieval import SearchIndex, predict_category
from ml.simple_ml import MultinomialNaiveBayes, SparseTextVectorizer
from service import SearchService


def fixture():
    documents = [
        {"id": "baby-1", "title": "Chăm sóc trẻ", "abstract": "trẻ sơ sinh chăm sóc ngủ", "category": "me_va_be", "language": "vi"},
        {"id": "baby-2", "title": "Giấc ngủ của trẻ", "abstract": "trẻ sơ sinh giấc ngủ mẹ", "category": "me_va_be", "language": "vi"},
        {"id": "food-1", "title": "Thực phẩm", "abstract": "rau quả vitamin thực phẩm chăm sóc", "category": "dinh-duong", "language": "vi"},
        {"id": "food-2", "title": "Dinh dưỡng", "abstract": "rau quả vitamin chất xơ", "category": "dinh-duong", "language": "vi"},
    ]
    vectorizer = SparseTextVectorizer(mode="tfidf", min_df=1)
    vectors = vectorizer.fit_transform(row["abstract"] for row in documents)
    classifier = MultinomialNaiveBayes(alpha=0.1).fit(vectors, [row["category"] for row in documents], len(vectorizer.vocabulary_))
    bundle = {"vectorizer": vectorizer, "classifier": classifier, "metadata": {"test_metrics": {}}}
    return documents, bundle, SearchIndex(vectorizer, documents)


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.documents, self.bundle, self.index = fixture()

    def test_cosine_matches_direct_calculation(self):
        query = "sơ sinh trẻ"
        vector = self.index.vectorizer.transform([query])[0]
        expected = []
        for row, other in zip(self.documents, self.index.vectorizer.transform(row["abstract"] for row in self.documents)):
            dot = sum(weight * other.get(feature, 0) for feature, weight in vector.items())
            score = dot / (math.sqrt(sum(x*x for x in vector.values())) * math.sqrt(sum(x*x for x in other.values())))
            if score > 0:
                expected.append((row["id"], score))
        expected.sort(key=lambda item: (-item[1], item[0]))
        actual = self.index.search(query, k=5)
        self.assertEqual([row["id"] for row in actual], [doc_id for doc_id, _ in expected])
        for row, (_, score) in zip(actual, expected):
            self.assertAlmostEqual(row["similarity"], score, places=6)

    def test_filters_and_self_exclusion(self):
        results = self.index.search("trẻ chăm vitamin", category="dinh-duong", exclude_id="food-1")
        self.assertEqual([row["id"] for row in results], ["food-2"])

    def test_no_zero_similarity_results(self):
        self.assertEqual(self.index.search("sơ", category="dinh-duong"), [])

    def test_invalid_queries_and_parameters(self):
        for query in ("", "   ", "!!!", "xyzzyqwerty"):
            with self.subTest(query=query), self.assertRaises(ValueError):
                self.index.search(query)
        for k in (0, 21, -1, True):
            with self.subTest(k=k), self.assertRaises(ValueError):
                self.index.search("trẻ", k=k)
        with self.assertRaises(ValueError):
            self.index.search("trẻ", category="invalid")

    def test_nb_rejects_out_of_vocabulary(self):
        with self.assertRaises(ValueError):
            predict_category(self.bundle, "xyzzyqwerty !!!")

    def test_held_out_terms_do_not_enter_vocabulary(self):
        reference = self.documents[:2]
        held_out = {"id": "test", "title": "Test", "abstract": "nevertrainedtoken trẻ", "category": "me_va_be"}
        index = SearchIndex.build(reference, reference + [held_out])
        self.assertNotIn("nevertrainedtoken", index.vectorizer.vocabulary_)

    def test_combined_service_and_recommendations(self):
        service = SearchService(self.bundle, self.index)
        result = service.search("trẻ sơ sinh")
        self.assertEqual(result["prediction"]["category"], "me_va_be")
        self.assertEqual(result["results"][0]["category"], "me_va_be")
        similar = service.similar("baby-1")
        self.assertNotIn("baby-1", [row["id"] for row in similar["results"]])
        with self.assertRaises(KeyError):
            service.document("missing")

    def test_default_knn_preserves_exact_cosine_without_reranking(self):
        service = SearchService(self.bundle, self.index)
        query = "chăm sóc trẻ sơ sinh"
        result = service.search(query, k=3)
        self.assertEqual(result["prediction"], predict_category(self.bundle, query))
        plain = [{k: v for k, v in row.items() if k != "explanation"} for row in result["results"]]
        self.assertEqual(plain, self.index.search(query, k=3))
        for row in result["results"]:
            terms = row["explanation"]["terms"]
            self.assertTrue(terms)
            for item in terms:
                self.assertIn(item["term"], query.split())
                self.assertEqual(item["contribution"], item["query_weight"] * item["document_weight"])
            self.assertAlmostEqual(sum(t["contribution"] for t in terms), row["similarity"], places=6)
        self.assertNotIn("answer", result)
        self.assertTrue(service.search(query, mode="keyword")["query_analysis"]["focus"])

    def test_long_explanation_preserves_cosine(self):
        text = "chăm sóc trẻ sơ sinh dinh dưỡng giấc ngủ vitamin canxi"
        docs = [dict(row, abstract=text) for row in self.documents]
        row = SearchIndex.build(docs, docs).search(text, explain=True)[0]
        info = row["explanation"]
        self.assertEqual(len(info["terms"]), 8)
        self.assertGreater(info["remaining"], 0)
        self.assertAlmostEqual(sum(t["contribution"] for t in info["terms"]) + info["remaining"], 1)


if __name__ == "__main__":
    unittest.main()
