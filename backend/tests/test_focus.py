import unittest
from types import SimpleNamespace

from ml.focus import FocusRanker
from ml.semantic import DenseIndex


class FocusTests(unittest.TestCase):
    def setUp(self):
        self.rows = {
            'injury': dict(title='Chấn thương trẹo chân', abstract='Ngã dẫn đến bong gân ở chân. Cần đọc hướng dẫn về chấn thương.', category='a'),
            'skin': dict(title='Nứt gót chân', abstract='Da gót chân khô, nứt nẻ, bong tróc.', category='b'),
            'other': dict(title='Động mạch chi dưới', abstract='Đau chân khi đi bộ do vấn đề tuần hoàn.', category='a'),
        }
        self.focus = FocusRanker(self.rows)

    def test_topic_beats_shared_body_part(self):
        ranked = self.focus.rerank('tôi bị ngã bong gân ở chân', [
            {'id': 'other', 'similarity': .8}, {'id': 'skin', 'similarity': .7},
            {'id': 'injury', 'similarity': .5}], 3)
        self.assertEqual(ranked[0]['id'], 'injury')
        self.assertNotIn('skin', [row['id'] for row in ranked])
        self.assertNotIn('other', [row['id'] for row in ranked])

    def test_candidates_obey_scope_and_exclusion(self):
        ids = self.focus.candidates('chân', category='a', exclude_id='injury')
        self.assertEqual(ids, ['other'])

    def test_activity_reorders_only_documents_with_the_requested_topic(self):
        docs = {id_: dict(title=title, abstract=title, category='a') for id_, title in
                [('office', 'Đau lưng do ngồi nhiều'), ('other', 'Đau lưng sau phẫu thuật'),
                 ('skin', 'Chăm sóc da khi ngồi lâu')]}
        ranker = FocusRanker(docs)
        analysis = dict(primary_keys=['dau lung'], context=['khi ngoi lau'], locations=[], intents=[])
        phrases = ranker.context_phrases(analysis)
        scores = ranker.context_support(phrases, ranker.allowed_ids(analysis))
        self.assertEqual(scores, {'office': 1.})
        hits = ranker.rerank('dau lung khi ngoi lau',
                             [{'id': 'other', 'similarity': .9}, {'id': 'office', 'similarity': .4}],
                             2, analysis=analysis, context_scores=scores)
        self.assertEqual(hits[0]['id'], 'office')

    def test_diacritics_and_negation(self):
        self.assertEqual(self.focus.query_terms('tôi bị đau'), ['đau'])
        self.assertIn('không', self.focus.query_terms('không đau'))
        self.assertEqual(self.focus.candidates('bong gan')[0], 'injury')

    def test_accents_distinguish_tendon_from_liver(self):
        docs = {'tendon': dict(title='Bong gân chân', abstract='Chấn thương bong gân ở chân.', category='a'),
                'liver': dict(title='Gan', abstract='Nội dung về bệnh gan.', category='a')}
        ranked = FocusRanker(docs).rerank('bong gân', [{'id': 'liver', 'similarity': .8}, {'id': 'tendon', 'similarity': .5}], 2)
        self.assertEqual(ranked[0]['id'], 'tendon')

    def test_excerpt_is_original_source_slice(self):
        result = self.focus.rerank('bong gân', [{'id': 'injury', 'similarity': .5}], 1)[0]
        match = result['match']
        self.assertEqual(match['text'], self.rows['injury']['abstract'][match['start']:match['end']])

    def test_dense_does_not_accept_punctuation_tail(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest('numpy is optional')
        text = 'Nội dung về chấn thương bong gân ở chân. .'
        index = object.__new__(DenseIndex)
        index.np = np
        index.ids = np.array(['x', 'x'])
        index.spans = np.array([[len(text)-1, len(text)], [0, len(text)-2]])
        index.vectors = np.array([[1., 0.], [.5, .5]])
        index.sparse_index = SimpleNamespace(documents={'x': {'abstract': text, 'category': 'a'}},
                                             summarize=lambda i, score: {'id': i, 'similarity': score})
        result = index.rank(np.array([1., 0.]), 1)
        self.assertEqual(result[0]['similarity'], .5)
        self.assertNotEqual(result[0]['match']['text'], '.')
