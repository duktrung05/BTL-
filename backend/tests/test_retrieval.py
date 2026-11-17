import math
import unittest

from ml.retrieval import SearchIndex, predict_category
from ml.simple_ml import MultinomialNaiveBayes, SparseTextVectorizer
from service import SearchService


def fixture():
    documents = [
        {"id": "heart-1", "title": "Heart treatment", "abstract": "heart cardiac blood pressure treatment", "category": "Cardiovascular diseases"},
        {"id": "heart-2", "title": "Blood pressure", "abstract": "heart blood pressure hypertension therapy", "category": "Cardiovascular diseases"},
        {"id": "brain-1", "title": "Epilepsy treatment", "abstract": "brain seizure epilepsy treatment", "category": "Nervous system diseases"},
        {"id": "brain-2", "title": "Brain therapy", "abstract": "brain epilepsy neurological therapy", "category": "Nervous system diseases"},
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
        query = "blood pressure heart"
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
        results = self.index.search("heart treatment brain", category="Nervous system diseases", exclude_id="brain-1")
        self.assertEqual([row["id"] for row in results], ["brain-2"])

    def test_no_zero_similarity_results(self):
        self.assertEqual(self.index.search("blood", category="Nervous system diseases"), [])

    def test_invalid_queries_and_parameters(self):
        for query in ("", "   ", "!!!", "xyzzyqwerty"):
            with self.subTest(query=query), self.assertRaises(ValueError):
                self.index.search(query)
        for k in (0, 21, -1, True):
            with self.subTest(k=k), self.assertRaises(ValueError):
                self.index.search("heart", k=k)
        with self.assertRaises(ValueError):
            self.index.search("heart", category="invalid")

    def test_nb_rejects_out_of_vocabulary(self):
        with self.assertRaises(ValueError):
            predict_category(self.bundle, "xyzzyqwerty !!!")

    def test_held_out_terms_do_not_enter_vocabulary(self):
        reference = self.documents[:2]
        held_out = {"id": "test", "title": "Test", "abstract": "nevertrainedtoken heart", "category": "Cardiovascular diseases"}
        index = SearchIndex.build(reference, reference + [held_out])
        self.assertNotIn("nevertrainedtoken", index.vectorizer.vocabulary_)

    def test_combined_service_and_recommendations(self):
        service = SearchService(self.bundle, self.index)
        result = service.search("heart blood pressure")
        self.assertEqual(result["prediction"]["category"], "Cardiovascular diseases")
        self.assertEqual(result["results"][0]["category"], "Cardiovascular diseases")
        similar = service.similar("heart-1")
        self.assertNotIn("heart-1", [row["id"] for row in similar["results"]])
        with self.assertRaises(KeyError):
            service.document("missing")


if __name__ == "__main__":
    unittest.main()
