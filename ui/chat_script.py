from core.paths import resource_path

with open(resource_path("ui", "web", "chat.js"), "r", encoding="utf-8") as _f:
    JS = _f.read()
