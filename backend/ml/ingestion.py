"""Parse and persist user-provided documents for the live RAG collection."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import unicodedata
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock


MAX_FILE_BYTES = 5_000_000
MAX_CHUNKS_PER_UPLOAD = 500
CHUNK_CHARS = 1_800
CHUNK_OVERLAP = 180
SUPPORTED_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".jsonl", ".pdf"}
CONTENT_FIELDS = ("content", "text", "abstract", "positive", "body", "noi_dung", "nội_dung")
TITLE_FIELDS = ("title", "name", "tieu_de", "tiêu_đề")
CATEGORY_FIELDS = ("category", "label", "chuyen_muc", "chuyên_mục")


def _key(value):
    return str(value).strip().casefold().replace(" ", "_")


def clean_text(value):
    if not isinstance(value, str):
        return ""
    value = unicodedata.normalize("NFC", value).replace("\x00", "")
    value = re.sub(r"[ \t\f\v]+", " ", value)
    value = re.sub(r" *\n *", "\n", value)
    return re.sub(r"\n{3,}", "\n\n", value).strip()


def split_text(text, limit=CHUNK_CHARS, overlap=CHUNK_OVERLAP):
    text = clean_text(text)
    if len(text) <= limit:
        return [text] if len(text) >= 30 else []
    chunks, start = [], 0
    while start < len(text):
        end = min(start + limit, len(text))
        if end < len(text):
            candidates = [text.rfind(mark, start + limit // 2, end) for mark in ("\n", ". ", "? ", "! ", "; ")]
            boundary = max(candidates)
            if boundary > start:
                end = boundary + 1
        chunk = text[start:end].strip()
        if len(chunk) >= 30:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(start + 1, end - overlap)
    return chunks


def _field(record, candidates):
    normalized = {_key(name): value for name, value in record.items()}
    for candidate in candidates:
        value = normalized.get(_key(candidate))
        if value is not None:
            return value
    return None


def _record(value, fallback_title):
    if isinstance(value, str):
        return {"title": fallback_title, "content": value, "category": None}
    if not isinstance(value, dict):
        return None
    content = _field(value, CONTENT_FIELDS)
    if content is None:
        return None
    return {
        "title": _field(value, TITLE_FIELDS) or fallback_title,
        "content": str(content),
        "category": _field(value, CATEGORY_FIELDS),
    }


def parse_file(filename, content):
    if not isinstance(filename, str):
        raise ValueError("Tên tệp không hợp lệ.")
    filename = Path(filename).name.strip()
    if not filename:
        raise ValueError("Tên tệp không hợp lệ.")
    suffix = Path(filename).suffix.casefold()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError("Chỉ hỗ trợ TXT, Markdown, CSV, JSON, JSONL và PDF.")
    if not content or len(content) > MAX_FILE_BYTES:
        raise ValueError("Tệp phải có dung lượng từ 1 byte đến 5 MB.")
    fallback = Path(filename).stem[:200] or "Tài liệu tải lên"
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise ValueError("Đọc PDF cần cài dependency trong backend/requirements.txt.") from exc
        try:
            reader = PdfReader(io.BytesIO(content))
            records = [
                {"title": f"{fallback} · trang {number}", "content": page.extract_text() or "", "category": None}
                for number, page in enumerate(reader.pages, 1)
            ]
        except Exception as exc:
            raise ValueError("Không đọc được PDF hoặc PDF không chứa lớp văn bản.") from exc
    else:
        try:
            decoded = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Tệp văn bản phải dùng mã hóa UTF-8.") from exc
        if suffix in {".txt", ".md"}:
            records = [{"title": fallback, "content": decoded, "category": None}]
        elif suffix == ".csv":
            reader = csv.DictReader(io.StringIO(decoded))
            records = [item for row in reader if (item := _record(row, fallback))]
        else:
            try:
                if suffix == ".jsonl":
                    values = [json.loads(line) for line in decoded.splitlines() if line.strip()]
                else:
                    values = json.loads(decoded)
                    if isinstance(values, dict):
                        for container in ("documents", "records", "data", "items"):
                            if isinstance(values.get(container), list):
                                values = values[container]
                                break
                    if not isinstance(values, list):
                        values = [values]
            except json.JSONDecodeError as exc:
                raise ValueError("JSON/JSONL không hợp lệ.") from exc
            records = [item for value in values if (item := _record(value, fallback))]
    records = [{**row, "content": clean_text(row["content"]), "title": clean_text(str(row["title"]))[:300]} for row in records]
    records = [row for row in records if len(row["content"]) >= 30]
    if not records:
        raise ValueError("Không tìm thấy nội dung hợp lệ. CSV/JSON cần trường content, text, abstract, positive hoặc body.")
    return filename, records


class UploadedDenseIndex:
    """In-memory MiniLM chunk index rebuilt from the small uploaded collection."""

    def __init__(self, sparse_index, encoder, batch_size=24):
        from ml.semantic import CHUNK_LIMIT, chunk_spans

        self.sparse_index = sparse_index
        self.encoder = encoder
        self.np = encoder.np
        identifiers, spans, texts = [], [], []
        for row in sparse_index.documents.values():
            offsets = encoder.offsets([row["abstract"]])[0]
            for span in chunk_spans(row["abstract"], offsets):
                identifiers.append(row["id"])
                spans.append((span.start, span.end))
                texts.append(row["abstract"][span.start:span.end])
        batches = [encoder.encode(texts[start:start + batch_size], CHUNK_LIMIT)
                   for start in range(0, len(texts), batch_size)]
        self.ids = identifiers
        self.spans = spans
        self.vectors = self.np.concatenate(batches) if batches else self.np.empty((0, 384), dtype=self.np.float32)

    def search(self, text, k=5, category=None, exclude_id=None, *, allowed_ids=None):
        from ml.retrieval import SearchIndex

        SearchIndex.validate(text, k, category, self.sparse_index.category_names)
        query = self.encoder.encode([text])[0]
        return self.rank(query, k, category, exclude_id, allowed_ids=allowed_ids)

    def rank(self, vector, k, category=None, exclude_id=None, *, allowed_ids=None):
        scores = self.vectors @ vector
        order = self.np.argsort(-scores, kind="stable")
        accepted, results = set(), []
        for position in order:
            identifier = self.ids[int(position)]
            row = self.sparse_index.documents[identifier]
            if (identifier in accepted or identifier == exclude_id or (category and row["category"] != category)
                    or (allowed_ids is not None and identifier not in allowed_ids)):
                continue
            start, end = self.spans[int(position)]
            words = re.findall(r'\w+', row['abstract'][start:end])
            if not words or (len(words) < 5 and (start != 0 or end != len(row['abstract']))):
                continue
            score = float(scores[position])
            if score <= 0:
                break
            accepted.add(identifier)
            result = self.sparse_index.summarize(identifier, min(1.0, score))
            result["match"] = {"start": start, "end": end, "text": row["abstract"][start:end]}
            results.append(result)
            if len(results) == k:
                break
        return results


class UploadedStore:
    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self.lock = RLock()
        self._documents = []
        if self.path and self.path.exists():
            try:
                self._documents = [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]
            except (OSError, ValueError, TypeError) as exc:
                raise ValueError("Kho tài liệu upload bị hỏng.") from exc

    def documents(self):
        with self.lock:
            return [dict(row) for row in self._documents]

    def _save(self, documents):
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".part")
        text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in documents)
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(self.path)

    def add(self, filename, content, requested_category, category_names, classify):
        filename, records = parse_file(filename, content)
        if requested_category and requested_category not in category_names:
            raise ValueError("Chuyên mục upload không hợp lệ.")
        name_to_id = {_key(name): identifier for identifier, name in category_names.items()}
        fallback_category = "phong_benh_song_khoe" if "phong_benh_song_khoe" in category_names else sorted(category_names)[0]
        upload_id = "UPL_" + uuid.uuid4().hex
        uploaded_at = datetime.now(timezone.utc).isoformat()
        existing_hashes = {row.get("content_sha256") for row in self._documents}
        additions = []
        for record_number, record in enumerate(records, 1):
            source_category = requested_category or name_to_id.get(_key(record.get("category") or ""))
            if not source_category:
                try:
                    source_category = classify(record["content"])["category"]
                except ValueError:
                    source_category = fallback_category
            chunks = split_text(record["content"])
            for chunk_number, chunk in enumerate(chunks, 1):
                digest = hashlib.sha256(chunk.encode("utf-8")).hexdigest()
                if digest in existing_hashes:
                    continue
                existing_hashes.add(digest)
                suffix = f" · phần {chunk_number}" if len(chunks) > 1 else ""
                additions.append({
                    "id": "UP_" + hashlib.sha256(f"{upload_id}:{record_number}:{chunk_number}".encode()).hexdigest()[:24],
                    "upload_id": upload_id,
                    "filename": filename,
                    "uploaded_at": uploaded_at,
                    "title": (record["title"] + suffix)[:300],
                    "title_is_derived": False,
                    "abstract": chunk,
                    "category": source_category,
                    "category_name": category_names[source_category],
                    "language": "vi",
                    "source": f"Tài liệu tải lên: {filename}",
                    "source_category": category_names[source_category],
                    "origin": "upload",
                    "content_sha256": digest,
                })
        if not additions:
            raise ValueError("Nội dung đã tồn tại trong kho upload hoặc không đủ dài.")
        if len(additions) > MAX_CHUNKS_PER_UPLOAD:
            raise ValueError(f"Một lần upload tối đa {MAX_CHUNKS_PER_UPLOAD} đoạn sau khi chia.")
        with self.lock:
            updated = self._documents + additions
            self._save(updated)
            self._documents = updated
        return {"upload_id": upload_id, "filename": filename, "chunks": len(additions), "uploaded_at": uploaded_at}

    def list(self):
        groups = defaultdict(list)
        with self.lock:
            for row in self._documents:
                groups[row["upload_id"]].append(row)
        return [{
            "upload_id": identifier,
            "filename": rows[0]["filename"],
            "uploaded_at": rows[0]["uploaded_at"],
            "chunks": len(rows),
            "characters": sum(len(row["abstract"]) for row in rows),
        } for identifier, rows in sorted(groups.items(), key=lambda item: item[1][0]["uploaded_at"], reverse=True)]

    def delete(self, upload_id):
        with self.lock:
            kept = [row for row in self._documents if row.get("upload_id") != upload_id]
            deleted = len(self._documents) - len(kept)
            if not deleted:
                raise KeyError(upload_id)
            self._save(kept)
            self._documents = kept
        return deleted
