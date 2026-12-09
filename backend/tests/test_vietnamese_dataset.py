import io
import json
import unicodedata
import unittest
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from ml.simple_ml import SparseTextVectorizer, MultinomialNaiveBayes
from ml.retrieval import SearchIndex
from ml.query import prepare_query
from scripts.prepare_vietnamese import collect, convert_record, fingerprint, split_and_sample
from service import SearchService
from test_retrieval import fixture


def triplet(title='Chăm sóc sức khỏe gia đình', text=None, category='phong_benh_song_khoe/kien_thuc_y_khoa', section=1):
    return {'anchor': 'Chăm sóc sức khỏe như thế nào?',
            'positive': text or 'Chăm sóc sức khỏe bằng chế độ dinh dưỡng và vận động phù hợp. Cần duy trì giấc ngủ đầy đủ mỗi ngày.',
            'negative': 'Đoạn đối chiếu không được gán nhãn của đoạn positive.',
            'meta': {'title': title, 'category': category, 'article_id': section}}


class VietnameseDatasetTests(unittest.TestCase):
    def test_service_rejects_legacy_and_mixed_indexes(self):
        for language in (None, 'en'):
            rows, bundle, _ = fixture()
            # Put the invalid document last: checking only the first misses mixed data.
            if language is None:
                rows[-1].pop('language')
            else:
                rows[-1]['language'] = language
            index = SearchIndex(bundle['vectorizer'], rows)
            with self.subTest(language=language), self.assertRaises(ValueError):
                SearchService(bundle, index)

    def test_service_rejects_legacy_models(self):
        for metadata in ({}, {'language': 'en'}):
            _, bundle, index = fixture()
            bundle['metadata'] = metadata
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                SearchService(bundle, index)

    def test_training_indexing_and_audit_reject_legacy_data(self):
        from ml import build_search, train_nb
        from scripts import audit_dataset
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'train.jsonl'
            path.write_text(json.dumps({'id': 'old', 'abstract': 'Legacy document'}), encoding='utf-8')
            for loader in (train_nb.load_jsonl, audit_dataset.load_jsonl):
                with self.subTest(loader=loader.__module__), self.assertRaises(ValueError):
                    loader(path)
            with patch.object(build_search, 'DATA', Path(directory)), self.assertRaises(ValueError):
                build_search.load('train')

    def test_unicode_tokens_preserve_accents_and_normalize(self):
        vectorizer = SparseTextVectorizer(min_df=1, ngram_range=(1, 2))
        composed = 'điều trị tăng huyết áp ở trẻ'
        vectorizer.fit([composed, 'dieu tri tang huyet ap'])
        for term in ('điều', 'huyết áp', 'ở'):
            self.assertIn(term, vectorizer.vocabulary_)
        self.assertEqual(vectorizer.transform([composed]), vectorizer.transform([unicodedata.normalize('NFD', composed)]))
        self.assertNotEqual(fingerprint('má'), fingerprint('ma'))

    def test_conversion_preserves_source_and_ignores_negative(self):
        raw = triplet()
        row = convert_record(raw, 17)
        self.assertEqual(row['abstract'], raw['positive'])
        self.assertEqual(row['category'], 'phong_benh_song_khoe')
        self.assertEqual(row['source_row'], 17)
        self.assertNotIn('negative', row)
        self.assertFalse(row['title_is_derived'])
        self.assertEqual(row['source_group'], convert_record(triplet(section=99), 18)['source_group'])

    def test_repeated_triplets_and_shared_passages(self):
        raw = triplet()
        duplicate = {**raw, 'negative': 'Đối chiếu khác'}
        rows, reasons, count = collect(io.StringIO('\n'.join(map(json.dumps, [raw, duplicate]))))
        self.assertEqual(count, 2)
        self.assertEqual(len(rows), 1)
        self.assertEqual(reasons['duplicate_positive'], 1)
        other = triplet(title='Một bài viết khác về sức khỏe')
        rows, reasons, _ = collect(io.StringIO('\n'.join(map(json.dumps, [raw, other]))))
        self.assertEqual(rows, [])
        self.assertEqual(reasons['ambiguous_or_shared_passage'], 1)

    def test_category_alias_keeps_source_path(self):
        row = convert_record(triplet(category="nguoi-cao-tuoi"), 0)
        self.assertEqual(row["category"], "nguoi_cao_tuoi")
        self.assertEqual(row["source_category"], "nguoi-cao-tuoi")
        self.assertEqual(row["category_name"], "Người cao tuổi")

    def test_group_split_never_shares_articles(self):
        rows = []
        for category in ('me_va_be', 'dinh-duong'):
            for article in range(30):
                for section in range(3):
                    raw = triplet(title=f'Bài viết {category} số {article}',
                                  text=f'Nội dung sức khỏe {category} bài {article} phần {section}. ' * 5,
                                  category=category, section=section)
                    rows.append(convert_record(raw, len(rows)))
        selected, _ = split_and_sample(rows, maximum=60)
        self.assertEqual(selected, split_and_sample(rows, maximum=60)[0])
        self.assertEqual(len(selected), 120)
        memberships = defaultdict(set)
        for row in selected:
            memberships[row['source_group']].add(row['split'])
        self.assertTrue(all(len(splits) == 1 for splits in memberships.values()))
        self.assertEqual({row['split'] for row in selected}, {'train', 'validation', 'test'})

    def test_native_query_has_no_network_and_validates_language(self):
        with patch('urllib.request.urlopen', side_effect=AssertionError('Network forbidden')):
            self.assertEqual(prepare_query('  tôi bị đau bụng  '), 'tôi bị đau bụng')
            self.assertEqual(prepare_query('đau bụng ' * 100), ('đau bụng ' * 100).strip())
            for query, language in [('', 'vi'), ('đau bụng', 'en'), ('đau bụng', 'bad'), ('a' * 20001, 'vi')]:
                with self.assertRaises(ValueError):
                    prepare_query(query, language)

    def test_service_uses_native_categories_and_similar(self):
        rows = [
            convert_record(triplet(title='Chăm sóc trẻ sơ sinh', text='trẻ sơ sinh mẹ và bé chăm sóc trẻ sơ sinh. ' * 3, category='me_va_be'), 0),
            convert_record(triplet(title='Dinh dưỡng cho trẻ nhỏ', text='trẻ nhỏ mẹ và bé chăm sóc dinh dưỡng trẻ nhỏ. ' * 3, category='me_va_be'), 1),
            convert_record(triplet(title='Thực phẩm giàu vitamin', text='thực phẩm vitamin dinh dưỡng cân bằng. ' * 3, category='dinh-duong'), 2),
        ]
        vectorizer = SparseTextVectorizer(min_df=1)
        vectors = vectorizer.fit_transform(row['abstract'] for row in rows)
        classifier = MultinomialNaiveBayes().fit(vectors, [row['category'] for row in rows], len(vectorizer.vocabulary_))
        bundle = {'vectorizer': vectorizer, 'classifier': classifier, 'metadata': {'language': 'vi', 'category_names': {r['category']: r['category_name'] for r in rows}}}
        service = SearchService(bundle, SearchIndex(vectorizer, rows))
        with patch('urllib.request.urlopen', side_effect=AssertionError('Network forbidden')):
            result = service.search('chăm sóc trẻ sơ sinh', category='me_va_be')
            self.assertEqual(result['search_query'], 'chăm sóc trẻ sơ sinh')
            self.assertEqual(result['prediction']['category_vi'], 'Mẹ và bé')
            self.assertTrue(all(row['category'] == 'me_va_be' for row in result['results']))
            self.assertNotIn(rows[0]['id'], [row['id'] for row in service.similar(rows[0]['id'])['results']])
        self.assertEqual(service.metadata()['language'], 'vi')
        self.assertEqual(len(service.metadata()['categories']), 2)
        with self.assertRaises(ValueError):
            service.search('trẻ sơ sinh', category='khong_ton_tai')


if __name__ == '__main__':
    unittest.main()
