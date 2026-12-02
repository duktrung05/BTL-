"""Validate and normalize queries for the Vietnamese corpus, without network I/O."""

import unicodedata


def prepare_query(query, language="auto"):
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Hãy nhập chủ đề hoặc nội dung muốn tìm.")
    if len(query) > 20_000:
        raise ValueError("Truy vấn tối đa 20.000 ký tự.")
    if language not in {"auto", "vi"}:
        raise ValueError("Kho tài liệu tiếng Việt: hãy chọn auto hoặc vi.")
    return unicodedata.normalize("NFC", query).strip()
