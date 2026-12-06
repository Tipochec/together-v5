"""
Трекер активности - читает активное окно каждую секунду.
Два состояния: active / afk.
AFK считается по бездействию клавиатуры/мыши (GetLastInputInfo),
не зависит от того, что происходит на экране (в т.ч. видео/музыка) —
если человек не трогал клаву/мышь AFK_TIMEOUT секунд, это AFK.
"""
import time
import threading
import ctypes
import ctypes.wintypes
import os
import json
import re
import difflib
import shutil
import uuid
from datetime import datetime
from collections import deque

user32   = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
psapi    = ctypes.windll.psapi

# Явно задаём restype/argtypes для функций, которые возвращают/принимают
# HWND и хендлы. Без этого ctypes по умолчанию трактует возврат как
# 32-битный c_int и на 64-битном Python может обрезать/криво прочитать
# значение хендла — из-за этого GetForegroundWindow() (и всё, что от
# него зависит: заголовок окна, PID, имя процесса) время от времени
# читалось неверно, try/except ниже это молча проглатывал и подставлял
# запасной вариант "Рабочий стол" — отсюда и трей, который вечно
# показывал "Together — Рабочий стол" независимо от реального активного
# окна.
user32.GetForegroundWindow.restype = ctypes.wintypes.HWND
user32.GetForegroundWindow.argtypes = []
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextLengthW.argtypes = [ctypes.wintypes.HWND]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [ctypes.wintypes.HWND, ctypes.wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.restype = ctypes.wintypes.DWORD
user32.GetWindowThreadProcessId.argtypes = [ctypes.wintypes.HWND, ctypes.POINTER(ctypes.wintypes.DWORD)]
kernel32.OpenProcess.restype = ctypes.wintypes.HANDLE
kernel32.OpenProcess.argtypes = [ctypes.wintypes.DWORD, ctypes.wintypes.BOOL, ctypes.wintypes.DWORD]
kernel32.CloseHandle.restype = ctypes.wintypes.BOOL
kernel32.CloseHandle.argtypes = [ctypes.wintypes.HANDLE]
kernel32.QueryFullProcessImageNameW.restype = ctypes.wintypes.BOOL
kernel32.QueryFullProcessImageNameW.argtypes = [
    ctypes.wintypes.HANDLE,
    ctypes.wintypes.DWORD,
    ctypes.wintypes.LPWSTR,
    ctypes.POINTER(ctypes.wintypes.DWORD),
]
psapi.GetModuleFileNameExW.restype = ctypes.wintypes.DWORD
psapi.GetModuleFileNameExW.argtypes = [ctypes.wintypes.HANDLE, ctypes.wintypes.HMODULE,
                                        ctypes.wintypes.LPWSTR, ctypes.wintypes.DWORD]
kernel32.GetTickCount.restype = ctypes.wintypes.DWORD
kernel32.GetTickCount.argtypes = []
user32.GetLastInputInfo.restype = ctypes.wintypes.BOOL
user32.GetLastInputInfo.argtypes = [ctypes.c_void_p]

from core.app_maps import APP_NAMES, BROWSER_PROCESSES, CATEGORIES
from core.paths import data_path

AFK_TIMEOUT = 600   # 10 минут без ввода клавы/мыши → AFK


class LASTINPUTINFO(ctypes.Structure):
    """
    Win32-структура для GetLastInputInfo — НЕ входит в стандартный
    ctypes.wintypes (там её никогда и не было), а код раньше обращался
    к ctypes.wintypes.LASTINPUTINFO(), которого просто не существует.
    Это падало с AttributeError на КАЖДОМ вызове _get_idle_seconds(),
    исключение молча ловилось и возвращался 0 — то есть idle всегда
    считался нулевым, и статус всегда был "active", даже если человек
    час не трогал клавиатуру/мышь. Отсюда и "был AFK час, а показало
    100% активности". Объявляем структуру руками — она полностью
    описана в MSDN: cbSize (размер структуры) + dwTime (тик последнего
    ввода в миллисекундах, тот же счётчик, что у GetTickCount).
    """
    _fields_ = [
        ("cbSize", ctypes.c_uint),
        ("dwTime", ctypes.c_uint),
    ]


def _settings_path():
    return data_path("settings.json")


def _settings_bak_path():
    return data_path("settings.json.bak")


_settings_file_lock = threading.RLock()
_settings_cache = None
_settings_cache_mtime = None
_settings_cache_path = None


def _invalidate_settings_cache():
    global _settings_cache, _settings_cache_mtime, _settings_cache_path
    _settings_cache = None
    _settings_cache_mtime = None
    _settings_cache_path = None


def save_settings_dict(settings: dict) -> bool:
    """
    Атомарно сохраняет настройки в settings.json с созданием резервной копии .bak.
    Предотвращает повреждение или обнуление файла при сбоях, гонках потоков или перезапусках.
    """
    global _settings_cache, _settings_cache_mtime, _settings_cache_path
    if not isinstance(settings, dict):
        return False

    target = _settings_path()
    bak_file = _settings_bak_path()
    tmp_file = target + f".tmp.{os.getpid()}_{int(time.time()*1000)}"

    with _settings_file_lock:
        try:
            target_dir = os.path.dirname(target)
            if target_dir:
                os.makedirs(target_dir, exist_ok=True)

            # 1. Записываем во временный файл в той же директории
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(settings, f, ensure_ascii=False, indent=2)
                f.flush()
                try:
                    os.fsync(f.fileno())
                except Exception:
                    pass

            # 2. Если текущий файл существует и не пустой — обновляем бэкап .bak
            if os.path.exists(target) and os.path.getsize(target) > 5:
                try:
                    shutil.copy2(target, bak_file)
                except Exception:
                    pass

            # 3. Атомарно подменяем старый файл новым (с повторами при блокировке антивирусом)
            replaced = False
            for _ in range(5):
                try:
                    os.replace(tmp_file, target)
                    replaced = True
                    break
                except OSError:
                    time.sleep(0.05)

            if not replaced:
                os.replace(tmp_file, target)

            try:
                _settings_cache = dict(settings)
                _settings_cache_mtime = os.path.getmtime(target)
                _settings_cache_path = target
            except OSError:
                _invalidate_settings_cache()

            return True
        except Exception as e:
            _invalidate_settings_cache()
            try:
                log_path = data_path("network_debug.log")
                with open(log_path, "a", encoding="utf-8") as lf:
                    lf.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] SAVE_SETTINGS_ERROR: {e}\n")
            except Exception:
                pass
            if os.path.exists(tmp_file):
                try:
                    os.remove(tmp_file)
                except Exception:
                    pass
            return False


