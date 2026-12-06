"""
Статистика времени в приложениях — SQLite.
Фокус-окно → для карточек активности (tracker.py).
Все открытые процессы → для статистики времени.
"""
import sqlite3
import os
import threading
import time
import ctypes
import ctypes.wintypes
from datetime import datetime, date, timedelta
from core.paths import data_path

DB_PATH = data_path("stats.db")
SETTINGS_PATH = data_path("settings.json")

# Общий источник — раньше здесь были свои копии словарей, которые
# расходились с tracker.py. Теперь один источник правды в app_maps.py.
from core.app_maps import APP_NAMES, CATEGORIES

# Процессы которые не считаем (системные, фоновые, невидимые пользователю)
IGNORE_PROCESSES = {
    "explorer.exe", "searchhost.exe", "searchindexer.exe",
    "taskhostw.exe", "sihost.exe", "ctfmon.exe", "rundll32.exe",
    "dllhost.exe", "conhost.exe", "svchost.exe", "lsass.exe",
    "winlogon.exe", "csrss.exe", "wininit.exe", "services.exe",
    "spoolsv.exe", "msiexec.exe", "backgroundtaskhost.exe",
    "runtimebroker.exe", "shellexperiencehost.exe", "startmenuexperiencehost.exe",
    "systemsettings.exe", "fontdrvhost.exe", "dwm.exe", "nvcontainer.exe",
    "pythonw.exe", "python.exe", "together.exe",
    "textinputhost.exe", "lockapp.exe", "applicationframehost.exe",
    "smartscreen.exe", "securityhealthsystray.exe", "nvdisplay.container.exe",
    "widgets.exe", "widgetservice.exe", "useroobebroker.exe",
    "wudfhost.exe", "registry.exe", "memcompression.exe",
    "ngentask.exe", "wmiprvse.exe", "taskmgr.exe", "pt2500csm.exe", "calculatorapp.exe", "nvidia overlay.exe",
}


def _extra_ignore_processes():
    """
    Пользователь может добавить свои процессы для игнора в settings.json:
    "extra_ignore_processes": ["rvrvpnfui.exe", "someghost.exe"]
    Так решается проблема разных авто-стартующих программ на разных ПК
    (например RVRVPNFUI), не трогая код.
    """
    try:
        s = _load_settings_dict()
        extra = s.get("extra_ignore_processes", [])
        return {p.strip().lower() for p in extra if isinstance(p, str) and p.strip()}
    except Exception:
        return set()


import contextlib

@contextlib.contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        try:
            conn.close()
        except Exception:
            pass


