"""Reject legacy or mixed-language data before training and serving MedFind."""


def require_vietnamese_documents(documents):
    if not documents:
        raise ValueError("Kho tiếng Việt đang trống. Hãy chạy lại run_pipeline.py.")
    for row in documents:
        if row.get("language") != "vi":
            raise ValueError(
                f"Tài liệu {row.get('id', '?')} thiếu nhãn tiếng Việt hoặc thuộc kho cũ. "
                "Hãy chạy lại run_pipeline.py."
            )


def require_vietnamese_model(bundle):
    if bundle.get("metadata", {}).get("language") != "vi":
        raise ValueError("Model không có nhãn tiếng Việt. Hãy chạy lại run_pipeline.py.")
