"""
Встроенные стикеры Together.
"""
import base64
import os
from core.paths import resource_path

# Порядок и подписи стикеров в пикере
STICKER_DEFS = [
    ("cat", "Котик"),
    ("heart", "Сердечко"),
    ("homyak", "Хомяк"),
    ("tyanka", "Тянка"),
    ("krytoi", "Крутой"),
    ("dayn", "Даун"),
    ("shluha", "Шлюха"),
]

# База встроенных стикеров: id -> data URI (WebP / PNG)
STICKERS = {
    "cat": (
        "data:image/webp;base64,"
        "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"
    )
}

_LOADED = False


def _ensure_loaded():
    global _LOADED
    if _LOADED:
        return
    _LOADED = True
    for sid, _label in STICKER_DEFS:
        if sid in STICKERS:
            continue
        p = resource_path("assets", f"{sid}.png")
        if os.path.isfile(p):
            try:
                with open(p, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode("ascii")
                STICKERS[sid] = f"data:image/png;base64,{b64}"
            except Exception:
                pass


def get_sticker(sticker_id):
    _ensure_loaded()
    return STICKERS.get(sticker_id)


def get_all_stickers():
    _ensure_loaded()
    return {sid: STICKERS[sid] for sid, _ in STICKER_DEFS if sid in STICKERS}
