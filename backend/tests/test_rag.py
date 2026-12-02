import io
import json
import unittest
from urllib.error import URLError

from ml.rag import GenerationUnavailable, RAGGenerator, build_evidence, extractive_answer
from service import SearchService
from test_retrieval import fixture


class RAGTests(unittest.TestCase):
    def setUp(self):
        documents, bundle, index = fixture()
        self.documents = {row["id"]: row for row in documents}
        self.index = index
        self.service = SearchService(bundle, index, rag_generator=RAGGenerator(ollama_model=""))
        self.results = index.search("trẻ sơ sinh", k=3)
        self.evidence = build_evidence(self.results, self.documents, index.category_names)

    def test_extractive_answer_is_grounded_and_cited(self):
        answer = extractive_answer("chăm sóc trẻ sơ sinh", self.evidence)
        self.assertIn("[1]", answer)
        self.assertIn("trẻ", answer)
        self.assertNotIn("[4]", answer)

    def test_service_answer_includes_retrieval_and_sources(self):
        response = self.service.answer("trẻ sơ sinh", k=2, mode="keyword")
        self.assertEqual(response["generator"]["used"], "extractive")
        self.assertEqual(response["retrieval"]["count"], 2)
        self.assertEqual([row["number"] for row in response["citations"]], [1, 2])
        self.assertTrue(all(row["id"] in self.documents for row in response["citations"]))
        self.assertIn("không thay thế", response["disclaimer"])

    def test_ollama_answer_requires_valid_citations(self):
        payload = {"message": {"content": "Trẻ cần được chăm sóc phù hợp [1]."}}

        def opener(request, timeout):
            self.assertEqual(request.method, "POST")
            self.assertEqual(timeout, 90)
            return io.BytesIO(json.dumps(payload).encode())

        generator = RAGGenerator(ollama_model="qwen-test", opener=opener)
        result = generator.generate("trẻ sơ sinh", self.evidence, requested="ollama")
        self.assertEqual(result.used, "ollama")
        self.assertEqual(result.model, "qwen-test")
        self.assertIn("[1]", result.text)

        invalid = RAGGenerator(
            ollama_model="qwen-test",
            opener=lambda *args, **kwargs: io.BytesIO(json.dumps({"message": {"content": "Không có nguồn."}}).encode()),
        )
        with self.assertRaises(GenerationUnavailable):
            invalid.generate("trẻ sơ sinh", self.evidence, requested="ollama")

    def test_auto_falls_back_when_ollama_is_unavailable(self):
        generator = RAGGenerator(
            ollama_model="qwen-test",
            opener=lambda *args, **kwargs: (_ for _ in ()).throw(URLError("offline")),
        )
        result = generator.generate("trẻ sơ sinh", self.evidence, requested="auto")
        self.assertEqual(result.used, "extractive")
        self.assertIn("Ollama", result.fallback_reason)
        self.assertIn("[1]", result.text)

    def test_invalid_generator_and_source_count(self):
        with self.assertRaises(ValueError):
            self.service.answer("trẻ sơ sinh", k=0)
        with self.assertRaises(ValueError):
            self.service.answer("trẻ sơ sinh", generator="unknown")


if __name__ == "__main__":
    unittest.main()
