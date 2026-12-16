import unittest

from ml.query_intent import analyze_query
from ml.rag import RAGGenerator
from ml.retrieval import SearchIndex
from ml.simple_ml import SparseTextVectorizer
from service import SearchService
from test_retrieval import fixture


class QueryIntentTests(unittest.TestCase):
    def test_specific_phrases_take_priority(self):
        self.assertEqual(analyze_query("nhức đầu gối khi chạy").topics, ("đau đầu gối",))
        self.assertEqual(analyze_query("bé bị sốt xuất huyết").topics, ("sốt xuất huyết",))
        self.assertEqual(analyze_query("người lớn tuổi bị khó ngủ").audiences, ("người cao tuổi",))
        self.assertEqual(analyze_query("tác dụng phụ thuốc hạ huyết áp").topics, ("thuốc hạ huyết áp",))

    def test_current_question_over_background_and_negation(self):
        intent = analyze_query("Bố tôi 70 tuổi bị tiểu đường, gần đây hay nhức đầu nhưng không sốt, do đâu?")
        self.assertEqual(intent.topics, ("đau đầu",))
        self.assertEqual(intent.context, ("đái tháo đường",))
        self.assertEqual(intent.audiences, ("người cao tuổi",))
        self.assertEqual(intent.purposes, ("nguyên nhân",))
        self.assertEqual(intent.excluded, ("sốt",))
        self.assertNotIn("sốt", " ".join(intent.variants()))

    def test_prevention_is_not_negation(self):
        intent = analyze_query("Làm sao để không bị tiểu đường tuýp 2?")
        self.assertEqual(intent.topics, ("đái tháo đường",))
        self.assertEqual(intent.subtype, "típ 2")
        self.assertIn("phòng ngừa", intent.purposes)
        self.assertFalse(intent.excluded)
        self.assertEqual(analyze_query("Không bị tiểu đường, chỉ bị mất ngủ").topics, ("giấc ngủ",))
        self.assertEqual(analyze_query("Tôi không ngủ được").topics, ("giấc ngủ",))

    def test_symptoms_do_not_imply_diagnosis(self):
        intent = analyze_query("Khát liên tục và đi tiểu nhiều, vì sao?")
        self.assertEqual(set(intent.topics), {"khát nhiều", "đi tiểu nhiều"})
        self.assertNotIn("đái tháo đường", " ".join(intent.variants()))

    def test_unknown_query_is_not_rewritten(self):
        self.assertEqual(list(analyze_query("QX-19 Zorafenib").variants()), ["QX-19 Zorafenib"])

    def test_rag_uses_audience_and_keeps_original_question(self):
        rows = [
            {"id": "child", "title": "Giúp bé ngủ ngon", "category": "me_va_be",
             "abstract": "Làm thế nào để giúp trẻ nhỏ ngủ ngon hơn mỗi tối?"},
            {"id": "adult", "title": "Giấc ngủ ở người già", "category": "nguoi_cao_tuoi",
             "abstract": "Thông tin về giấc ngủ và tình trạng khó ngủ ở người cao tuổi."},
        ]
        _, bundle, _ = fixture()
        vectorizer = SparseTextVectorizer(min_df=1)
        vectorizer.fit(row["abstract"] for row in rows)
        service = SearchService(bundle, SearchIndex(vectorizer, rows), rag_generator=RAGGenerator(ollama_model=""))
        question = "Làm thế nào để giúp ông bà ngủ ngon hơn mỗi tối?"
        answer = service.answer(question, k=1, mode="keyword")
        self.assertEqual(answer["citations"][0]["id"], "adult")
        self.assertEqual(answer["retrieval"]["search_query"], question)
        self.assertEqual(answer["retrieval"]["query_analysis"]["audiences"], ("người cao tuổi",))
        filtered = service.search(question, category="me_va_be", mode="keyword")
        self.assertEqual([hit["id"] for hit in filtered["results"]], ["child"])
