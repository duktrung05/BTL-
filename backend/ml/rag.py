"""Grounded answer generation over retrieved Vietnamese health passages."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ml.query_intent import ALIASES, PHRASES, analyze_query, concepts, normalized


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
    model: str | None
    fallback_reason: str | None = None
    passages: tuple = ()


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


INSUFFICIENT = "Chưa tìm thấy đủ bằng chứng trong kho tài liệu để trả lời câu hỏi này. Hãy thử nêu rõ chủ đề hoặc bổ sung tài liệu liên quan."
FILLERS = {"tôi", "mình", "bạn", "xin", "hỏi", "muốn", "biết", "cách", "cần", "không", "hay",
           "phải", "làm", "theo", "tài", "liệu", "người", "bệnh", "dùng", "vừa", "đi", "trên", "này"}
# Require an answer cue, not just a mention of the topic or a repeated question.
CUES = {
    "thay đổi lối sống": r"vận động|tập thể dục|ăn uống|chế độ ăn|giảm muối|hạn chế rượu",
    "bổ sung": r"bổ sung|uống|cung cấp",
    "dinh dưỡng": r"ăn|thực phẩm|rau|dinh dưỡng|chế độ ăn",
    "thời điểm": r"giai đoạn đầu|đầu thai kỳ|(?:tuần|tháng) đầu|(?:tuần|tháng) thứ|\d+\s*(?:tuần|tháng|ngày|giờ)|ngay khi|mỗi lần|định kỳ mỗi",
    "lần đầu": r"lần đầu|đầu tiên|giai đoạn đầu|đầu thai kỳ|(?:tháng|tuần) đầu",
    "chi phí": r"\d[\d., ]*\s*(?:đồng|đ|vnd|triệu|nghìn|usd)|miễn phí",
    "nguyên nhân": r"do|gây|nguyên nhân|vì|dẫn đến|khiến|giúp|nguy cơ",
    "điều trị": r"điều trị|chữa|dùng thuốc|sử dụng thuốc|liệu pháp|phác đồ",
    "phòng ngừa": r"phòng ngừa|phòng chống|phòng tránh|ngăn ngừa|giảm nguy cơ|dự phòng",
    "triệu chứng": r"triệu chứng|dấu hiệu|biểu hiện",
    "chăm sóc": r"chăm sóc|xử trí|nên|hãy|cần|khuyến cáo",
    "xét nghiệm": r"xét nghiệm|đo đường huyết",
    "tác dụng phụ": r"tác dụng phụ|không mong muốn|phản ứng phụ",
}


def _content_terms(text):
    canonical = PHRASES.sub(lambda match: ALIASES[match.group()], normalized(text))
    return _terms(canonical) - FILLERS


def _supported_passages(query, evidence):
    """Conservative lexical screen shared by extractive generation and Ollama."""
    intent = analyze_query(query)
    terms = _content_terms(intent.text)
    identifiers = set(re.findall(r"\b[a-z]+-?\d+\b", query.casefold()))
    required = set(intent.topics) | set(intent.audiences)
    if intent.subtype:
        required.update(key for key in concepts(query) if key.startswith("típ "))
    if "thai kỳ" in required and "trẻ em" in required and "mẹ và trẻ" in query.casefold():
        required.remove("trẻ em")
    cues = [CUES[key] for key in intent.purposes if key in CUES]
    if re.search(r"\b(liều|bao nhiêu mg)\b", query.casefold()):
        cues.append(r"\d+(?:[.,]\d+)?\s*(?:mg|g|ml|viên|mcg)")
    if re.search(r"\b(bao lâu một lần|tần suất)\b", query.casefold()):
        cues.append(r"mỗi lần|mỗi (?:tuần|ngày|tháng)|\d+\s*(?:tuần|tháng|ngày|lần)")
    if re.search(r"\b(?:chữa|trị|điều trị) (?:được )?bằng ", query.casefold()):
        remedy = re.split(r"\bbằng ", query.casefold(), maxsplit=1)[1]
        terms_required = _content_terms(remedy)
    else:
        terms_required = set()
    if re.search(r"\b(?:cách làm|cách cài|hướng dẫn cài|công thức làm)\b", query.casefold()) and not required:
        cues.append(r"bước 2|sau đó|tiếp theo")
    if "không có triệu chứng" in query.casefold():
        cues.append(r"không (?:có |gây )?(?:triệu chứng|biểu hiện|dấu hiệu)")
    if not terms or (intent.excluded and not required):
        return []
    candidates = []
    for source in evidence:
        excerpt = source["excerpt"].split("Nguồn:")[0].strip()
        if "who" in terms and "who" not in _terms(source["excerpt"]):
            continue
        # Keep exact spans so a citation can be highlighted in the original document.
        ends = [m.end() for m in SENTENCE_BREAK.finditer(excerpt)] + [len(excerpt)]
        starts = [0] + ends[:-1]
        best = None
        for i, start in enumerate(starts):
            for end in ends[i:i + 3]:
                span = excerpt[start:end].strip()
                if not span or "?" in span or CITATION.search(span):
                    continue
                words = span.casefold()
                if not identifiers.issubset(re.findall(r"\b[a-z]+-?\d+\b", words)):
                    continue
                found = concepts(span)
                if not required <= found or found.intersection(intent.excluded):
                    continue
                if any(not re.search(r"\b(?:" + cue + r")\b", words) for cue in cues):
                    continue
                matched = _content_terms(span)
                if not terms_required <= matched:
                    continue
                overlap = len(terms & matched)
                coverage = overlap / len(terms)
                if not required and coverage < 0.85:
                    continue
                if required and coverage < 0.5:
                    continue
                if "phòng ngừa" in intent.purposes and intent.subtype:
                    if not any(intent.subtype in concepts(part) and re.search(CUES["phòng ngừa"], part.casefold())
                               for part in SENTENCE_BREAK.split(span)):
                        continue
                if "khám thai" in required and "lần đầu" in intent.purposes:
                    timing = r"(?:giai đoạn đầu|đầu thai kỳ|ngay khi|tuần thứ|\d+\s*tuần)"
                    if not any("khám thai" in concepts(part) and re.search(timing, part.casefold())
                               for part in SENTENCE_BREAK.split(span)):
                        continue
                score = (overlap, -len(span))
                if best is None or score > best[0]:
                    best = (score, span)
        if best:
            candidates.append((best[0][0], {**source, "excerpt": best[1]}))
    candidates.sort(key=lambda item: -item[0])
    seen = set()
    selected = []
    for score, source in candidates:
        key = " ".join(source["excerpt"].casefold().split())
        if score == candidates[0][0] and key not in seen:
            selected.append(source)
            seen.add(key)
    return selected[:2]


def _format_passages(passages, sentence_limit=4):
    if not passages:
        return INSUFFICIENT
    lines = ["Các tài liệu được truy xuất cho biết:"]
    lines.extend(f"- {row['excerpt']} [{row['number']}]" for row in passages[:sentence_limit])
    return "\n".join(lines)


def extractive_answer(query, evidence, *, sentence_limit=4):
    return _format_passages(_supported_passages(query, evidence), sentence_limit)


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
        evidence = _supported_passages(query, evidence)
        if not evidence:
            return GeneratedAnswer(INSUFFICIENT, "none", None)
        if requested == "extractive":
            return self._extractive(query, evidence)
        if requested == "ollama":
            return self._ollama(query, evidence)
        if self.ollama_configured:
            try:
                return self._ollama(query, evidence)
            except GenerationUnavailable as exc:
                fallback = self._extractive(query, evidence)
                return GeneratedAnswer(fallback.text, fallback.used, fallback.model, str(exc), fallback.passages)
        return self._extractive(query, evidence)

    def _extractive(self, query, evidence):
        return GeneratedAnswer(_format_passages(evidence), "extractive", "grounded-extractive-v2", passages=tuple(evidence))

    def _ollama(self, query, evidence):
        if not self.ollama_configured:
            raise GenerationUnavailable("Chưa cấu hình MEDFIND_OLLAMA_MODEL.")
        contexts = "\n\n".join(
            f"[{item['number']}] {item['title']}\n{item['excerpt']}" for item in evidence
        )
        system = (
            "Bạn là trợ lý tra cứu y khoa tiếng Việt. Chỉ dùng thông tin trong NGỮ CẢNH. "
            "Mỗi nhận định phải có citation dạng [1], [2]. Không suy đoán chẩn đoán, liều thuốc "
            "hoặc thông tin ngoài ngữ cảnh. Nếu bằng chứng chưa đủ, chỉ trả về CHUA_DU_BANG_CHUNG."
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
        if content.strip() == "CHUA_DU_BANG_CHUNG" or re.search(
                r"^(?:chưa|không) (?:có )?đủ (?:thông tin|bằng chứng)", content.strip(), re.I):
            return GeneratedAnswer(INSUFFICIENT, "none", None)
        cited = {int(value) for value in CITATION.findall(content)}
        valid = {row["number"] for row in evidence}
        if not cited or not cited <= valid:
            raise GenerationUnavailable("Ollama trả về citation thiếu hoặc không hợp lệ.")
        return GeneratedAnswer(content.strip(), "ollama", self.ollama_model, passages=tuple(evidence))
