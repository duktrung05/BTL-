import io
import json
import unittest
from unittest.mock import patch
from urllib.error import URLError

from ml.translation import QueryTranslator, TranslationUnavailable
from service import SearchService
from test_retrieval import fixture


def response(text, **extra):
    return io.BytesIO(json.dumps({"responseStatus": 200, "responseData": {"translatedText": text}, **extra}).encode())


class TranslationTests(unittest.TestCase):
    def setUp(self):
        QueryTranslator.translate.cache_clear()
        self.translator = QueryTranslator()

    def test_english_does_not_contact_provider(self):
        with patch("ml.translation.urlopen") as network:
            result = self.translator.prepare("heart blood pressure")
        network.assert_not_called()
        self.assertFalse(result["translated"])
        self.assertEqual(result["text"], "heart blood pressure")

    def test_vietnamese_uses_correct_pair_and_caches_success(self):
        with patch("ml.translation.urlopen", return_value=response("hypertension treatment")) as network:
            result = self.translator.prepare("điều trị tăng huyết áp")
            self.translator.prepare("điều trị tăng huyết áp")
        self.assertEqual(network.call_count, 1)
        self.assertIn("langpair=vi%7Cen", network.call_args.args[0].full_url)
        self.assertEqual(result["text"], "hypertension treatment")
        self.assertTrue(result["translated"])

    def test_manual_language_and_unaccented_hint(self):
        with patch("ml.translation.urlopen", side_effect=lambda *a, **k: response("heart treatment")) as network:
            self.assertTrue(self.translator.prepare("dieu tri benh tim")["translated"])
            self.assertTrue(self.translator.prepare("tim", "vi")["translated"])
            self.assertFalse(self.translator.prepare("café heart", "en")["translated"])
        self.assertEqual(network.call_count, 2)

    def test_byte_limit_and_language_validation_before_network(self):
        with patch("ml.translation.urlopen") as network:
            for text, lang in (("đ" * 251, "vi"), ("heart", "fr"), (" ", "auto")):
                with self.subTest(lang=lang), self.assertRaises(ValueError):
                    self.translator.prepare(text, lang)
        network.assert_not_called()

    def test_failures_do_not_fall_back_to_vietnamese_tokens(self):
        with patch("ml.translation.urlopen", side_effect=URLError("offline")):
            with self.assertRaises(TranslationUnavailable):
                self.translator.prepare("điều trị bệnh tim")
        for payload in ({"responseStatus": 403, "quotaFinished": True}, {"responseStatus": 200, "responseData": {}}, {"responseStatus": 200, "responseData": {"translatedText": "điều trị bệnh tim"}}):
            with self.subTest(payload=payload), patch("ml.translation.urlopen", return_value=io.BytesIO(json.dumps(payload).encode())), self.assertRaises(TranslationUnavailable):
                QueryTranslator().prepare("điều trị bệnh tim")

    def test_translated_query_feeds_both_nb_and_knn(self):
        _, bundle, index = fixture()
        service = SearchService(bundle, index, self.translator)
        with patch("ml.translation.urlopen", return_value=response("heart blood pressure")):
            result = service.search("điều trị tăng huyết áp")
        self.assertEqual(result["query"], "điều trị tăng huyết áp")
        self.assertEqual(result["search_query"], "heart blood pressure")
        self.assertEqual(result["prediction"]["category"], "Cardiovascular diseases")
        self.assertEqual(result["results"][0]["category"], "Cardiovascular diseases")

    def test_html_entities_decoded_without_markup_interpretation(self):
        with patch("ml.translation.urlopen", return_value=response("heart &amp; blood pressure")):
            self.assertEqual(self.translator.prepare("tim và huyết áp")["text"], "heart & blood pressure")

    def test_reported_stomach_pain_query_uses_local_search_terms(self):
        with patch("ml.translation.urlopen", side_effect=AssertionError("must work offline")):
            for query in ("tôi bị đau bụng", "Đau bụng!", "  TÔI  BỊ ĐAU BỤNG. ", "toi bi dau bung"):
                with self.subTest(query=query):
                    result = self.translator.prepare(query)
                    self.assertEqual(result["original"], query)
                    self.assertEqual(result["text"], "abdominal pain")
                    self.assertEqual(result["engine"], "Medical glossary vi-en")

    def test_common_symptoms_use_local_terms_without_guessing_disease(self):
        cases = {"đau đầu": "headache", "tôi bị đau ngực": "chest pain", "khó thở": "shortness of breath", "tiêu chảy": "diarrhea", "buồn nôn": "nausea"}
        with patch("ml.translation.urlopen") as network:
            for query, expected in cases.items():
                self.assertEqual(self.translator.prepare(query)["text"], expected)
        network.assert_not_called()

    def test_modifiers_negation_and_combinations_are_not_dropped(self):
        cases = {
            "tôi không bị đau bụng": "I do not have abdominal pain",
            "tôi bị đau bụng bên phải ba ngày": "I have right-sided abdominal pain for three days",
            "đau bụng và buồn nôn": "abdominal pain and nausea",
        }
        for query, expected in cases.items():
            with self.subTest(query=query), patch("ml.translation.urlopen", return_value=response(expected)) as network:
                result = self.translator.prepare(query)
            network.assert_called_once()
            self.assertEqual(result["text"], expected)
            self.assertEqual(result["engine"], "MyMemory vi-en")

    def test_polluted_provider_entry_is_rejected_and_not_cached(self):
        # Direct translate also checks the exact incident, bypassing local terms.
        for _ in range(2):
            with patch("ml.translation.urlopen", return_value=response("I'm studying")) as network:
                with self.assertRaises(TranslationUnavailable):
                    self.translator.translate("tôi bị đau bụng")
            network.assert_called_once()

    def test_provider_alternative_must_preserve_entire_source_and_all_known_symptoms(self):
        query = "tôi bị đau bụng và buồn nôn"
        matches = [
            {"segment": "đau bụng", "translation": "abdominal pain and nausea", "source": "vi-VN", "target": "en-US"},
            {"segment": query, "translation": "abdominal pain", "source": "vi-VN", "target": "en-US"},
            {"segment": query, "translation": "abdominal pain and nausea", "source": "en-US", "target": "vi-VN"},
            {"segment": query + ".", "translation": "I have abdominal pain and nausea.", "source": "vi-VN", "target": "en-US"},
        ]
        with patch("ml.translation.urlopen", return_value=response("I'm studying", matches=matches)):
            result = self.translator.prepare(query)
        self.assertEqual(result["text"], "I have abdominal pain and nausea.")

    def test_missing_symptom_never_reaches_retrieval_or_classification(self):
        _, bundle, index = fixture()
        service = SearchService(bundle, index, self.translator)
        with patch("ml.translation.urlopen", return_value=response("I'm studying")), patch.object(index, "search") as search, patch("service.predict_category") as predict:
            with self.assertRaises(TranslationUnavailable):
                service.search("tôi bị đau bụng ba ngày")
        search.assert_not_called()
        predict.assert_not_called()

    def test_manual_english_bypasses_local_glossary_too(self):
        with patch("ml.translation.urlopen") as network:
            result = self.translator.prepare("đau bụng", "en")
        self.assertEqual(result["text"], "đau bụng")
        self.assertFalse(result["translated"])
        network.assert_not_called()


if __name__ == "__main__":
    unittest.main()
