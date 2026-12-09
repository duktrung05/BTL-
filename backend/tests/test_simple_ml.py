import unittest

from ml.metrics import classification_metrics
from ml.simple_ml import MultinomialNaiveBayes, SparseTextVectorizer


class SimpleMLTests(unittest.TestCase):
    def test_vectorizer_and_naive_bayes(self):
        texts = [
            "trẻ sơ sinh chăm sóc giấc ngủ",
            "mẹ bé trẻ sơ sinh dinh dưỡng",
            "thực phẩm vitamin rau quả chất xơ",
            "rau quả thực phẩm dinh dưỡng vitamin",
        ]
        labels = ["me_va_be", "me_va_be", "dinh-duong", "dinh-duong"]
        vectorizer = SparseTextVectorizer(mode="tfidf", ngram_range=(1, 2), min_df=1)
        vectors = vectorizer.fit_transform(texts)
        classifier = MultinomialNaiveBayes(alpha=0.5).fit(vectors, labels, len(vectorizer.vocabulary_))
        predictions = classifier.predict(vectorizer.transform(["trẻ sơ sinh giấc ngủ", "thực phẩm rau quả"]))
        self.assertEqual(predictions, ["me_va_be", "dinh-duong"])

    def test_metrics(self):
        metrics = classification_metrics(["a", "a", "b", "b"], ["a", "b", "b", "b"], ["a", "b"])
        self.assertEqual(metrics["accuracy"], 0.75)
        self.assertEqual(metrics["confusion_matrix"], [[1, 1], [0, 2]])


if __name__ == "__main__":
    unittest.main()

