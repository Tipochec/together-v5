from .chat_styles import CSS
from .chat_script import JS
from core.paths import is_test_instance, resource_path

with open(resource_path("ui", "web", "chat.html"), "r", encoding="utf-8") as _f:
    HTML_TEMPLATE = _f.read()


def get_chat_html():
    is_test = is_test_instance()
    test_btn = (
        '<button class="title-btn btn-test-typing" id="btn-test-typing" '
        'onclick="toggleTestTyping()" title="[ТЕСТ] Эмуляция набора текста партнёром (Ctrl+Alt+T)" '
        'style="color:#a29bfe;font-size:13px">⌨️</button>'
    ) if is_test else ""
    return (
        HTML_TEMPLATE
        .replace("__STYLES__", CSS)
        .replace("__SCRIPT__", JS)
        .replace("__TEST_BTN__", test_btn)
        .replace("__IS_TEST__", "true" if is_test else "false")
    )


HTML = get_chat_html()
