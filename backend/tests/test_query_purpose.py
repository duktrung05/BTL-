import unittest

from ml.query_purpose import QueryPurposeClassifier
from ml.retrieval import predict_category
from service import SearchService
from test_retrieval import fixture


class QueryPurposeTests(unittest.TestCase):
    def setUp(self):
        self.documents = {
            'a': dict(title='Hen phế quản', abstract='Bệnh hen phế quản là bệnh mạn tính.'),
            'b': dict(title='Tăng huyết áp', abstract='Điều trị tăng huyết áp cần theo dõi.'),
        }
        self.classifier = QueryPurposeClassifier(self.documents)

    def test_medical_beauty_and_ambiguous_queries(self):
        cases = [
            ('Theo MED13-HEN, hen phế quản thường nặng hơn vào lúc nào?', 'medical'),
            ('tăng huyết áp', 'medical'), ('bong gân', 'medical'),
            ('tôi bị đau bụng sau khi ăn', 'medical'), ('thuốc điều trị viêm da', 'medical'),
            ('da nổi mẩn đỏ và ngứa', 'medical'), ('cách chữa mụn', 'medical'),
            ('kem nền cho da dầu', 'beauty'), ('mua son môi', 'beauty'),
            ('chọn kem che khuyết điểm cho da mụn', 'beauty'),
            ('tôi muốn dưỡng trắng da', 'beauty'), ('tạo kiểu tóc', 'beauty'),
            ('chọn kem chống nắng', 'beauty'), ('mua dầu gội', 'beauty'),
            ('chăm sóc da mụn', 'unclear'), ('mụn', 'unclear'), ('rụng tóc', 'unclear'),
            ('dinh dưỡng cho trẻ sơ sinh', 'wellness'), ('thực phẩm giàu vitamin C', 'wellness'),
            ('điều trị viêm da và chọn kem nền', 'mixed'),
            ('tôi bị kích ứng do dùng kem nền', 'medical'),
            ('kem nen cho da dau', 'beauty'), ('mua dau goi', 'beauty'),
            ('kem nen da dau va dau nguc', 'mixed'), ('không rõ câu hỏi', 'unclear'),
        ]
        for query, expected in cases:
            with self.subTest(query=query):
                result = self.classifier.classify(query, {})
                self.assertEqual(result['id'], expected)
                self.assertFalse(result['used_for_filtering'])

    def test_negated_symptom_is_not_positive_medical_intent(self):
        result = self.classifier.classify('không bị ngứa nhưng muốn mua son môi',
                                         {'negated': ['không bị ngứa']})
        self.assertEqual(result['id'], 'beauty')

    def test_new_named_topic_is_learned_from_corpus_context(self):
        classifier = QueryPurposeClassifier({'new': dict(title='Thông tin thử nghiệm',
                     abstract='Bệnh hội chứng Lam Sơn là nội dung giả lập.')})
        self.assertEqual(classifier.classify('hội chứng Lam Sơn', {})['id'], 'medical')

    def test_cached_results_cannot_be_changed_by_callers(self):
        result = self.classifier.classify('đau bụng', {})
        result['medical_signals'].clear()
        self.assertIn('đau', self.classifier.classify('đau bụng', {})['medical_signals'])

    def test_editorial_model_abstains_from_quick_filter_when_uncertain(self):
        _, bundle, _ = fixture()
        class Classifier:
            def predict_proba(self, vectors):
                return [{'me_va_be': .318, 'khoe_dep': .30, 'other': .382} for _ in vectors]
        bundle['classifier'] = Classifier()
        result = predict_category(bundle, 'trẻ')
        self.assertEqual(result['label_type'], 'source_editorial_category')
        self.assertEqual(result['suggestion_status'], 'uncertain')
        self.assertFalse(result['allow_quick_filter'])

    def test_search_keeps_purpose_separate_from_source_category(self):
        _, bundle, index = fixture()
        service = SearchService(bundle, index)
        result = service.search('trẻ sơ sinh')
        self.assertEqual(result['query_purpose']['id'], 'wellness')
        self.assertEqual(result['prediction']['category'], 'me_va_be')
        self.assertIsNone(result['category_filter'])
