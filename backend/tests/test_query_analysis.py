import unittest

from ml.query import QueryAnalyzer
from ml.focus import FocusRanker
from ml.retrieval import SearchIndex
from service import SearchService


class QueryAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.docs = {
            'sprain': {'title': 'Bong gân chân', 'abstract': 'Té ngã có thể dẫn đến bong gân ở chân.', 'category': 'a'},
            'vaccine': {'title': 'Giá tiêm vaccine', 'abstract': 'Nội dung lẫn về bong gân cổ tay sau khi ngã.', 'category': 'a'},
            'migraine': {'title': 'Đau đầu và buồn nôn', 'abstract': 'Nội dung về đau đầu kèm buồn nôn.', 'category': 'a'},
            'sinus': {'title': 'Viêm xoang', 'abstract': 'Nội dung về viêm xoang và đau đầu.', 'category': 'a'},
            'nutrition': {'title': 'Thực phẩm giàu vitamin C', 'abstract': 'Kiến thức thực phẩm và vitamin C.', 'category': 'a'},
            'pain': {'title': 'Đau chân khi đi lại', 'abstract': 'Đau chân khi đi lại cần được tìm hiểu nguyên nhân.', 'category': 'a'},
        }
        self.analyzer = QueryAnalyzer(self.docs)

    def test_problem_location_and_accident_are_separate(self):
        result = self.analyzer.analyze('tôi bị ngã bong gân ở chân')
        self.assertEqual(result['primary_keys'], ['bong gân'])
        self.assertEqual(result['locations'], ['chân'])
        self.assertEqual(result['context'], ['ngã'])

    def test_generalizes_to_disease_symptoms_and_nutrition(self):
        for query, expected in [('nguyên nhân viêm xoang', ['viêm xoang']),
                                ('tôi bị đau đầu và buồn nôn', ['đau đầu', 'buồn nôn']),
                                ('thực phẩm giàu vitamin C', ['thực phẩm giàu vitamin c'])]:
            with self.subTest(query=query):
                self.assertEqual(self.analyzer.analyze(query)['primary_keys'], expected)

    def test_unknown_topic_and_long_document_are_preserved(self):
        for query in ['Zorafenib QX-19', 'kiến thức mới chưa có', 'văn bản dài ' * 100]:
            self.assertEqual(self.analyzer.analyze(query)['retrieval_query'], query)

    def test_negation_does_not_become_positive_topic(self):
        result = self.analyzer.analyze('không bị viêm xoang nhưng đau đầu')
        self.assertEqual(result['primary_keys'], ['đau đầu'])
        self.assertIn('không bị viêm xoang', result['negated'])

    def test_unrelated_article_is_rejected_despite_shared_context(self):
        analysis = self.analyzer.analyze('tôi bị ngã bong gân ở chân')
        results = FocusRanker(self.docs).rerank(analysis['retrieval_query'],
                    [{'id': 'vaccine', 'similarity': .9}, {'id': 'sprain', 'similarity': .5}],
                    5, analysis=analysis)
        self.assertEqual([r['id'] for r in results], ['sprain'])

    def test_explicit_alternatives_are_not_a_conjunction(self):
        analysis = self.analyzer.analyze('viêm xoang hoặc đau đầu')
        self.assertEqual(analysis['operator'], 'any')
        self.assertEqual(set(analysis['focus_keys']), {'viêm xoang', 'đau đầu'})

    def test_joined_concerns_remain_peers_even_with_unequal_corpus_frequency(self):
        documents = dict(self.docs)
        for i in range(20):
            documents[str(i)] = dict(title='Đau đầu thường gặp', abstract='Thông tin về đau đầu.', category='a')
        analyzer = QueryAnalyzer(documents)
        for query in ('đau đầu và buồn nôn', 'đau đầu kèm buồn nôn'):
            result = analyzer.analyze(query)
            self.assertEqual(set(result['focus_keys']), {'đau đầu', 'buồn nôn'})
            self.assertEqual(result['key_weights']['đau đầu'], result['key_weights']['buồn nôn'])

    def test_uncertainty_is_not_symptom_negation(self):
        for prefix in ('không biết vì sao', 'không rõ nguyên nhân', 'chưa biết vì sao'):
            result = self.analyzer.analyze(prefix + ' viêm xoang')
            self.assertIn('viêm xoang', result['focus_keys'])
            self.assertEqual(result['negated'], [])

    def test_activity_is_context_instead_of_an_extra_problem(self):
        result = self.analyzer.analyze('đau đầu khi làm việc')
        self.assertEqual(result['focus_keys'], ['đau đầu'])
        self.assertIn('khi làm việc', result['context'])

    def test_new_corpus_topic_is_recognized_without_adding_disease_rules(self):
        query = 'nguyên nhân hội chứng Lam Sơn'
        self.assertEqual(self.analyzer.analyze(query)['primary_keys'], [])
        documents = {**self.docs, 'new': dict(title='Hội chứng Lam Sơn',
                     abstract='Nội dung giả lập để kiểm thử cụm từ mới trong kho.', category='a')}
        self.assertEqual(QueryAnalyzer(documents).analyze(query)['focus_keys'], ['hội chứng lam sơn'])

    def test_explicit_reference_scopes_search_to_the_whole_code(self):
        docs = {**self.docs, 'one': dict(title='Phiếu kiểm thử', abstract='Mã AX7-N2. Thông tin viêm xoang.'),
                'other': dict(title='AX7-N22', abstract='Thông tin khác về viêm xoang.')}
        analyzer, ranker = QueryAnalyzer(docs), FocusRanker(docs)
        result = analyzer.analyze('Theo AX7-N2, nguyên nhân viêm xoang là gì?')
        self.assertEqual(result['source_identifiers'], ['AX7-N2'])
        self.assertEqual(result['focus_keys'], ['viêm xoang'])
        self.assertEqual(ranker.allowed_ids(result), {'one'})
        self.assertEqual(ranker.allowed_ids(analyzer.analyze('tài liệu AX7-XYZ là gì?')), set())
        self.assertNotIn('source_identifiers', analyzer.analyze('triệu chứng COVID-19'))

    def test_question_wording_does_not_become_a_competing_topic(self):
        for query in ('tôi muốn tìm hiểu vì sao viêm xoang', 'hay bị viêm xoang thì làm sao',
                      'viêm xoang có biểu hiện gì'):
            result = self.analyzer.analyze(query)
            self.assertEqual(result['focus_keys'], ['viêm xoang'])
            self.assertEqual(result['operator'], 'all')

    def test_question_roles_keep_two_topics_and_conditions(self):
        documents = {**self.docs,
                     'cold': dict(title='Cảm lạnh và cúm', abstract='Cảm lạnh và cúm khác nhau.', category='a'),
                     'flu': dict(title='Cúm mùa', abstract='Thông tin về bệnh cúm.', category='a'),
                     'sleep': dict(title='Mất ngủ kéo dài', abstract='Mất ngủ kéo dài ảnh hưởng trí nhớ.', category='a'),
                     'beauty': dict(title='Kem nền cho da dầu', abstract='Chọn kem nền phù hợp da dầu.', category='a'),
                     'throat': dict(title='Đau họng', abstract='Đau họng có nhiều nguyên nhân.', category='a'),
                     'asthma': dict(title='Hen phế quản', abstract='Hen phế quản thường nặng về đêm.', category='a')}
        analyzer = QueryAnalyzer(documents)
        comparison = analyzer.analyze('Làm sao phân biệt cảm lạnh và cúm?')
        self.assertEqual(comparison['intent_type'], 'comparison')
        self.assertEqual(comparison['required_topics'], ['cảm lạnh', 'cúm'])
        effect = analyzer.analyze('Mất ngủ kéo dài ảnh hưởng gì đến trí nhớ?')
        self.assertEqual(effect['intent_type'], 'effect')
        self.assertEqual(effect['required_topics'], ['mất ngủ kéo dài', 'trí nhớ'])
        suitability = analyzer.analyze('Chọn kem nền cho da dầu')
        self.assertEqual(suitability['intent_type'], 'suitability')
        self.assertEqual(suitability['required_topics'], ['kem nền'])
        self.assertIn('da dầu', suitability['conditions'])
        negative = analyzer.analyze('Không bị sốt nhưng tôi bị đau họng, nguyên nhân là gì?')
        self.assertEqual(negative['required_topics'], ['đau họng'])
        self.assertIn('không bị sốt', negative['conditions'])
        source = analyzer.analyze('Trong tài liệu AX7-N2, nhãn hồ sơ thử nghiệm là gì?')
        self.assertEqual(source['source_identifiers'], ['AX7-N2'])
        self.assertEqual(source['required_topics'], [])
        timing = analyzer.analyze('hen phế quản thường nặng hơn vào lúc nào?')
        self.assertEqual(timing['intent_type'], 'timing')
        self.assertEqual(timing['required_topics'], ['hen phế quản'])

    def test_accents_distinguish_content_from_question_words(self):
        documents = {**self.docs, 'new': dict(title='Hôi nách', abstract='Nội dung về hôi nách.', category='a')}
        result = QueryAnalyzer(documents).analyze('cho tôi hỏi nguyên nhân hôi nách')
        self.assertEqual(result['focus_keys'], ['hôi nách'])

    def test_chua_negation_is_not_chua_treatment(self):
        negative = self.analyzer.analyze('chưa bị viêm xoang nhưng đau đầu')
        treatment = self.analyzer.analyze('chữa viêm xoang')
        self.assertEqual(negative['focus_keys'], ['đau đầu'])
        self.assertIn('chưa bị viêm xoang', negative['negated'])
        self.assertEqual(treatment['focus_keys'], ['viêm xoang'])
        self.assertIn('chữa', treatment['intents'])

    def test_rewording_symptom_and_problem_does_not_zero_all_modes(self):
        rows = [dict(row, id=identifier, language='vi') for identifier, row in self.docs.items()]
        index = SearchIndex.build(rows, rows)

        class Classifier:
            def predict_proba(self, vectors):
                return [{'a': 1.} for _ in vectors]

        class Dense:
            metadata = {}
            def search(self, text, k=5, category=None, exclude_id=None):
                return [index.summarize(row['id'], .6) for row in rows if row['id'] != exclude_id][:k]

        bundle = dict(vectorizer=index.vectorizer, classifier=Classifier(), metadata={'language': 'vi'})
        service = SearchService(bundle, index, dense_index=Dense())
        for query in ['tôi bị đau chân ngã bong gân', 'ngã bong gân gây đau chân',
                      'tôi bị ngã bong gân ở chân']:
            for mode in ('keyword', 'semantic', 'hybrid'):
                with self.subTest(query=query, mode=mode):
                    response = service.search(query, mode=mode)
                    self.assertGreater(response['count'], 0)
                    self.assertEqual(response['results'][0]['id'], 'sprain')
                    self.assertNotIn('pain', [r['id'] for r in response['results']])
                    self.assertEqual(response['query_analysis']['focus_keys'], ['bong gân'])
