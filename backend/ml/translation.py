"""Prepare English search terms, guarding known symptoms against bad TM entries."""

import html
import json
import re
import unicodedata
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


API_URL = "https://api.mymemory.translated.net/get"
VIETNAMESE = re.compile("[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", re.IGNORECASE)
UNACCENTED_HINTS = re.compile(r"\b(dieu tri|huyet ap|ung thu|benh tim|tieu duong|dong kinh|dot quy|viem gan|dau dau|dau bung|dau nguc|kho tho|tieu chay|buon non|toi muon|tim tai lieu)\b")

# Deliberately small vocabulary, not a general translator. Only complete, simple
# symptom queries use local terms; modifiers, negation and combinations go online.
SYMPTOMS = (
    ("dau bung", "abdominal pain", r"\b(?:abdominal (?:pain|cramps?)|stomach\s*ache|stomach pain|belly (?:ache|pain)|pain in (?:the |my )?(?:abdomen|stomach|belly))\b"),
    ("dau dau", "headache", r"\b(?:head\s*ache|head pain|pain in (?:the |my )?head)\b"),
    ("dau nguc", "chest pain", r"\b(?:chest pain|pain in (?:the |my )?chest)\b"),
    ("kho tho", "shortness of breath", r"\b(?:shortness of breath|breathless(?:ness)?|dyspn(?:ea|oea)|(?:difficulty|trouble) breathing|difficult to breathe)\b"),
    ("tieu chay", "diarrhea", r"\bdiarrh(?:ea|oea)\b"),
    ("buon non", "nausea", r"\b(?:nausea|nauseous|feel(?:ing)? sick|feel(?:ing)? like (?:vomiting|throwing up))\b"),
)
SIMPLE_SYMPTOM = re.compile(
    r"(?:(?:toi|minh|em) )?(?:(?:dang )?bi )?(?P<symptom>"
    + "|".join(re.escape(term) for term, _, _ in SYMPTOMS) + r")"
)


def normalized_vietnamese(text):
    text = unicodedata.normalize("NFD", text.casefold()).replace("đ", "d")
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(text.split()).strip(" .!?")


def local_symptom(text):
    match = SIMPLE_SYMPTOM.fullmatch(normalized_vietnamese(text))
    if match:
        return next(english for term, english, _ in SYMPTOMS if term == match["symptom"])
    return None


def keeps_symptoms(source, candidate):
    source = normalized_vietnamese(source)
    return all(
        re.search(english, candidate, re.IGNORECASE)
        for term, _, english in SYMPTOMS
        if re.search(r"\b" + re.escape(term) + r"\b", source)
    )


class TranslationUnavailable(RuntimeError):
    pass


class QueryTranslator:
    ready = True  # Provider configured; reachability and quota are checked on each uncached request.

    def prepare(self, query, language="auto"):
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Hãy nhập chủ đề hoặc nội dung muốn tìm.")
        if len(query) > 20_000:
            raise ValueError("Truy vấn tối đa 20.000 ký tự.")
        if language not in {"auto", "vi", "en"}:
            raise ValueError("Ngôn ngữ phải là auto, vi hoặc en.")
        text = unicodedata.normalize("NFC", query).strip()
        source = language
        if source == "auto":
            source = "vi" if VIETNAMESE.search(text) or UNACCENTED_HINTS.search(text.lower()) else "en"
        local = local_symptom(text) if source == "vi" else None
        translated = (local or self.translate(text)) if source == "vi" else text
        return {
            "original": query, "text": translated, "source_language": source,
            "translated": source == "vi",
            "engine": ("Medical glossary vi-en" if local else "MyMemory vi-en") if source == "vi" else None,
        }

    @lru_cache(maxsize=128)
    def translate(self, text):
        # The provider's documented limit is 500 UTF-8 bytes per segment.
        if len(text.encode("utf-8")) > 500:
            raise ValueError("Truy vấn tiếng Việt quá dài (tối đa 500 byte UTF-8). Hãy rút gọn chủ đề hoặc nhập tiếng Anh.")
        params = urlencode({"q": text, "langpair": "vi|en", "mt": "1"})
        request = Request(API_URL + "?" + params, headers={"User-Agent": "MedFind-Course-Project/1.0"})
        try:
            with urlopen(request, timeout=8) as response:
                payload = json.load(response)
        except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
            raise TranslationUnavailable("Chưa kết nối được dịch vụ dịch. Hãy kiểm tra Internet hoặc nhập truy vấn tiếng Anh.") from exc
        if not isinstance(payload, dict):
            raise TranslationUnavailable("Dịch vụ dịch trả về dữ liệu không hợp lệ. Hãy thử lại hoặc nhập tiếng Anh.")
        if payload.get("quotaFinished") or str(payload.get("responseStatus")) in {"403", "429"}:
            raise TranslationUnavailable("Dịch vụ dịch đang giới hạn lượt dùng. Hãy thử lại sau hoặc nhập truy vấn tiếng Anh.")
        if str(payload.get("responseStatus")) != "200":
            raise TranslationUnavailable("Dịch vụ chưa dịch được truy vấn. Hãy viết lại hoặc nhập tiếng Anh.")
        data = payload.get("responseData")
        value = data.get("translatedText") if isinstance(data, dict) else None
        if not isinstance(value, str) or not value.strip():
            raise TranslationUnavailable("Dịch vụ chưa trả về bản dịch. Hãy thử lại hoặc nhập tiếng Anh.")
        output = html.unescape(value).strip()
        if output.casefold() == text.casefold() and VIETNAMESE.search(text):
            raise TranslationUnavailable("Chưa dịch được nội dung này. Hãy diễn đạt lại hoặc nhập tiếng Anh.")
        if keeps_symptoms(text, output):
            return output
        # A high TM match/quality score is not proof of semantic correctness.
        # Alternatives must refer to the entire input, not a shorter segment.
        matches = payload.get("matches")
        for match in matches if isinstance(matches, list) else []:
            if not isinstance(match, dict) or not isinstance(match.get("segment"), str):
                continue
            if normalized_vietnamese(match["segment"]) != normalized_vietnamese(text):
                continue
            if not str(match.get("source", "")).startswith("vi") or not str(match.get("target", "")).startswith("en"):
                continue
            alternative = match.get("translation")
            if isinstance(alternative, str) and alternative.strip():
                alternative = html.unescape(alternative).strip()
                if keeps_symptoms(text, alternative):
                    return alternative
        raise TranslationUnavailable("Bản dịch không giữ được thuật ngữ triệu chứng trong câu gốc. Hãy sửa truy vấn hoặc nhập tiếng Anh để tìm lại.")
