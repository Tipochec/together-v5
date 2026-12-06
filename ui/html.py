from .styles import CSS
from .script import JS
from core.version import APP_VERSION
from core.paths import is_test_instance, resource_path

test_tag = (
    '<span style="font-size:10px;font-weight:700;padding:1px 6px;'
    'background:#e5484d;color:#fff;border-radius:4px;margin-left:6px;'
    'vertical-align:middle;display:inline-block;">ТЕСТ</span>'
    if is_test_instance()
    else ""
)

with open(resource_path("ui", "web", "index.html"), "r", encoding="utf-8") as _f:
    _HTML_TEMPLATE = _f.read()

HTML = (
    _HTML_TEMPLATE
    .replace("__STYLES__", CSS)
    .replace("__SCRIPT__", JS)
    .replace("__VERSION__", APP_VERSION)
    .replace("__TEST_TAG__", test_tag)
)
