import base64
import json
import tempfile
import unittest
from pathlib import Path

from ml.ingestion import UploadedStore, parse_file, split_text
from ml.rag import RAGGenerator
from service import SearchService
from test_retrieval import fixture


class IngestionTests(unittest.TestCase):
    def test_parse_supported_structured_formats(self):
        _, csv_rows = parse_file("knowledge.csv", "title,content\nA,Thông tin y khoa đủ dài để được chấp nhận trong kho dữ liệu mới.\n".encode())
        self.assertEqual(csv_rows[0]["title"], "A")
        payload = [{"title": "B", "text": "Nội dung sức khỏe tiếng Việt đủ dài để lập chỉ mục tìm kiếm."}]
        _, json_rows = parse_file("knowledge.json", json.dumps(payload, ensure_ascii=False).encode())
        self.assertEqual(json_rows[0]["title"], "B")
        with self.assertRaises(ValueError):
            parse_file("bad.exe", b"not supported")

    def test_long_text_is_chunked_with_overlap(self):
        text = ("Đây là một câu kiến thức sức khỏe tương đối dài. " * 100).strip()
        chunks = split_text(text, limit=300, overlap=30)
        self.assertGreater(len(chunks), 2)
        self.assertTrue(all(len(chunk) <= 300 for chunk in chunks))

    def test_persistent_store_round_trip(self):
        documents, bundle, index = fixture()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "uploads.jsonl"
            store = UploadedStore(path)
            result = store.add(
                "note.txt",
                "Thuốc Zorafenib thử nghiệm dùng cho bệnh hiếm QX-19 và cần bác sĩ theo dõi chặt chẽ.".encode(),
                "me_va_be", index.category_names, lambda text: {"category": "me_va_be"},
            )
            self.assertEqual(result["chunks"], 1)
            self.assertEqual(len(UploadedStore(path).documents()), 1)
            self.assertEqual(store.delete(result["upload_id"]), 1)
            self.assertEqual(UploadedStore(path).documents(), [])

    def test_uploaded_vocabulary_is_searchable_and_used_by_rag(self):
        _, bundle, index = fixture()
        service = SearchService(
            bundle, index, upload_store=UploadedStore(),
            rag_generator=RAGGenerator(ollama_model=""),
        )
        encoded = base64.b64encode(
            "Hoạt chất Zorafenib được dùng trong phác đồ thử nghiệm QX-19. Người bệnh cần được bác sĩ chuyên khoa theo dõi.".encode()
        ).decode()
        uploaded = service.import_upload("new.txt", encoded, "me_va_be")
        self.assertEqual(uploaded["uploaded_documents"], 1)
        with self.assertRaises(ValueError):
            service.search("Zorafenib QX-19", mode="knn")
        search = service.search("Zorafenib QX-19", mode="keyword")
        self.assertEqual(search["results"][0]["origin"], "upload")
        answer = service.answer("Zorafenib dùng trong phác đồ nào?", mode="keyword")
        self.assertEqual(answer["citations"][0]["origin"], "upload")
        self.assertIn("QX-19", answer["answer"])
        self.assertNotIn("[2]", answer["answer"])
        deleted = service.delete_upload(uploaded["upload_id"])
        self.assertEqual(deleted["uploaded_documents"], 0)


if __name__ == "__main__":
    unittest.main()
