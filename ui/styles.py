from core.paths import resource_path

with open(resource_path("ui", "web", "styles.css"), "r", encoding="utf-8") as _f:
    CSS = _f.read()
