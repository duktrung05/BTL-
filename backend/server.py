"""One local Python server for the search API and static frontend."""

import argparse
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from service import SearchService, SearchModeUnavailable
from ml.translation import TranslationUnavailable


FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


def make_handler(service):
    class Handler(BaseHTTPRequestHandler):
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

        def do_GET(self):
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            params = parse_qs(parsed.query, keep_blank_values=True)

            def arg(name, default=""):
                return params.get(name, [default])[0]

            try:
                if path == "/api/health":
                    return self.send_json(200, {"status": "ok", "application": "medfind", "documents": len(service.index.documents)})
                if path == "/api/meta":
                    return self.send_json(200, service.metadata())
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
            except (TranslationUnavailable, SearchModeUnavailable) as exc:
                self.send_json(503, {"error": str(exc)})
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
            except KeyError:
                self.send_json(404, {"error": "Không tìm thấy tài liệu."})
            except Exception as exc:
                self.log_error("Unexpected error: %s", exc)
                self.send_json(500, {"error": "Có lỗi xử lý. Vui lòng thử lại."})

        def log_message(self, format, *args):
            # Keep the terminal useful while browsing.
            if len(args) < 2 or str(args[1]) not in {"200", "304"}:
                super().log_message(format, *args)

    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    try:
        service = SearchService()
    except FileNotFoundError:
        parser.exit(1, "Chua co model/chi muc. Chay run_pipeline.py tu thu muc goc du an truoc.\n")
    with ThreadingHTTPServer((args.host, args.port), make_handler(service)) as server:
        print(f"Medical Abstracts: http://{args.host}:{args.port} ({len(service.index.documents)} abstracts)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