def init_db():
    with get_db() as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS app_time (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                date      TEXT NOT NULL,
                app       TEXT NOT NULL,
                category  TEXT NOT NULL,
                seconds   INTEGER DEFAULT 0,
                UNIQUE(date, app)
            )
        """)
        conn.commit()


def _load_settings_dict():
    from core.tracker import load_settings
    return load_settings()


def _save_settings_dict(s):
    from core.tracker import save_settings_dict
    return save_settings_dict(s)


def get_app_customizations():
    """
    settings.json → "app_customizations": {
        "Steam": {"display_name": "Игры", "color": "#ff8800",
                   "category": "gaming", "excluded": false},
        ...
    }
    Ключ — то самое имя приложения, что лежит в колонке app_time.app
    (см. app_maps.APP_NAMES / clean_process_name). Один объект на
    приложение хранит и кастомизацию, и флаг исключения — как и просили:
    одно окно для того и другого.
    """
    try:
        return _load_settings_dict().get("app_customizations", {}) or {}
    except Exception:
        return {}


def save_app_customization(app_name, data):
    """Частично обновляет запись для app_name (не перезатирает поля,
    которых нет в data)."""
    s = _load_settings_dict()
    custom = s.get("app_customizations", {}) or {}
    entry = dict(custom.get(app_name, {}))
    for k, v in data.items():
        if v is not None:
            entry[k] = v
    custom[app_name] = entry
    s["app_customizations"] = custom
    _save_settings_dict(s)


def delete_app_customization(app_name):
    s = _load_settings_dict()
    custom = s.get("app_customizations", {}) or {}
    if app_name in custom:
        del custom[app_name]
        s["app_customizations"] = custom
        _save_settings_dict(s)


def get_excluded_apps():
    """Возвращает список приложений, вручную исключённых из статистики."""
    custom = get_app_customizations()
    out = []
    for app_name, entry in custom.items():
        if isinstance(entry, dict) and entry.get("excluded"):
            out.append({
                "app": app_name,
                "display_name": entry.get("display_name") or app_name,
            })
    out.sort(key=lambda x: x["display_name"].lower())
    return out


def restore_excluded_app(app_name):
    """Снимает флаг excluded с приложения, не трогая остальные настройки."""
    s = _load_settings_dict()
    custom = s.get("app_customizations", {}) or {}
    if app_name in custom and isinstance(custom[app_name], dict):
        custom[app_name]["excluded"] = False
        s["app_customizations"] = custom
        _save_settings_dict(s)
        return True
    return False


def apply_customizations(rows):
    """
    Накладывает пользовательские переименование/цвет/категорию на список
    строк {app, category, seconds} и полностью выбрасывает исключённые
    приложения из выдачи (и из истории, не только "с сегодня") — так
    исключение в статистике одновременно прячет прошлые записи и
    останавливает будущий учёт (см. _get_open_apps ниже).
    """
    custom = get_app_customizations()
    out = []
    for r in rows:
        c = custom.get(r["app"])
        if c and c.get("excluded"):
            continue
        r = dict(r)
        if c:
            if c.get("display_name"):
                r["display_name"] = c["display_name"]
            if c.get("category"):
                r["category"] = c["category"]
            if c.get("color"):
                r["color"] = c["color"]
        out.append(r)
    return out


def _get_exe_path_for_pid(pid_value: int) -> str:
    """Получает полный путь .exe по PID, включая процессы с повышенными правами."""
    kernel32 = ctypes.windll.kernel32
    psapi = ctypes.windll.psapi
    handle = None
    try:
        handle = kernel32.OpenProcess(0x1000, False, pid_value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if handle:
            buf = ctypes.create_unicode_buffer(1024)
            sz = ctypes.wintypes.DWORD(1024)
            if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(sz)):
                if buf.value:
                    return buf.value
            kernel32.CloseHandle(handle)
            handle = None

        handle = kernel32.OpenProcess(0x0400 | 0x0010, False, pid_value)
        if not handle:
            return ""
        buf = ctypes.create_unicode_buffer(1024)
        sz = ctypes.wintypes.DWORD(1024)
        psapi.GetModuleFileNameExW(handle, None, buf, sz)
        return buf.value or ""
    except Exception:
        return ""
    finally:
        if handle:
            try:
                kernel32.CloseHandle(handle)
            except Exception:
                pass


class StatsTracker:
    def __init__(self, tracker):
        self.tracker = tracker  # нужен только для AFK проверки
        self._running = False
        self._pending_lock = threading.Lock()
        self._pending_counts = {}  # (date_str, app_name, category) -> seconds
        self._last_flush = time.time()
        init_db()

    def start(self):
        self._running = True
        while self._running:
            try:
                # Не считаем если AFK
                current = self.tracker.get_current()
                if not current.get("afk", False):
                    apps = self._get_open_apps()
                    if apps:
                        self._accumulate_batch(apps)
            except Exception:
                pass

            if time.time() - self._last_flush >= 10:
                self._flush_pending()
            time.sleep(1)

    def stop(self):
        self._running = False
        self._flush_pending()

    def _accumulate_batch(self, apps):
        today = date.today().isoformat()
        with self._pending_lock:
            for app_name, category in apps.items():
                key = (today, app_name, category)
                self._pending_counts[key] = self._pending_counts.get(key, 0) + 1

    def _flush_pending(self):
        with self._pending_lock:
            if not self._pending_counts:
                self._last_flush = time.time()
                return
            batch = self._pending_counts
            self._pending_counts = {}
            self._last_flush = time.time()

        try:
            with get_db() as conn:
                for (day_str, app_name, category), secs in batch.items():
                    conn.execute("""
                        INSERT INTO app_time (date, app, category, seconds)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(date, app) DO UPDATE SET seconds = seconds + excluded.seconds
                    """, (day_str, app_name, category, secs))
                conn.commit()
        except Exception:
            # Возвращаем в буфер, чтобы не потерять при временной блокировке БД
            with self._pending_lock:
                for k, v in batch.items():
                    self._pending_counts[k] = self._pending_counts.get(k, 0) + v

    def _get_open_apps(self):
        """
        Возвращает множество уникальных приложений которые сейчас открыты.
        Использует EnumWindows чтобы получить все видимые окна.
        """
        found = {}  # app_name → category
        customizations = get_app_customizations()
        ignore_extra = _extra_ignore_processes()
        excluded_apps = {name for name, c in customizations.items()
                          if isinstance(c, dict) and c.get("excluded")}

        user32  = ctypes.windll.user32

        def enum_callback(hwnd, _):
            try:
                # Только видимые окна с заголовком
                if not user32.IsWindowVisible(hwnd):
                    return True
                # Свёрнутые (IsIconic) окна не считаем — например калькулятор,
                # который "закрыли", но UWP-контейнер продолжает висеть свёрнутым
                if user32.IsIconic(hwnd):
                    return True
                length = user32.GetWindowTextLengthW(hwnd)
                if length == 0:
                    return True

                # Окна-призраки: формально видимые, но с нулевым/точечным размером —
                # реально пользователь их не видит и не взаимодействует с ними
                rect = ctypes.wintypes.RECT()
                if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    w = rect.right - rect.left
                    h = rect.bottom - rect.top
                    if w <= 1 or h <= 1:
                        return True

                # Получаем PID
                pid = ctypes.wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))

                full_exe_path = _get_exe_path_for_pid(pid.value)
                proc = os.path.basename(full_exe_path).lower() if full_exe_path else ""
                if not proc or proc in IGNORE_PROCESSES or proc in ignore_extra:
                    return True

                # Маппим на читаемое имя если знаем, иначе берём имя процесса как есть
                app_name = APP_NAMES.get(proc)
                if not app_name:
                    app_name = proc.replace(".exe", "").replace(".EXE", "").capitalize()

                if app_name not in found:
                    if app_name in excluded_apps:
                        return True
                    found[app_name] = self._get_category(app_name, full_exe_path, customizations)

            except Exception:
                pass
            return True

        # EnumWindows принимает callback
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)
        user32.EnumWindows(WNDENUMPROC(enum_callback), 0)

        return found

    def _get_category(self, app_name, exe_path="", customizations=None):
        """
        Категория:
        1. Ручная настройка пользователя (высший приоритет)
        2. Словарь известных приложений (CATEGORIES)
        3. Умная эвристика (пути Steam/Epic/игры + метаданные .exe)
        4. "other" по умолчанию
        """
        if customizations is None:
            customizations = get_app_customizations()
        custom = customizations.get(app_name)
        if isinstance(custom, dict) and custom.get("category"):
            return custom["category"]

        known = CATEGORIES.get(app_name)
        if known and known != "other":
            return known

        if exe_path:
            from core.classifier import classify_executable
            _, cat = classify_executable(exe_path, app_name, known)
            return cat

        return known or "other"

    def debug_scan(self):
        """
        Диагностика — показывает ВСЕ видимые окна с их процессами,
        даже те что отфильтрованы. Помогает понять почему что-то не попадает.
        """
        results = []
        user32   = ctypes.windll.user32
        customizations = get_app_customizations()
        ignore_extra = _extra_ignore_processes()
        excluded_apps = {name for name, c in customizations.items()
                          if isinstance(c, dict) and c.get("excluded")}

        def enum_callback(hwnd, _):
            try:
                visible = bool(user32.IsWindowVisible(hwnd))
                iconic  = bool(user32.IsIconic(hwnd))
                length  = user32.GetWindowTextLengthW(hwnd)
                title   = ""
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buf, length + 1)
                    title = buf.value

                rect = ctypes.wintypes.RECT()
                zero_size = False
                if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    zero_size = (rect.right - rect.left) <= 1 or (rect.bottom - rect.top) <= 1

                pid = ctypes.wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                full_exe_path = _get_exe_path_for_pid(pid.value)
                proc = os.path.basename(full_exe_path).lower() if full_exe_path else "?"

                app_name = APP_NAMES.get(proc)
                if not app_name and proc not in ("?", ""):
                    app_name = proc.replace(".exe", "").replace(".EXE", "").capitalize()

                if visible and length > 0:
                    reason = None
                    if iconic:
                        reason = "свёрнуто"
                    elif zero_size:
                        reason = "нулевой размер (окно-призрак)"
                    elif proc in IGNORE_PROCESSES:
                        reason = "в базовом списке игнора"
                    elif proc in ignore_extra:
                        reason = "в вашем extra_ignore_processes"
                    elif app_name and app_name in excluded_apps:
                        reason = "исключено вручную в статистике"

                    results.append({
                        "proc": proc, "title": title[:40],
                        "ignored": reason is not None,
                        "reason": reason,
                    })
            except Exception:
                pass
            return True

        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)
        user32.EnumWindows(WNDENUMPROC(enum_callback), 0)
        return results

    def delete_app(self, app_name):
        """
        Удаляет ВСЕ строки приложения из статистики — за все дни, что есть
        в базе, а не только за сегодня.
        """
        with self._pending_lock:
            self._pending_counts = {
                k: v for k, v in self._pending_counts.items() if k[1] != app_name
            }
        try:
            with get_db() as conn:
                conn.execute("DELETE FROM app_time WHERE app = ?", (app_name,))
                conn.commit()
            return True
        except Exception:
            return False

    def _record_batch(self, apps):
        """Совместимость для прямых вызовов: мгновенно записывает 1 секунду в БД."""
        today = date.today().isoformat()
        try:
            with get_db() as conn:
                for app_name, category in apps.items():
                    conn.execute("""
                        INSERT INTO app_time (date, app, category, seconds)
                        VALUES (?, ?, ?, 1)
                        ON CONFLICT(date, app) DO UPDATE SET seconds = seconds + 1
                    """, (today, app_name, category))
                conn.commit()
        except Exception:
            pass

    # ── Запросы для UI ────────────────────────────────────────

    def get_today(self, limit=None):
        self._flush_pending()
        today = date.today().isoformat()
        sql = "SELECT app, category, seconds FROM app_time WHERE date = ? ORDER BY seconds DESC"
        params = [today]
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)
        with get_db() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def get_week(self, limit=None):
        self._flush_pending()
        cutoff = (date.today() - timedelta(days=7)).isoformat()
        sql = """
            SELECT app, category, SUM(seconds) as seconds
            FROM app_time
            WHERE date >= ?
            GROUP BY app ORDER BY seconds DESC
        """
        params = [cutoff]
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)
        with get_db() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def get_all_time(self, limit=None):
        """Суммарное время по каждому приложению за ВСЕ дни, что есть в базе."""
        self._flush_pending()
        sql = """
            SELECT app, category, SUM(seconds) as seconds
            FROM app_time
            GROUP BY app ORDER BY seconds DESC
        """
        params = []
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)
        with get_db() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def get_category_totals(self):
        today = date.today().isoformat()
        with get_db() as conn:
            rows = conn.execute("""
                SELECT category, SUM(seconds) as seconds
                FROM app_time WHERE date = ?
                GROUP BY category ORDER BY seconds DESC
            """, (today,)).fetchall()
        return [dict(r) for r in rows]


def fmt_time(seconds):
    if seconds < 60: return f"{seconds}с"
    m = seconds // 60
    if m < 60: return f"{m}м"
    h = m // 60
    return f"{h}ч {m%60}м" if m % 60 else f"{h}ч"
