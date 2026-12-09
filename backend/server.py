"""One local Python server for the search API and static frontend."""

import argparse
import json
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from service import SearchService, SearchModeUnavailable
from ml.rag import GenerationUnavailable


FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


def make_handler(service):
    class Handler(BaseHTTPRequestHandler):
        MAX_JSON_BYTES = 50_000
        MAX_UPLOAD_JSON_BYTES = 7_000_000

        def send_content(self, status, content, content_type):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)

        def send_json(self, status, payload):
            self.send_content(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def read_json(self, limit):
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError as exc:
                raise ValueError("Content-Length không hợp lệ.") from exc
            if not 0 < length <= limit:
                raise ValueError(f"JSON body phải từ 1 đến {limit:,} byte.")
            try:
                payload = json.loads(self.rfile.read(length))
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                raise ValueError("JSON body không hợp lệ.") from exc
            if not isinstance(payload, dict):
                raise ValueError("JSON body phải là một object.")
            return payload

        def do_GET(self):
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            params = parse_qs(parsed.query, keep_blank_values=True)

            def arg(name, default=""):
                return params.get(name, [default])[0]

            try:
                if path == "/api/health":
                    return self.send_json(200, {"status": "ok", "application": "medfind", "documents": service.metadata()["documents"]})
                if path == "/api/meta":
                    return self.send_json(200, service.metadata())
                if path == "/api/uploads":
                    return self.send_json(200, service.list_uploads())
                if path == "/api/search":
                    payload = service.search(arg("q"), k=int(arg("k", "5")), category=arg("category") or None,
                                             language=arg("lang", "auto"), mode=arg("mode", "keyword"))
                    return self.send_json(200, payload)
                if path == "/api/similar":
                    return self.send_json(200, service.similar(arg("id"), k=int(arg("k", "5")), mode=arg("mode", "keyword")))
                if path.startswith("/api/documents/"):
                    return self.send_json(200, service.document(path.removeprefix("/api/documents/")))
                static = {"/": "index.html", "/index.html": "index.html", "/app.js": "app.js", "/style.css": "style.css"}
                if path not in static:
                    return self.send_json(404, {"error": "Không tìm thấy đường dẫn."})
                target = FRONTEND / static[path]
                content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
                return self.send_content(200, target.read_bytes(), content_type + "; charset=utf-8")
            except SearchModeUnavailable as exc:
                self.send_json(503, {"error": str(exc)})
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
            except KeyError:
                self.send_json(404, {"error": "Không tìm thấy tài liệu."})
            except Exception as exc:
                self.log_error("Unexpected error: %s", exc)
                self.send_json(500, {"error": "Có lỗi xử lý. Vui lòng thử lại."})

        def do_POST(self):
            path = unquote(urlparse(self.path).path)
            try:
                if path == "/api/uploads":
                    payload = self.read_json(self.MAX_UPLOAD_JSON_BYTES)
                    return self.send_json(201, service.import_upload(
                        payload.get("filename"), payload.get("content_base64"), payload.get("category") or None,
                    ))
                if path != "/api/answer":
                    return self.send_json(404, {"error": "Không tìm thấy đường dẫn."})
                payload = self.read_json(self.MAX_JSON_BYTES)
                result = service.answer(
                    payload.get("q"),
                    k=payload.get("k", 5),
                    category=payload.get("category") or None,
                    language=payload.get("lang", "vi"),
                    mode=payload.get("mode") or None,
                    generator=payload.get("generator", "auto"),
                )
                return self.send_json(200, result)
            except (SearchModeUnavailable, GenerationUnavailable) as exc:
                self.send_json(503, {"error": str(exc)})
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
            except Exception as exc:
                self.log_error("Unexpected error: %s", exc)
                self.send_json(500, {"error": "Có lỗi xử lý. Vui lòng thử lại."})

        def do_DELETE(self):
            path = unquote(urlparse(self.path).path)
            try:
                prefix = "/api/uploads/"
                if not path.startswith(prefix):
                    return self.send_json(404, {"error": "Không tìm thấy đường dẫn."})
                return self.send_json(200, service.delete_upload(path.removeprefix(prefix)))
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
            except KeyError:
                self.send_json(404, {"error": "Không tìm thấy lượt upload."})
            except Exception as exc:
                self.log_error("Unexpected error: %s", exc)
                self.send_json(500, {"error": "Có lỗi xử lý. Vui lòng thử lại."})

        def log_message(self, format, *args):
            # Keep the terminal useful while browsing.
            if len(args) < 2 or str(args[1]) not in {"200", "304"}:
                super().log_message(format, *args)

    return Handler


def main():
    # Redirected output on Windows can default to cp1252, which cannot encode
    # Vietnamese startup messages or request logs.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    try:
        service = SearchService()
    except (FileNotFoundError, ValueError) as exc:
        parser.exit(1, f"Không nạp được model/chỉ mục: {exc}. Chạy run_pipeline.py từ thư mục gốc.\n")
    with ThreadingHTTPServer((args.host, args.port), make_handler(service)) as server:
        print(f"MedFind: http://{args.host}:{args.port} ({service.metadata()['documents']} đoạn tiếng Việt)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
