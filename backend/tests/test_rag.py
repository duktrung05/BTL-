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

    def test_weak_overlap_rejected_before_ollama(self):
        generator = RAGGenerator(ollama_model="test", opener=lambda *a, **kw: self.fail("LLM called"))
        for question, passage in [
            ("Cách cài trình biên dịch Rust trên Ubuntu?", "Niềng răng mắc cài trong suốt."),
            ("Thủ đô của sao Hỏa là thành phố nào?", "Bệnh viện ở thủ đô có cơ sở tại thành phố."),
            ("Khi nào đi khám thai lần đầu?", "Khám thai lần đầu giúp đánh giá nguy cơ."),
            ("Chi phí điều trị tăng huyết áp bao nhiêu tiền?", "Điều trị tăng huyết áp cần theo dõi."),
            ("Trẻ sơ sinh bị sốt cần làm gì?", "Người lớn bị sốt cần nghỉ ngơi."),
            ("Hồ sơ bệnh nhân ZQX-88771", "Hồ sơ bệnh nhân ZQX-88772 được lưu tại đây."),
            ("Huyết áp cao", "Huyết áp thấp cần được theo dõi."),
        ]:
            with self.subTest(question=question):
                result = generator.generate(question, [{"number": 1, "excerpt": passage}])
                self.assertEqual(result.used, "none")
                self.assertNotIn("[1]", result.text)

    def test_unknown_query_returns_abstention_without_search_error(self):
        response = self.service.answer("xyzzyqwerty", mode="keyword")
        self.assertTrue(response["abstained"])
        self.assertEqual(response["citations"], [])
        self.assertEqual(response["retrieval"]["count"], 0)

    def test_source_numbers_and_exact_spans_survive_filtering(self):
        evidence = [{"number": 1, "excerpt": "Hướng dẫn sử dụng thực phẩm."},
                    {"number": 3, "excerpt": "Nội dung khác. Chăm sóc trước sinh từ giai đoạn đầu thai kỳ."}]
        result = RAGGenerator(ollama_model="").generate("Lúc nào đi khám thai lần đầu?", evidence)
        self.assertIn("[3]", result.text)
        self.assertNotIn("[1]", result.text)
        self.assertIn(result.passages[0]["excerpt"], evidence[1]["excerpt"])

    def test_citations_point_to_source_substrings(self):
        result = self.service.answer("chăm sóc trẻ sơ sinh", mode="keyword")
        self.assertFalse(result["abstained"])
        self.assertEqual(result["cited_numbers"], [1])
        for item in result["citations"]:
            if item["number"] in result["cited_numbers"]:
                self.assertIn(item["passage"], self.documents[item["id"]]["abstract"])
                self.assertIn(item["passage"], result["answer"])
            else:
                self.assertNotIn("passage", item)

    def test_invalid_generator_and_source_count(self):
        with self.assertRaises(ValueError):
            self.service.answer("trẻ sơ sinh", k=0)
        with self.assertRaises(ValueError):
            self.service.answer("trẻ sơ sinh", generator="unknown")


if __name__ == "__main__":
    unittest.main()
