import json
import base64
import io
import threading
import unittest
from unittest.mock import Mock, patch
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

from server import main, make_handler
from service import SearchService
from test_retrieval import fixture


class ServerStartupTests(unittest.TestCase):
    def test_redirected_windows_logs_support_vietnamese(self):
        output = io.BytesIO()
        errors = io.BytesIO()
        with io.TextIOWrapper(output, encoding="cp1252") as stdout, io.TextIOWrapper(errors, encoding="cp1252") as stderr:
            service = Mock()
            service.metadata.return_value = {"documents": 7000}
            http_server = Mock()
            http_server.__enter__ = Mock(return_value=http_server)
            http_server.__exit__ = Mock(return_value=False)
            http_server.serve_forever.side_effect = KeyboardInterrupt
            with patch("sys.stdout", stdout), patch("sys.stderr", stderr), patch("sys.argv", ["server", "--port", "0"]), patch("server.SearchService", return_value=service), patch("server.ThreadingHTTPServer", return_value=http_server):
                main()
                print("Lỗi truy vấn tiếng Việt", file=stderr, flush=True)
            self.assertIn("7000 đoạn tiếng Việt", output.getvalue().decode("utf-8"))
            self.assertIn("Lỗi truy vấn tiếng Việt", errors.getvalue().decode("utf-8"))
            http_server.serve_forever.assert_called_once()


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

    def post(self, path, payload):
        from urllib.request import Request
        request = Request(
            self.url + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            return response.status, response.read(), response.headers

    def test_static_and_metadata(self):
        status, body, headers = self.read("/")
        self.assertEqual(status, 200)
        self.assertIn(b"MedFind", body)
        self.assertIn("text/html", headers["Content-Type"])
        for path in ("/app.js", "/style.css", "/api/health", "/api/meta"):
            self.assertEqual(self.read(path)[0], 200)

    def test_search_detail_and_similar(self):
        _, body, _ = self.read("/api/search?" + urlencode({"q": "trẻ sơ sinh", "k": 5}))
        data = json.loads(body)
        self.assertEqual(data["prediction"]["category"], "me_va_be")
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

    def test_native_query_normalization_and_language_validation(self):
        query = "  trẻ sơ sinh  "
        data = json.loads(self.read("/api/search?" + urlencode({"q": query, "lang": "vi"}))[1])
        self.assertEqual(data["query"], query)
        self.assertEqual(data["search_query"], query.strip())
        for language in ("en", "fr"):
            with self.subTest(language=language), self.assertRaises(HTTPError) as context:
                self.read("/api/search?" + urlencode({"q": query, "lang": language}))
            self.assertEqual(context.exception.code, 400)
            context.exception.close()

    def test_unavailable_semantic_returns_structured_error(self):
        with self.assertRaises(HTTPError) as context:
            self.read("/api/search?" + urlencode({"q": "trẻ sơ sinh", "mode": "semantic"}))
        self.assertEqual(context.exception.code, 503)
        self.assertIn("error", json.loads(context.exception.read()))
        context.exception.close()

    def test_rag_answer_endpoint(self):
        status, body, _ = self.post("/api/answer", {
            "q": "chăm sóc trẻ sơ sinh", "k": 2,
            "mode": "keyword", "generator": "extractive",
        })
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["generator"]["used"], "extractive")
        # k is a maximum: topic filtering may return fewer grounded sources.
        self.assertGreater(len(data["citations"]), 0)
        self.assertLessEqual(len(data["citations"]), 2)
        self.assertTrue(all(source['id'] in {'baby-1', 'baby-2'} for source in data['citations']))
        self.assertIn("[1]", data["answer"])
        self.assertEqual(data["retrieval"]["count"], len(data['citations']))

    def test_rag_rejects_bad_json_and_unknown_generator(self):
        from urllib.request import Request
        request = Request(self.url + "/api/answer", data=b"not-json", method="POST")
        with self.assertRaises(HTTPError) as context:
            urlopen(request, timeout=5)
        self.assertEqual(context.exception.code, 400)
        context.exception.close()
        with self.assertRaises(HTTPError) as context:
            self.post("/api/answer", {"q": "trẻ sơ sinh", "mode": "keyword", "generator": "bad"})
        self.assertEqual(context.exception.code, 400)
        context.exception.close()

    def test_upload_search_rag_and_delete(self):
        content = "Dược chất Veloramin được nghiên cứu cho hội chứng hiếm ZX-42. Chỉ sử dụng khi có bác sĩ theo dõi."
        status, body, _ = self.post("/api/uploads", {
            "filename": "private-note.txt",
            "content_base64": base64.b64encode(content.encode()).decode(),
            "category": "me_va_be",
        })
        self.assertEqual(status, 201)
        uploaded = json.loads(body)
        listing = json.loads(self.read("/api/uploads")[1])
        self.assertEqual(listing["uploaded_documents"], 1)
        search = json.loads(self.read("/api/search?" + urlencode({"q": "Veloramin ZX-42", "mode": "keyword"}))[1])
        self.assertEqual(search["results"][0]["origin"], "upload")
        _, rag_body, _ = self.post("/api/answer", {
            "q": "Veloramin dùng cho hội chứng nào?", "mode": "keyword", "generator": "extractive",
        })
        self.assertEqual(json.loads(rag_body)["citations"][0]["origin"], "upload")
        from urllib.request import Request
        request = Request(self.url + "/api/uploads/" + uploaded["upload_id"], method="DELETE")
        with urlopen(request, timeout=5) as response:
            deleted = json.load(response)
        self.assertEqual(deleted["uploaded_documents"], 0)


if __name__ == "__main__":
    unittest.main()
