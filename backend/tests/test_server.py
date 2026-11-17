import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen
from unittest.mock import patch
import io

from server import make_handler
from service import SearchService
from ml.translation import TranslationUnavailable
from test_retrieval import fixture


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, bundle, index = fixture()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(SearchService(bundle, index)))
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def read(self, path):
        with urlopen(self.url + path, timeout=5) as response:
            return response.status, response.read(), response.headers

    def test_static_and_metadata(self):
        status, body, headers = self.read("/")
        self.assertEqual(status, 200)
        self.assertIn(b"MedFind", body)
        self.assertIn("text/html", headers["Content-Type"])
        for path in ("/app.js", "/style.css", "/api/health", "/api/meta"):
            self.assertEqual(self.read(path)[0], 200)

    def test_search_detail_and_similar(self):
        _, body, _ = self.read("/api/search?" + urlencode({"q": "heart blood pressure", "k": 5}))
        data = json.loads(body)
        self.assertEqual(data["prediction"]["category"], "Cardiovascular diseases")
        doc_id = data["results"][0]["id"]
        self.assertIn("abstract", json.loads(self.read("/api/documents/" + doc_id)[1]))
        similar = json.loads(self.read("/api/similar?id=" + doc_id)[1])
        self.assertNotIn(doc_id, [row["id"] for row in similar["results"]])

    def test_errors_are_structured(self):
        for path, code in (("/api/search?q=", 400), ("/api/search?q=xyzzyqwerty", 400), ("/api/search?q=heart&k=bad", 400), ("/api/search?q=heart&category=bad", 400), ("/api/documents/missing", 404), ("/../backend/artifacts/naive_bayes_model.pkl", 404)):
            with self.subTest(path=path), self.assertRaises(HTTPError) as context:
                self.read(path)
            self.assertEqual(context.exception.code, code)
            self.assertIn("error", json.loads(context.exception.read()))

    def test_vietnamese_search_and_provider_failure(self):
        # Use a fresh phrase so cached responses cannot mask provider failures.
        with patch("ml.translation.QueryTranslator.translate", return_value="heart blood pressure"):
            data = json.loads(self.read("/api/search?" + urlencode({"q": "tìm tài liệu về huyết áp", "lang": "vi"}))[1])
        self.assertTrue(data["translation"]["translated"])
        self.assertEqual(data["search_query"], "heart blood pressure")
        with patch("ml.translation.QueryTranslator.translate", side_effect=TranslationUnavailable("Dịch vụ chưa sẵn sàng")), self.assertRaises(HTTPError) as context:
            self.read("/api/search?" + urlencode({"q": "tìm tài liệu về bệnh tim", "lang": "vi"}))
        self.assertEqual(context.exception.code, 503)

    def test_bad_symptom_translation_is_http_error_instead_of_results(self):
        payload = {"responseStatus": 200, "responseData": {"translatedText": "I'm studying"}}
        with patch("ml.translation.urlopen", return_value=io.BytesIO(json.dumps(payload).encode())), self.assertRaises(HTTPError) as context:
            self.read("/api/search?" + urlencode({"q": "tôi bị đau bụng hôm nay", "lang": "vi"}))
        self.assertEqual(context.exception.code, 503)
        data = json.loads(context.exception.read())
        self.assertIn("thuật ngữ triệu chứng", data["error"])
        self.assertNotIn("results", data)


if __name__ == "__main__":
    unittest.main()
