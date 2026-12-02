"""Grounded answer generation over retrieved Vietnamese health passages."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\n+")
WORD = re.compile(r"[^\W\d_][\w'-]*", re.UNICODE)
CITATION = re.compile(r"\[(\d+)]")
STOP_WORDS = {
    "và", "là", "có", "của", "cho", "trong", "một", "những", "các", "được",
    "với", "khi", "để", "về", "từ", "nên", "thì", "bị", "gì", "như", "thế",
    "nào", "bao", "nhiêu", "tại", "sao",
}
DISCLAIMER = "Thông tin chỉ dùng để tham khảo, không thay thế chẩn đoán hoặc tư vấn của nhân viên y tế."


class GenerationUnavailable(RuntimeError):
    """The requested answer generator is not configured or failed safely."""


@dataclass(frozen=True)
class GeneratedAnswer:
    text: str
    used: str
    model: str
    fallback_reason: str | None = None


def _terms(text):
    return {term.casefold() for term in WORD.findall(text) if len(term) > 1 and term.casefold() not in STOP_WORDS}


def build_evidence(results, documents, category_names, *, max_chars=1800):
    evidence = []
    for number, result in enumerate(results, 1):
        document = documents[result["id"]]
        matched = result.get("match", {}).get("text", "").strip()
        context = matched or document["abstract"].strip()
        evidence.append({
            "number": number,
            "id": result["id"],
            "title": document["title"],
            "category": document["category"],
            "category_vi": category_names[document["category"]],
            "excerpt": context[:max_chars],
            "origin": document.get("origin", "dataset"),
            "source": document.get("source"),
            "filename": document.get("filename"),
        })
    return evidence


def extractive_answer(query, evidence, *, sentence_limit=4):
    """Create an auditable offline answer by selecting source sentences."""
    query_terms = _terms(query)
    candidates = []
    seen = set()
    for source in evidence:
        sentences = [part.strip() for part in SENTENCE_BREAK.split(source["excerpt"]) if len(part.strip()) >= 30]
        if not sentences and source["excerpt"].strip():
            sentences = [source["excerpt"].strip()]
        for position, sentence in enumerate(sentences):
            key = " ".join(sentence.casefold().split())
            if key in seen:
                continue
            seen.add(key)
            overlap = len(query_terms & _terms(sentence))
            score = overlap * 10 - position - source["number"] * 0.1
            candidates.append((score, overlap, source["number"], sentence))
    candidates.sort(key=lambda item: (-item[0], item[2], item[3]))
    selected = []
    used_sources = set()
    max_overlap = max((item[1] for item in candidates), default=0)
    for _, overlap, number, sentence in candidates:
        if len(selected) >= sentence_limit:
            break
        if max_overlap and overlap < max_overlap:
            continue
        if number in used_sources and len(used_sources) < min(len(evidence), sentence_limit):
            continue
        selected.append((number, sentence))
        used_sources.add(number)
    if not selected:
        return "Chưa tìm thấy đủ thông tin trong kho dữ liệu để trả lời câu hỏi này."
    lines = ["Các tài liệu được truy xuất cho biết:"]
    lines.extend(f"- {sentence} [{number}]" for number, sentence in selected)
    return "\n".join(lines)


class RAGGenerator:
    def __init__(self, ollama_model=None, ollama_url=None, opener=urlopen):
        self.ollama_model = os.getenv("MEDFIND_OLLAMA_MODEL", "").strip() if ollama_model is None else ollama_model.strip()
        self.ollama_url = (ollama_url or os.getenv("MEDFIND_OLLAMA_URL", "http://127.0.0.1:11434")).rstrip("/")
        self.opener = opener

    @property
    def ollama_configured(self):
        return bool(self.ollama_model)

    def generate(self, query, evidence, requested="auto"):
        if requested not in {"auto", "extractive", "ollama"}:
            raise ValueError("Generator phải là auto, extractive hoặc ollama.")
        if requested == "extractive":
            return self._extractive(query, evidence)
        if requested == "ollama":
            return self._ollama(query, evidence)
        if self.ollama_configured:
            try:
                return self._ollama(query, evidence)
            except GenerationUnavailable as exc:
                fallback = self._extractive(query, evidence)
                return GeneratedAnswer(fallback.text, fallback.used, fallback.model, str(exc))
        return self._extractive(query, evidence)

    def _extractive(self, query, evidence):
        return GeneratedAnswer(extractive_answer(query, evidence), "extractive", "grounded-extractive-v1")

    def _ollama(self, query, evidence):
        if not self.ollama_configured:
            raise GenerationUnavailable("Chưa cấu hình MEDFIND_OLLAMA_MODEL.")
        contexts = "\n\n".join(
            f"[{item['number']}] {item['title']}\n{item['excerpt']}" for item in evidence
        )
        system = (
            "Bạn là trợ lý tra cứu y khoa tiếng Việt. Chỉ dùng thông tin trong NGỮ CẢNH. "
            "Mỗi nhận định phải có citation dạng [1], [2]. Không suy đoán chẩn đoán, liều thuốc "
            "hoặc thông tin ngoài ngữ cảnh. Nếu bằng chứng chưa đủ, nói rõ là chưa đủ thông tin."
        )
        payload = {
            "model": self.ollama_model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": f"CÂU HỎI: {query}\n\nNGỮ CẢNH:\n{contexts}"},
            ],
            "options": {"temperature": 0.1},
        }
        request = Request(
            self.ollama_url + "/api/chat",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "MedFind-RAG/1.0"},
            method="POST",
        )
        try:
            with self.opener(request, timeout=90) as response:
                body = json.load(response)
        except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
            raise GenerationUnavailable("Không gọi được Ollama; đã bảo toàn kết quả truy xuất.") from exc
        content = body.get("message", {}).get("content") if isinstance(body, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise GenerationUnavailable("Ollama không trả về câu trả lời hợp lệ.")
        cited = {int(value) for value in CITATION.findall(content)}
        valid = set(range(1, len(evidence) + 1))
        if not cited or not cited <= valid:
            raise GenerationUnavailable("Ollama trả về citation thiếu hoặc không hợp lệ.")
        return GeneratedAnswer(content.strip(), "ollama", self.ollama_model)
