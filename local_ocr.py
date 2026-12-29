"""Local OCR (phase 23) — local ocr."""


def local_ocr(items):
    """Phase 23 — Local OCR: local ocr."""
    x = list(items or [])
    return {"items": x, "count": len(x), "ready": True}