def load_settings() -> dict:
    """
    Безопасно загружает настройки с кэшированием по mtime файла.
    Если основной файл повреждён или временно заблокирован,
    восстанавливает настройки из settings.json.bak.
    Никогда не сбрасывает настройки при временных ошибках чтения.
    """
    global _settings_cache, _settings_cache_mtime, _settings_cache_path
    target = _settings_path()
    bak_file = _settings_bak_path()
    settings = {}
    loaded = False

    with _settings_file_lock:
        if (
            _settings_cache is not None
            and _settings_cache_path == target
            and os.path.exists(target)
        ):
            try:
                if os.path.getmtime(target) == _settings_cache_mtime:
                    return dict(_settings_cache)
            except OSError:
                pass

        # 1. Попытка прочитать основной файл (с 3 короткими попытками при коллизии доступа)
        if os.path.exists(target) and os.path.getsize(target) > 0:
            for _ in range(3):
                try:
                    with open(target, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if isinstance(data, dict) and data:
                        settings = data
                        loaded = True
                        break
                except (json.JSONDecodeError, OSError):
                    time.sleep(0.05)

        # 2. Если основной файл битый, пустой или не прочитался — пробуем бэкап .bak
        if not loaded and os.path.exists(bak_file) and os.path.getsize(bak_file) > 0:
            try:
                with open(bak_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and data:
                    settings = data
                    loaded = True
                    try:
                        log_path = data_path("network_debug.log")
                        with open(log_path, "a", encoding="utf-8") as lf:
                            lf.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] SETTINGS: успешно восстановлены из бэкапа settings.json.bak!\n")
                        shutil.copy2(bak_file, target)
                    except Exception:
                        pass
            except Exception:
                pass

        # 3. Первый запуск: файлов настроек нет вообще
        if not loaded and not os.path.exists(target) and not os.path.exists(bak_file):
            settings["device_id"] = "dev_" + uuid.uuid4().hex[:12]
            save_settings_dict(settings)
            return dict(settings)

        # 4. Если настройки прочитались, но почему-то не было device_id
        if loaded and not settings.get("device_id"):
            settings["device_id"] = "dev_" + uuid.uuid4().hex[:12]
            save_settings_dict(settings)
            return dict(settings)

        if loaded:
            try:
                _settings_cache = dict(settings)
                _settings_cache_mtime = os.path.getmtime(target)
                _settings_cache_path = target
            except OSError:
                _invalidate_settings_cache()

        return dict(settings)


def is_same_window(app1, title1, app2, title2):
    """Определяет, относятся ли два состояния к одному и тому же окну/вкладке,
    сглаживая динамические бейджи (уведомления, значки плеера, мелкие различия)."""
    if not app1 or not app2:
        return app1 == app2 and (title1 or "") == (title2 or "")
    if app1 != app2:
        return False
    t1 = (title1 or "").strip().lower()
    t2 = (title2 or "").strip().lower()
    if t1 == t2:
        return True
    if not t1 or not t2:
        return False
    # Если один заголовок начинается с другого и разница небольшая (до 15 символов)
    if t1.startswith(t2) or t2.startswith(t1):
        if abs(len(t1) - len(t2)) <= 15:
            return True
    # Нечёткое сравнение строк при близкой длине
    if abs(len(t1) - len(t2)) <= 8 and len(t1) >= 4 and len(t2) >= 4:
        if difflib.SequenceMatcher(None, t1, t2).ratio() >= 0.85:
            return True
    return False


class ActivityTracker:
    def __init__(self):
        now = datetime.now().astimezone()
        self.current = {
            "app": "—", "title": "", "category": "idle",
            "since": now,
            "status": "active",   # active | afk
        }
        self.history  = deque(maxlen=100)
        self._lock    = threading.Lock()
        self._running = False
        self._on_change_callbacks = []

        # Счётчики времени за сессию
        self._time_active   = 0
        self._time_afk      = 0
        self._session_start = now
        self._session_db_id = None   # id строки в sessions — для UPDATE вместо повторного INSERT
        self._last_checkpoint = time.time()

        # Ручной режим AFK («Я отошёл») с умным авто-выходом
        self._manual_afk = False
        self._manual_afk_time = 0
        self._grace_period = 30   # 30 секунд защитный интервал при нажатии
        self._manual_afk_synced = None

    def toggle_manual_afk(self):
        with self._lock:
            self._manual_afk = not self._manual_afk
            self._manual_afk_time = time.time() if self._manual_afk else 0
            new_status = "afk" if self._manual_afk else "active"
            self.current["status"] = new_status
            self.current["afk"] = (new_status == "afk")
            self._manual_afk_synced = new_status
            current_copy = dict(self.current)
        for cb in self._on_change_callbacks:
            try: cb(current_copy)
            except Exception: pass
        return self._manual_afk

    def is_manual_afk(self):
        with self._lock:
            return self._manual_afk

    def on_change(self, cb):
        self._on_change_callbacks.append(cb)

    def get_current(self):
        with self._lock:
            return dict(self.current)

    def get_history(self):
        with self._lock:
            return list(self.history)

    def get_time_stats(self):
        with self._lock:
            return {
                "active":   self._time_active,
                "afk":      self._time_afk,
                "total":    self._time_active,
                "session_start": self._session_start.isoformat(),
            }

    def get_session_start(self):
        return self._session_start

    def start(self):
        self._running  = True
        prev_app    = None
        prev_title  = None
        prev_status = None

        while self._running:
            try:
                proc_name, app, title, exe_path = self._get_active_window()
                idle_secs = self._get_idle_seconds()
                status    = self._calc_status(idle_secs, app, title)

                settings = load_settings()
                if settings.get("private_mode") and proc_name.lower() in BROWSER_PROCESSES:
                    title = ""

                # Проверяем реальную смену окна (с учётом нечёткого сравнения и фильтрации мусора)
                with self._lock:
                    if self._manual_afk_synced is not None:
                        prev_status = self._manual_afk_synced
                        self._manual_afk_synced = None

                same_win = is_same_window(app, title, prev_app, prev_title)
                status_changed = (status != prev_status)
                window_changed = not same_win

                if window_changed:
                    now = datetime.now().astimezone()
                    category = CATEGORIES.get(app)
                    if not category or category == "other":
                        from core.classifier import classify_executable
                        _, category = classify_executable(exe_path, app, category)

                    with self._lock:
                        if prev_app and prev_app != "—":
                            time_spent = (now - self.current["since"]).total_seconds()
                            # Игнорируем случайные переключения < 3 секунд
                            if time_spent >= 3:
                                # Предотвращаем дубликаты одного и того же окна на верхушке истории
                                if not (self.history and is_same_window(self.history[0].get("app"), self.history[0].get("title"), prev_app, prev_title)):
                                    self.history.appendleft({
                                         "app":       prev_app,
                                         "title":     prev_title,
                                         "category":  self.current.get("category", CATEGORIES.get(prev_app, "other")),
                                         "timestamp": self.current["since"],
                                     })
                        self.current = {
                            "app":      app,
                            "title":    title,
                            "category": category,
                            "since":    now,
                            "status":   status,
                            "afk":      status == "afk",
                        }
                    prev_app    = app
                    prev_title  = title
                    prev_status = status
                    for cb in self._on_change_callbacks:
                        try: cb(self.current)
                        except Exception: pass

                elif status_changed:
                    # Изменился ТОЛЬКО статус активности (active <-> afk)
                    # Окно осталось прежним — историю НЕ трогаем и время since НЕ сбрасываем!
                    with self._lock:
                        self.current["status"] = status
                        self.current["afk"]    = (status == "afk")
                    prev_status = status
                    for cb in self._on_change_callbacks:
                        try: cb(self.current)
                        except Exception: pass

                else:
                    # Окно и статус те же. Если заголовок стал чуть длиннее/подробнее — мягко обновляем
                    if title and title != prev_title:
                        with self._lock:
                            self.current["title"] = title
                        prev_title = title

                with self._lock:
                    if status == "active":
                        self._time_active += 1
                    else:
                        self._time_afk    += 1

            except Exception:
                pass

            if time.time() - self._last_checkpoint >= 300:  # раз в 5 минут
                self._checkpoint_session()
                self._last_checkpoint = time.time()

            time.sleep(1)

    def stop(self):
        self._running = False
        self._log_checkpoint("stop() called — финальный чекпоинт")
        self._checkpoint_session()

    def _log_checkpoint(self, msg):
        try:
            log_path = data_path("ai_debug.log")
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] SESSION_CHECKPOINT: {msg}\n")
        except Exception:
            pass

    def _checkpoint_session(self):
        """
        Сохраняет/обновляет ТЕКУЩУЮ сессию в БД. Раньше сохранение шло
        только внутри stop(), а stop() вызывается только при явном
        "Закрыть" из трея — если человек просто выключил ПК или закрыл
        окно (уходит в трей, не завершая процесс), это сохранение вообще
        никогда не срабатывало, и БД оставалась пустой. Теперь это
        чекпоинт: вызывается и раз в 5 минут во время работы, и при
        реальном закрытии — теряем максимум последние ~5 минут данных
        при аварийном завершении (крах, обесточивание и т.п.), а не всю
        сессию целиком.
        """
        with self._lock:
            active, afk = self._time_active, self._time_afk
        watching = 0  # состояние "watching" убрано, колонка в БД оставлена для совместимости

        if active < 30:
            self._log_checkpoint(f"пропущен — слишком мало данных (active={active})")
            return

        conn = None
        try:
            import sqlite3
            db_path = data_path("stats.db")
            conn = sqlite3.connect(db_path, timeout=10)
            conn.execute("PRAGMA journal_mode=WAL;")

            # Проверяем, нет ли уже таблицы sessions с ДРУГОЙ (несовместимой)
            # структуре — например, оставшейся от более раннего варианта
            # этой фичи. CREATE TABLE IF NOT EXISTS её не тронет, а INSERT
            # потом просто упадёт с "no column named active_seconds".
            # Переименовываем старую (не удаляем!) и создаём новую с нуля.
            existing_cols = [r[1] for r in conn.execute("PRAGMA table_info(sessions)").fetchall()]
            if existing_cols and "active_seconds" not in existing_cols:
                conn.execute("ALTER TABLE sessions RENAME TO sessions_legacy")
                self._log_checkpoint(
                    f"обнаружена несовместимая старая таблица sessions "
                    f"(колонки: {existing_cols}) — переименована в sessions_legacy, "
                    f"данные не потеряны, создаю новую таблицу"
                )

            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    ended_at TEXT NOT NULL,
                    active_seconds INTEGER NOT NULL,
                    watching_seconds INTEGER NOT NULL,
                    afk_seconds INTEGER NOT NULL
                )
            """)
            now_iso = datetime.now().isoformat()

            if self._session_db_id is None:
                cur = conn.execute("""
                    INSERT INTO sessions
                    (started_at, ended_at, active_seconds, watching_seconds, afk_seconds)
                    VALUES (?, ?, ?, ?, ?)
                """, (self._session_start.isoformat(), now_iso, active, watching, afk))
                self._session_db_id = cur.lastrowid
                self._log_checkpoint(f"INSERT новой строки id={self._session_db_id} "
                                      f"(active={active}, watching={watching}, afk={afk})")
            else:
                conn.execute("""
                    UPDATE sessions
                    SET ended_at = ?, active_seconds = ?, watching_seconds = ?, afk_seconds = ?
                    WHERE id = ?
                """, (now_iso, active, watching, afk, self._session_db_id))
                self._log_checkpoint(f"UPDATE строки id={self._session_db_id} "
                                      f"(active={active}, watching={watching}, afk={afk})")

            conn.commit()
        except Exception as e:
            self._log_checkpoint(f"ОШИБКА при записи: {e}")
        finally:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass

    def get_session_history(self, limit=10):
        conn = None
        try:
            import sqlite3
            db_path = data_path("stats.db")
            conn = sqlite3.connect(db_path, timeout=10)
            conn.execute("PRAGMA journal_mode=WAL;")
            rows = conn.execute("""
                SELECT started_at, ended_at, active_seconds, watching_seconds, afk_seconds
                FROM sessions
                ORDER BY id DESC
                LIMIT ?
            """, (limit,)).fetchall()
            return [
                {
                    "started_at": r[0], "ended_at": r[1],
                    "active": r[2], "watching": r[3], "afk": r[4],
                }
                for r in rows
            ]
        except Exception:
            return []
        finally:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass

    def _calc_status(self, idle_secs, app, title):
        # 1. Если включён ручной режим AFK («Я отошёл»):
        if self._manual_afk:
            # Умный выход из AFK:
            # Если прошло больше grace_period (30 сек) с момента нажатия,
            # и пользователь вернулся за ПК (пошевелил мышь или нажал клавишу: idle_secs < 2 сек)
            if (time.time() - self._manual_afk_time) > self._grace_period and idle_secs < 2.0:
                self._manual_afk = False
                return "active"
            return "afk"

        # 2. Автоматический режим (по умолчанию):
        # Единственный критерий — бездействие клавиатуры/мыши AFK_TIMEOUT секунд (10 минут).
        return "active" if idle_secs < AFK_TIMEOUT else "afk"

    def _get_idle_seconds(self):
        try:
            li = LASTINPUTINFO()
            li.cbSize = ctypes.sizeof(LASTINPUTINFO)
            if not user32.GetLastInputInfo(ctypes.byref(li)):
                return 0
            millis = kernel32.GetTickCount() - li.dwTime
            if millis < 0:
                # GetTickCount — 32-битный счётчик миллисекунд с момента
                # старта Windows, переполняется примерно раз в 49.7 дня —
                # без этой поправки в момент переполнения idle_secs на
                # мгновение уходил в минус и ломал сравнение с AFK_TIMEOUT
                millis += 2**32
            return millis / 1000.0
        except Exception:
            return 0

    def _get_active_window(self):
        try:
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return "explorer.exe", "Рабочий стол", "", ""

            length = user32.GetWindowTextLengthW(hwnd)
            title  = ""
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value

            pid = ctypes.wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            proc_name, full_path = self._get_process_info(pid.value)
            app_name = APP_NAMES.get(proc_name.lower(), self._clean_process_name(proc_name))
            clean_title = self._clean_title(title, app_name)
            return proc_name, app_name, clean_title, full_path
        except Exception as e:
            self._log_checkpoint(f"_get_active_window ОШИБКА: {e!r}")
            return "explorer.exe", "Рабочий стол", "", ""

    def _get_process_info(self, pid):
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        PROCESS_QUERY_INFORMATION = 0x0400
        PROCESS_VM_READ = 0x0010
        handle = None
        try:
            handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if handle:
                buf = ctypes.create_unicode_buffer(1024)
                size = ctypes.wintypes.DWORD(1024)
                if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                    full = buf.value or ""
                    if full:
                        return os.path.basename(full), full
                kernel32.CloseHandle(handle)
                handle = None

            handle = kernel32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
            if not handle:
                return "unknown.exe", ""
            buf  = ctypes.create_unicode_buffer(1024)
            size = ctypes.wintypes.DWORD(1024)
            psapi.GetModuleFileNameExW(handle, None, buf, size)
            full = buf.value or ""
            return os.path.basename(full) if full else "unknown.exe", full
        except Exception:
            return "unknown.exe", ""
        finally:
            if handle:
                try:
                    kernel32.CloseHandle(handle)
                except Exception:
                    pass

    def _clean_title(self, title, app_name):
        if not title:
            return ""
        # 1. Удаляем распространённые суффиксы браузеров
        for suffix in [
            " — Google Chrome", " - Google Chrome",
            " — Mozilla Firefox", " - Mozilla Firefox",
            " — Microsoft Edge", " - Microsoft Edge",
            " — Microsoft\u200b Edge", " - Microsoft\u200b Edge",
            " — Яндекс Браузер", " - Яндекс Браузер",
            " — Yandex Browser", " - Yandex Browser",
            " — Opera GX", " - Opera GX",
            " — Opera", " - Opera",
            " - Brave", " — Brave",
            " - Vivaldi", " — Vivaldi",
        ]:
            if title.endswith(suffix):
                title = title[:-len(suffix)].strip()
                break
        # 2. Срезаем бейджи уведомлений и плеера в начале: (1), [2], (99+), ●, ▶, 🔴, *
        title = re.sub(r'^(?:\(\d+\+?\)|\[\d+\+?\]|[●▶►🔴\*\s])+\s*', '', title)
        return title[:120].strip()

    def _clean_process_name(self, name):
        return name.replace(".exe", "").replace(".EXE", "").capitalize() or "Неизвестно"
