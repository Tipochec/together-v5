"""
Сетевой модуль - связь между двумя ПК через сокеты
"""
import json, threading, time, socket, os, sys, uuid, hashlib
from .chat import ChatManager
from core.paths import data_path
from core.version import APP_VERSION
from datetime import datetime

DEFAULT_RELAY_HOST = "45.83.25.146"
RELAY_HOST = DEFAULT_RELAY_HOST
RELAY_PORT = 39722
RECONNECT_DELAY = 3
OFFLINE_TIMEOUT = 10    # секунд без пакета от партнёра — подозрение на оффлайн
RECONNECT_GRACE = 15    # секунд ждём подтверждения оффлайна

def get_relay_host():
    """Возвращает адрес VPS relay-сервера. По умолчанию DEFAULT_RELAY_HOST,
    но можно переопределить через settings.json (ключ relay_host)."""
    try:
        from core.tracker import load_settings
        val = load_settings().get("relay_host")
        if val and str(val).strip():
            return str(val).strip()
    except Exception:
        pass
    return DEFAULT_RELAY_HOST

LOG_PATH = data_path("network_debug.log")
LOG_MAX_BYTES = 1_048_576  # 1 МБ
HEALTH_LOG_INTERVAL = 300  # раз в 5 минут пишем в лог "всё ок" / текущий статус

_log_lock = threading.Lock()
_last_throttled = {}
_throttle_counts = {}   # key -> сколько раз событие было подавлено с последнего вывода
_throttle_lock = threading.Lock()


def _rotate_log_if_needed():
    try:
        if os.path.isfile(LOG_PATH) and os.path.getsize(LOG_PATH) > LOG_MAX_BYTES:
            old_path = LOG_PATH + ".old"
            os.replace(LOG_PATH, old_path)
    except Exception:
        pass


def _log(msg):
    """Пишет строку с таймстампом в network_debug.log (и в stdout — видно
    при запуске из консоли)."""
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    if getattr(sys, "stdout", None) is not None:
        try:
            print(line)
        except Exception:
            pass
    try:
        with _log_lock:
            _rotate_log_if_needed()
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write(line + "\n")
    except Exception:
        pass


def _log_throttled(key, msg, min_interval=60):
    """Как _log(), но не чаще одного раза в min_interval секунд для одного
    и того же key. Нужно для событий, которые могут повторяться очень часто
    подряд (например: сеть/VPN легли на час — без троттлинга попытки
    переподключения раз в RECONNECT_DELAY=5 сек залили бы лог тысячами
    одинаковых строк за это время).

    Подавленные повторы не пропадают молча — их количество копится и
    дописывается к следующей прошедшей строке ("повторилось ещё N раз"),
    иначе по логу выглядело бы так, будто проблема случилась один раз,
    хотя на деле была целая серия обрывов подряд — это сбивало с толку
    при разборе реального инцидента."""
    now = time.time()
    with _throttle_lock:
        last = _last_throttled.get(key, 0)
        if now - last < min_interval:
            _throttle_counts[key] = _throttle_counts.get(key, 0) + 1
            return
        repeated = _throttle_counts.pop(key, 0)
        _last_throttled[key] = now
    if repeated:
        msg = f"{msg} [повторилось ещё {repeated} раз за последнюю минуту]"
    _log(msg)


def get_network_log(lines=200):
    """Последние N строк лога, самые свежие — сверху (используется UI,
    кнопка в настройках)."""
    try:
        with open(LOG_PATH, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            chunk_size = min(size, max(8192, lines * 256))
            f.seek(max(0, size - chunk_size))
            raw = f.read().decode("utf-8", errors="replace")
        content = raw.splitlines(keepends=True)
        last_lines = content[-lines:]
        last_lines.reverse()
        return "".join(last_lines)
    except FileNotFoundError:
        return ""
    except Exception as e:
        return f"ошибка чтения лога: {e}"


from core.tracker import load_settings, _settings_path


def _enable_keepalive(sock, idle=5, interval=3, count=3):
    """Включает агрессивный TCP keepalive на сокете.

    Без этого "тихий" обрыв связи (VPN/сеть моргнули без честного FIN/RST —
    типичная история для ZeroTier/RadminVPN при смене сети, сне ноутбука,
    NAT-таймауте) остаётся незамеченным ОС очень долго: sendall() в
    полу-мёртвый сокет может отрабатывать без ошибки (данные просто уходят
    в никуда), пока ядро само не решит, что пора считать соединение
    мёртвым — а это может занять много МИНУТ, а не секунд. Из-за этого
    и был баг "чат перестаёт доходить в одну сторону, но через какое-то
    время сам оживает" — второй эффект как раз и есть момент, когда ОС
    наконец обнаруживает обрыв, heartbeat/_send_raw() ловит ошибку,
    закрывает мёртвый сокет, а _run_client переподключается.

    С keepalive ОС сама шлёт зондирующие пакеты и обнаруживает обрыв за
    ~idle + interval*count секунд (тут ~14 сек — совпадает по порядку
    величины с уже существующим OFFLINE_TIMEOUT).
    """
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    except Exception:
        pass
    try:
        if hasattr(socket, "TCP_KEEPIDLE"):
            # Linux
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, idle)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, interval)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, count)
        elif hasattr(socket, "TCP_KEEPALIVE"):
            # macOS
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPALIVE, idle)
        elif hasattr(socket, "SIO_KEEPALIVE_VALS"):
            # Windows — основная целевая платформа этого приложения
            # (значения в миллисекундах: время простоя, интервал зондов)
            sock.ioctl(
                socket.SIO_KEEPALIVE_VALS,
                (1, idle * 1000, interval * 1000)
            )
    except Exception:
        pass


class NetworkManager:
    def __init__(self, tracker):
        self.tracker = tracker
        self.chat = ChatManager()
        self.partner_data = None
        self._lock = threading.Lock()
        self._on_partner_update = []
        self._on_status_change = []
        self._on_message = []
        self._on_heart = []
        self._on_typing = []
        self._on_delivery = []
        self._running = False
        self._connected = False   # партнёр на связи (подтверждённый статус)
        self._server_connected = False  # текущее соединение с relay-сервером зарегистрировано
        self._partner_supports_e2e = False
        self._last_seen = 0       # timestamp последнего ЛЮБОГО пакета от партнёра
        self._client_socket = None
        self._send_lock = threading.Lock()  # защита от одновременной записи в
                                             # сокет из _send_loop (heartbeat раз в
                                             # 2 сек) и send_message() параллельно
        self._session_start = None       # когда партнёр зашёл в сеть (timestamp)
        self._last_offline_at = None     # когда партнёр последний раз вышел (timestamp)
        self._last_session_minutes = 0   # сколько длилась предыдущая сессия онлайна
        self._pending_offline_since = None  # с какого момента подозреваем обрыв (ещё не подтверждён)
        self._msgs_sent = 0               # сколько сообщений чата ушло в сеть (для лога здоровья)
        self._msgs_received = 0           # сколько сообщений чата пришло от партнёра
        self._connect_failures = 0        # подряд неудачных попыток клиента подключиться
        self._last_health_log = time.time()
        self._client_connected_at = time.time()  # момент подключения текущего сокета
        self._last_server_packet = 0      # время последнего пакета от сервера
        self._last_idle_reconnect = time.time()  # время последнего watchdog-переподключения
        self._idle_reconnect_count = 0    # счётчик попыток watchdog-переподключения
        self._last_ping_sent = 0.0        # время последнего keepalive ping серверу
        self._last_sent_avatar_hash = None
        self._last_avatar_sent_at = 0.0
        self._activity_send_count = 0
        self._outgoing_queue = []         # Очередь сообщений для гарантированной доставки
        self._awaiting_ack = {}           # msg_uid -> timestamp последней отправки на сервер
        self._outgoing_lock = threading.Lock()
        self._flush_lock = threading.Lock()
        self._wake_send = threading.Event()
        if self.tracker:
            self.tracker.on_change(lambda _: self._wake_send.set())
        self._load_persisted_outgoing()

    def _load_persisted_outgoing(self):
        try:
            pending = self.chat.get_undelivered_outgoing()
            if not pending:
                return
            with self._outgoing_lock:
                existing_uids = {p.get("msg_uid") for p in self._outgoing_queue}
                for m in pending:
                    uid = m.get("msg_uid")
                    if uid and uid not in existing_uids:
                        self._outgoing_queue.append({
                            "type": "message",
                            "sender": m.get("sender") or "",
                            "text": (m.get("text") or "")[:1000],
                            "time": m.get("time") or datetime.now().isoformat(),
                            "msg_uid": uid,
                            "reply_to_uid": m.get("reply_to_uid"),
                            "reply_sender": m.get("reply_sender"),
                            "reply_text": m.get("reply_text"),
                            "sticker": m.get("sticker"),
                        })
        except Exception as e:
            _log(f"MSG: ошибка загрузки неотправленных сообщений: {e}")

    def on_partner_update(self, cb): self._on_partner_update.append(cb)
    def on_status_change(self, cb):  self._on_status_change.append(cb)
    
    def on_message(self, cb):
        self._on_message.append(cb)

    def on_heart(self, cb):
        self._on_heart.append(cb)

    def on_typing(self, cb):
        self._on_typing.append(cb)

    def on_delivery(self, cb):
        self._on_delivery.append(cb)

    def send_typing(self, is_typing: bool):
        """Отправляет партнеру легкий сигнал о наборе текста (без сохранения в оффлайн-буфер)."""
        s = load_settings()
        packet = {
            "type": "typing",
            "pairing_key": (s.get("pairing_key") or "").strip(),
            "device_id": s.get("device_id") or "",
            "is_typing": bool(is_typing),
        }
        sock = self._client_socket
        if sock:
            try:
                self._send_raw(sock, packet)
            except Exception:
                pass

    def get_partner_data(self):
        with self._lock:
            return dict(self.partner_data) if self.partner_data else None

    def get_chat_history(self, limit=50):
        return self.chat.get_messages(limit=limit)

    def clear_chat_history(self):
        self.chat.clear_all()
    
    def _raw_alive(self):
        """"Сырая" проверка — был ли пакет за последние OFFLINE_TIMEOUT секунд.
        Может моргать сама по себе при коротких обрывах сети/VPN."""
        return (time.time() - self._last_seen) < OFFLINE_TIMEOUT

    def is_connected(self):
        # Стабильный, подтверждённый статус (см. _watch_connection) —
        # именно он используется в интерфейсе, логе сессий и колбэках трея.
        # Короткие обрывы связи (короче RECONNECT_GRACE) сюда не долетают.
        return self._connected

    def is_server_connected(self):
        return bool(self._server_connected and self._client_socket is not None)

    def start(self):
        self._running = True
        threading.Thread(target=self._run_client, daemon=True).start()
        threading.Thread(target=self._watch_connection, daemon=True).start()

    def _watch_connection(self):
        # Раз в секунду проверяем статус. Смена "оба онлайн" → "оффлайн"
        # подтверждается не сразу — иначе секундное моргание VPN/сети
        # создавало фантомные "перезаходы" в логе, хотя партнёр никуда
        # не уходил. Обратно "в сеть" — наоборот, признаём мгновенно
        # (тут ложных срабатываний не бывает: раз пакет пришёл — значит
        # партнёр точно на связи).
        while self._running:
            raw = self._raw_alive()

            if raw:
                self._pending_offline_since = None
                self._idle_reconnect_count = 0
                if not self._connected:
                    self._connected = True
                    self._session_start = time.time()
                    self._last_avatar_sent_at = 0.0  # отдадим полную аватарку вернувшемуся партнёру
                    _log("STATUS: партнёр в сети")
                    for cb in self._on_status_change:
                        try:
                            cb(True)
                        except Exception:
                            pass

            elif self._connected:
                if self._pending_offline_since is None:
                    self._pending_offline_since = time.time()
                elif time.time() - self._pending_offline_since >= RECONNECT_GRACE:
                    # Обрыв подтверждён — партнёр действительно ушёл
                    self._connected = False
                    self._pending_offline_since = None
                    self._last_offline_at = time.time()

                    # Длительность сессии считаем от РЕАЛЬНОГО момента входа
                    # партнёра (репортится в её же пакетах как "online_since" —
                    # это момент запуска ЕЁ приложения, не меняется от
                    # коротких обрывов сети). Раньше использовался только
                    # локальный self._session_start, который сбрасывался на
                    # КАЖДОЕ переподключение — из-за этого при долгой сессии
                    # с несколькими короткими сетевыми морганиями "сколько
                    # была на связи" считалось не с честного входа, а с
                    # последнего локального переподключения (например, вместо
                    # 12 часов показывало 1-2 часа).
                    with self._lock:
                        reported = (self.partner_data or {}).get("online_since")
                    session_start_ts = None
                    if reported:
                        try:
                            session_start_ts = datetime.fromisoformat(reported).timestamp()
                        except Exception:
                            session_start_ts = None
                    if session_start_ts is None:
                        session_start_ts = self._session_start

                    if session_start_ts:
                        self._last_session_minutes = max(0, int(
                            (self._last_offline_at - session_start_ts) / 60
                        ))
                    self._session_start = None
                    _log(f"STATUS: партнёр вышел из сети (сессия длилась {self._last_session_minutes} мин)")
                    for cb in self._on_status_change:
                        try:
                            cb(False)
                        except Exception:
                            pass

            # Сторожевой таймер (Watchdog):
            # Работает ВСЕГДА, когда открыт сокет (независимо от того, онлайн партнёр
            # или нет): если от сервера >15 сек не было ни одного пакета — шлём ping,
            # а если сервер молчит >35 сек — принудительно переподключаем сокет.
            if self._client_socket is not None:
                now_ts = time.time()
                last_srv = self._last_server_packet or self._client_connected_at
                if (now_ts - last_srv) >= 15 and (now_ts - self._last_ping_sent) >= 15:
                    self._last_ping_sent = now_ts
                    s = load_settings()
                    sock = self._client_socket
                    if sock is not None:
                        self._send_raw(sock, {
                            "type": "ping",
                            "pairing_key": (s.get("pairing_key") or "").strip(),
                            "device_id": s.get("device_id") or "",
                        })
                if (now_ts - last_srv) >= 35 and (now_ts - self._last_idle_reconnect) >= 15:
                    self._last_idle_reconnect = now_ts
                    self._idle_reconnect_count += 1
                    _log(f"WATCHDOG: сервер не отвечает {int(now_ts - last_srv)} сек — переподключаюсь (попытка #{self._idle_reconnect_count})")
                    self._close_client_socket()

            if time.time() - self._last_health_log >= HEALTH_LOG_INTERVAL:
                self._last_health_log = time.time()
                self._log_health()

            time.sleep(1)

    def _log_health(self):
        """Периодическая запись в лог состояния сети и статуса партнёра."""
        now = time.time()
        last_seen_sec = int(now - self._last_seen) if self._last_seen > 0 else "никогда"
        sock_state = "подключен" if self._client_socket is not None else "нет сокета"
        if self._connected:
            uptime_min = int((now - self._session_start) / 60) if self._session_start else 0
            _log(
                f"HEALTH: всё в порядке — партнёр на связи ({uptime_min} мин), "
                f"сокет={sock_state}, посл. пакет={last_seen_sec}с назад, "
                f"сообщений: отправлено={self._msgs_sent}, получено={self._msgs_received}"
            )
        else:
            _log(
                f"HEALTH: партнёр НЕ на связи, сокет={sock_state}, "
                f"посл. пакет={last_seen_sec}с назад, неудач подключения={self._connect_failures}, "
                f"watchdog_попыток={self._idle_reconnect_count}"
            )

    def reconnect(self, reason="ручной запрос"):
        """Принудительно закрывает сокет, заставляя _run_client переподключиться."""
        _log(f"RELAY: принудительное переподключение ({reason})")
        self._last_idle_reconnect = time.time()
        self._close_client_socket()

    def get_partner_status(self):
        """
        Один текущий статус партнёра (а не список событий):
        - онлайн → с какого времени (честно, из ЕЁ переданного online_since —
          не из момента, когда МЫ заметили её пакеты, иначе наш собственный
          перезапуск приложения сбрасывал бы её время входа)
        - оффлайн → с какого времени + сколько длилась прошлая сессия
        """
        with self._lock:
            gender = (self.partner_data or {}).get("gender") or "male"

        if self._connected:
            since_str = "?"
            with self._lock:
                reported = (self.partner_data or {}).get("online_since")
            if reported:
                try:
                    since_str = datetime.fromisoformat(reported).strftime("%H:%M")
                except Exception:
                    pass
            if since_str == "?" and self._session_start:
                # partner_data ещё не пришёл (только что подключились) —
                # временно показываем локальную оценку, обновится на
                # следующем тике, когда придёт её пакет
                since_str = datetime.fromtimestamp(self._session_start).strftime("%H:%M")
            return {"online": True, "since": since_str, "gender": gender}
        elif self._last_offline_at:
            return {
                "online": False,
                "since": datetime.fromtimestamp(self._last_offline_at).strftime("%H:%M"),
                "last_session_minutes": self._last_session_minutes,
                "gender": gender,
            }
        return None  # ещё ни разу не было на связи с момента запуска

    def stop(self):
        self._running = False
        self._close_client_socket()

    def _close_client_socket(self, sock_hint=None):
        """
        Единая точка закрытия исходящего клиентского сокета.

        sock_hint — если передан, закрываем только если это ТОТ ЖЕ объект,
        что сейчас лежит в self._client_socket. Нужно, чтобы поток с устаревшей
        ссылкой на старый сокет (например упавший _send_loop, который уже
        какое-то время как заблокирован в sendall) не мог случайно прибить
        новый сокет, который _run_client успел переоткрыть за это время.

        Раньше закрытие/обнуление self._client_socket происходило только в
        finally-блоке _run_client — но управление попадало туда лишь когда
        _recv_loop() реально завершался с исключением. При «тихом» обрыве
        связи (сеть/VPN моргнули без честного FIN/RST) recv() просто уходит
        в бесконечные таймауты и continue, соединение годами считалось
        живым — из-за этого send_message() слал в мёртвый сокет и подвисал
        на socket-таймауте (10-20 сек), а сам сокет так и оставался
        «рабочим» для всех последующих сообщений вплоть до перезапуска
        приложения. Теперь любой, кто первым обнаружит обрыв (heartbeat в
        _send_loop ИЛИ отправка сообщения), сразу закрывает и обнуляет
        сокет — следующая попытка отправки уже не виснет, а корректно
        считает, что связи нет, и _run_client переподключается по таймеру.
        """
        with self._send_lock:
            sock = self._client_socket
            if sock is None:
                self._server_connected = False
                return
            if sock_hint is not None and sock is not sock_hint:
                return
            self._client_socket = None
            self._server_connected = False
        try:
            sock.close()
        except Exception:
            pass

    def update_settings(self, **kwargs):
        pass  # Настройки читаются из файла динамически


    # ── Клиент (подключение к VPS Relay) ─────────────────────
    def _run_client(self):
        while self._running:
            s = load_settings()
            key = (s.get("pairing_key") or "").strip()
            if not key:
                # Без pairing_key сервер не знает, с кем нас спаривать
                time.sleep(3)
                continue
            current_host = get_relay_host()
            sock = None
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(5.0)
                sock.connect((current_host, RELAY_PORT))
                _enable_keepalive(sock)
                sock.settimeout(10.0)
                self._client_socket = sock
                self._server_connected = False
                self._client_connected_at = time.time()
                self._last_server_packet = time.time()
                self._last_ping_sent = time.time()
                self._last_sent_avatar_hash = None
                self._last_avatar_sent_at = 0.0
                self._activity_send_count = 0
                with self._outgoing_lock:
                    self._awaiting_ack.clear()
                if self._connect_failures:
                    _log(f"RELAY: снова подключились к серверу {current_host}:{RELAY_PORT} "
                         f"(после {self._connect_failures} неудачных попыток)")
                else:
                    _log(f"RELAY: подключились к серверу {current_host}:{RELAY_PORT}")
                self._connect_failures = 0

                # Сразу отправляем регистрацию устройства в комнату
                reg_packet = {
                    "type": "register",
                    "pairing_key": key,
                    "device_id": s.get("device_id") or "",
                    "name": s.get("name") or "Пользователь",
                    "version": APP_VERSION
                }
                self._send_raw(sock, reg_packet)

                # Высылаем все накопившиеся за время обрыва сообщения
                self._trigger_flush_outgoing()

                send_t = threading.Thread(target=self._send_loop, args=(sock,), daemon=True)
                send_t.start()
                self._recv_loop(sock, label=f"RELAY@{current_host}")
            except Exception as e:
                self._connect_failures += 1
                _log_throttled(
                    "client_connect_fail",
                    f"RELAY: не удаётся подключиться к {current_host}:{RELAY_PORT} — "
                    f"{type(e).__name__}: {e} (попыток подряд: {self._connect_failures})"
                )
            finally:
                if sock is not None:
                    self._close_client_socket(sock_hint=sock)
            time.sleep(RECONNECT_DELAY)

    # ── Общение ───────────────────────────────────────────────
    def _send_raw(self, sock, payload_dict):
        """
        Единая точка записи в исходящий клиентский сокет — используется и
        heartbeat'ом (_send_loop, раз в 2 сек), и отправкой сообщений
        (send_message). Лок нужен, чтобы два потока не писали в один сокет
        одновременно: sendall() не атомарен, и при параллельном вызове из
        двух потоков строки JSON двух разных пакетов теоретически могут
        перемежаться в байтовом потоке и сломать построчный парсинг на
        стороне партнёра (_recv_loop бьёт буфер по "\\n").

        При любой ошибке сразу закрываем и обнуляем self._client_socket
        через _close_client_socket() — раньше это делалось только в
        finally _run_client, а туда управление попадало лишь после того,
        как _recv_loop() падал с исключением. При "тихом" обрыве связи
        (VPN моргнул без честного FIN/RST) recv() просто уходил в вечные
        таймауты и не падал — сокет годами считался рабочим, и КАЖДАЯ
        следующая попытка отправки сообщения заново повисала на
        socket-таймауте (10-20 сек), пока не перезапустишь приложение.
        Теперь первая же неудачная запись сразу помечает соединение
        мёртвым — все последующие вызовы видят self._client_socket=None
        и не пытаются писать в него, а _run_client переподключается сам
        по таймеру (RECONNECT_DELAY).
        """
        try:
            with self._send_lock:
                if self._client_socket is None or sock != self._client_socket:
                    return False
                sock.sendall(
                    (json.dumps(payload_dict, ensure_ascii=False) + "\n").encode()
                )
            return True
        except Exception as e:
            _log(
                f"SEND: ошибка отправки пакета type={payload_dict.get('type', '?')} — "
                f"{type(e).__name__}: {e} — закрываю сокет"
            )
            self._close_client_socket(sock_hint=sock)
            return False

    def _send_loop(self, sock):
        while self._running and self._client_socket is sock:
            self._wake_send.clear()
            # Если есть неотправленные сообщения — досылаем
            self._flush_outgoing_queue()
            payload = self._build_payload()
            if not self._send_raw(sock, payload):
                break
            self._wake_send.wait(3.0)

    def _recv_loop(self, conn, label="conn"):
        buf = b""
        MAX_BUF = 1_048_576  # 1 МБ предел буфера входящей строки
        while self._running:
            try:
                chunk = conn.recv(4096)
                if not chunk:
                    _log(f"{label}: партнёр закрыл соединение штатно (пустой пакет)")
                    break
                buf += chunk
                if len(buf) > MAX_BUF:
                    _log(f"{label}: переполнение буфера входящего пакета (>1МБ) — сбрасываю соединение")
                    break
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if not line.strip():
                        continue
                    try:
                        text = line.decode("utf-8")
                    except UnicodeDecodeError as e:
                        _log_throttled(
                            f"decode_error:{label}",
                            f"{label}: не удалось декодировать строку ({type(e).__name__}: {e}) — пропускаю пакет"
                        )
                        continue
                    self._process(text.strip())
            except socket.timeout:
                continue
            except OSError as e:
                # WinError 10038 / 10054 / 10053 — сокет был закрыт при дисконнекте/выходе
                if getattr(e, "winerror", None) in (10038, 10054, 10053):
                    break
                _log_throttled(
                    f"recv_error:{label}",
                    f"{label}: сокет закрыт ({e})"
                )
                break
            except Exception as e:
                _log_throttled(
                    f"recv_error:{label}",
                    f"{label}: ошибка чтения из сокета — {type(e).__name__}: {e}"
                )
                break

    def _build_payload(self):
        s = load_settings()
        current = self.tracker.get_current()
        history = self.tracker.get_history()
        from core.tracker import is_same_window
        formatted_history = []
        for h in history:
            app = h.get("app", "—")
            title = h.get("title", "")
            if formatted_history and is_same_window(formatted_history[-1]["app"], formatted_history[-1]["title"], app, title):
                continue
            formatted_history.append({
                "app":   app,
                "title": title,
                "time":  h["timestamp"].strftime("%H:%M") if h.get("timestamp") else "—",
                "ts":    h["timestamp"].isoformat() if h.get("timestamp") else "0",
                "category": h.get("category","other"),
            })
            if len(formatted_history) >= 20:
                break

        try:
            from core.extra_tracker import get_extra_data
            extra_info = get_extra_data()
        except Exception:
            extra_info = None

        since_dt = current.get("since")
        if since_dt is None:
            since_dt = datetime.now().astimezone()
        elif since_dt.tzinfo is None:
            since_dt = since_dt.astimezone()

        online_dt = self.tracker.get_session_start()
        if online_dt.tzinfo is None:
            online_dt = online_dt.astimezone()

        pairing_key = (s.get("pairing_key") or "").strip()
        title_val = current.get("title", "")
        avatar_val = s.get("avatar") or ""
        avatar_hash = hashlib.sha1(avatar_val.encode("utf-8", errors="ignore")).hexdigest()[:16] if avatar_val else ""
        self._activity_send_count += 1
        now_ts = time.time()
        avatar_unchanged = (
            self._partner_supports_e2e
            and self._activity_send_count > 2
            and avatar_hash
            and avatar_hash == self._last_sent_avatar_hash
            and (now_ts - self._last_avatar_sent_at) < 60.0
        )
        if not avatar_unchanged and avatar_val:
            self._last_sent_avatar_hash = avatar_hash
            self._last_avatar_sent_at = now_ts

        payload = {
            "type": "activity",
            "pairing_key": pairing_key,
            "device_id": s.get("device_id") or "",
            "name": s.get("name") or "Партнёр",
            "gender": s.get("gender") or "male",
            "avatar": "" if avatar_unchanged else avatar_val,
            "avatar_unchanged": bool(avatar_unchanged),
            "app": current.get("app", "—"),
            "title": title_val,
            "category": current.get("category", "other"),
            "afk": current.get("afk", False),
            "status": "afk" if current.get("afk", False) else "active",
            "since": since_dt.isoformat(),
            # Моё СОБСТВЕННОЕ время запуска приложения — партнёр покажет
            # у себя именно его как "в сети с", а не момент, когда ОН меня
            # обнаружил (это чинит баг с ложным сбросом времени входа при
            # перезапуске приложения на стороне того, кто СМОТРИТ статус)
            "online_since": online_dt.isoformat(),
            "extra_info": extra_info,
            "history": formatted_history,
            "supports_e2e": True,
        }
        if self._partner_supports_e2e and pairing_key:
            try:
                from core.crypto import encrypt_json
                secret = {
                    "title": title_val,
                    "extra_info": extra_info,
                    "history": formatted_history,
                }
                payload["enc_v"] = 1
                payload["enc_payload"] = encrypt_json(secret, pairing_key)
                payload["title"] = ""
                payload["extra_info"] = None
                payload["history"] = []
            except Exception as e:
                _log_throttled("e2e_act_enc_err", f"CRYPTO: ошибка шифрования activity: {e}")
        return payload
        
    def _trigger_flush_outgoing(self):
        """Запускает фоновую отправку накопившихся в очереди сообщений."""
        threading.Thread(target=self._flush_outgoing_queue, daemon=True).start()

    def _prepare_wire_message(self, packet: dict, pairing_key: str, device_id: str) -> dict:
        wire = dict(packet)
        wire["pairing_key"] = pairing_key
        wire["device_id"] = device_id
        if self._partner_supports_e2e and pairing_key:
            try:
                from core.crypto import encrypt_json
                secret = {
                    "text": wire.get("text", ""),
                    "reply_sender": wire.get("reply_sender"),
                    "reply_text": wire.get("reply_text"),
                    "sticker": wire.get("sticker"),
                }
                wire["enc_v"] = 1
                wire["enc_payload"] = encrypt_json(secret, pairing_key)
                wire["text"] = ""
                wire["reply_sender"] = None
                wire["reply_text"] = None
                wire["sticker"] = None
            except Exception as e:
                _log_throttled("e2e_msg_enc_err", f"CRYPTO: ошибка шифрования message: {e}")
        return wire

    def _flush_outgoing_queue(self):
        """Высылает ожидающие сообщения в сокет; подтверждение происходит только по msg_ack / delivery_ack."""
        with self._flush_lock:
            sock = self._client_socket
            if sock is None:
                return

            now_ts = time.time()
            with self._outgoing_lock:
                if not self._outgoing_queue:
                    return
                to_send = [
                    p for p in self._outgoing_queue
                    if (now_ts - self._awaiting_ack.get(p.get("msg_uid"), 0)) >= 8.0
                ]
            if not to_send:
                return

            s = load_settings()
            pairing_key = (s.get("pairing_key") or "").strip()
            device_id = s.get("device_id") or ""
            if not pairing_key:
                return

            for packet in to_send:
                cur_sock = self._client_socket
                if cur_sock is None or cur_sock != sock:
                    break
                wire_pkt = self._prepare_wire_message(packet, pairing_key, device_id)
                success = self._send_raw(cur_sock, wire_pkt)
                if success:
                    uid = packet.get("msg_uid")
                    if uid:
                        with self._outgoing_lock:
                            self._awaiting_ack[uid] = time.time()
                    _log(f"MSG: отправлено в сокет, жду ACK (uid={str(uid or '')[:8]}...)")
                else:
                    # Ошибка отправки — сокет закрылся, оставшиеся сообщ. уйдут после переподключения
                    break

    def _handle_delivery_ack(self, msg_uid):
        if not msg_uid:
            return
        with self._outgoing_lock:
            before = len(self._outgoing_queue)
            self._outgoing_queue = [p for p in self._outgoing_queue if p.get("msg_uid") != msg_uid]
            self._awaiting_ack.pop(msg_uid, None)
            removed = len(self._outgoing_queue) < before
        if removed:
            self._msgs_sent += 1
            _log(f"MSG: сервер/партнёр подтвердил доставку (uid={str(msg_uid)[:8]}...)")
        try:
            self.chat.mark_delivered(msg_uid)
        except Exception:
            pass
        for cb in list(self._on_delivery):
            try:
                cb(msg_uid, 1)
            except TypeError:
                try:
                    cb(msg_uid)
                except Exception:
                    pass
            except Exception:
                pass

    def send_read_receipt(self, up_to_uid=None):
        """Сообщает партнёру (через relay), что его сообщения прочитаны до up_to_uid."""
        try:
            sock = self._client_socket
            if sock is None:
                return False
            uid = up_to_uid or self.chat.get_last_incoming_uid()
            if not uid:
                return False
            s = load_settings()
            pairing_key = (s.get("pairing_key") or "").strip()
            if not pairing_key:
                return False
            return self._send_raw(sock, {
                "type": "read_receipt",
                "pairing_key": pairing_key,
                "device_id": s.get("device_id") or "",
                "up_to_uid": uid,
            })
        except Exception:
            return False

    def send_message(self, text, reply_to_uid=None, reply_sender=None, reply_text=None, sticker=None):
        text = (text or "").strip()

        if not text and not sticker:
            return

        settings = load_settings()

        msg_uid = uuid.uuid4().hex

        packet = {
            "type": "message",
            "pairing_key": (settings.get("pairing_key") or "").strip(),
            "sender": settings.get("name") or "",
            "text": text[:1000],
            "time": datetime.now().isoformat(),
            "msg_uid": msg_uid,
            "device_id": settings.get("device_id") or "",
            "reply_to_uid": reply_to_uid,
            "reply_sender": reply_sender,
            "reply_text": (reply_text or "")[:300] or None,
            "sticker": sticker,
        }

        # Сохраняем локально сразу с delivered=0 — мгновенный отклик в UI и защита от потери
        self.chat.add_message(
            sender=packet["sender"],
            text=packet["text"],
            incoming=False,
            msg_uid=msg_uid,
            reply_to_uid=reply_to_uid,
            reply_sender=reply_sender,
            reply_text=packet["reply_text"],
            sticker=sticker,
            delivered=0,
        )

        with self._outgoing_lock:
            self._outgoing_queue.append(packet)
            _log(f"MSG: сообщение добавлено в очередь отправки ({len(packet['text'])} симв., uid={msg_uid[:8]}..., в очереди: {len(self._outgoing_queue)})")

        self._trigger_flush_outgoing()

    def send_heart(self):
        """Отправляет сигнал сердечка ('думаю о тебе') партнёру с защитой от спама (кд 1.2 сек)"""
        now = time.time()
        if now - getattr(self, "_last_heart_sent_at", 0) < 1.2:
            _log("HEART: отправка пропущена — действует кулдаун")
            return {"ok": False, "reason": "cooldown"}
        if not self.is_server_connected():
            _log("HEART: не удалось отправить сердечко — нет связи с сервером")
            return {"ok": False, "reason": "no_server"}
        if not self._connected:
            _log("HEART: не удалось отправить сердечко — партнёр не в сети")
            return {"ok": False, "reason": "partner_offline"}
        self._last_heart_sent_at = now
        try:
            settings = load_settings()
            packet = {
                "type": "heart",
                "pairing_key": (settings.get("pairing_key") or "").strip(),
                "device_id": settings.get("device_id") or "",
                "sender": settings.get("name") or "Я",
                "time": datetime.now().isoformat(),
            }
            sock = self._client_socket
            if sock and self._send_raw(sock, packet):
                _log(f"HEART: сигнал сердечка отправлен от {packet['sender']} партнёру")
                return {"ok": True}
            _log("HEART: ошибка записи сердечка в сокет")
            return {"ok": False, "reason": "send_failed"}
        except Exception as e:
            _log(f"HEART: ошибка отправки: {e}")
            return {"ok": False, "reason": "send_failed"}

    def _process(self, raw):
        try:
            data = json.loads(raw)

            # Защита от посторонних в той же сети: порт 39721 слушает
            # 0.0.0.0 без TLS и без пароля, так что раньше ЛЮБОЙ, кто
            # подключился к этому порту (тот же Wi-Fi в кафе/общаге/
            # офисе), мог прислать поддельный "activity"/"message"
            # пакет и притвориться партнёром. Если в settings.json
            # задан pairing_key — оба приложения должны знать одну и
            # ту же строку, иначе пакет отбрасывается сразу, ещё до
            # того как его данные попадут в интерфейс. Если ключ не
            # задан (пусто) — старое поведение сохраняется, чтобы не
            # сломать уже работающую пару без ключа.
            packet_type = data.get("type")
            self._last_server_packet = time.time()

            # Служебные ответы от самого relay-сервера (не от партнёра)
            if packet_type in ("registered", "pong", "error", "msg_ack"):
                if packet_type == "error":
                    _log(f"RELAY ОШИБКА СЕРВЕРА: [{data.get('code')}] {data.get('message')}")
                elif packet_type == "registered":
                    self._server_connected = True
                    _log(f"RELAY: успешно зарегистрированы в комнате '{data.get('pairing_key')}'")
                    self._trigger_flush_outgoing()
                elif packet_type == "msg_ack":
                    self._handle_delivery_ack(data.get("msg_uid"))
                return

            expected_key = (load_settings().get("pairing_key") or "").strip()
            if expected_key and data.get("pairing_key") != expected_key:
                got_key = data.get("pairing_key") or ""
                _log_throttled(
                    "pairing_key_mismatch",
                    "RECV: пакет с неверным pairing_key — отклонён "
                    f"(наш ключ: {len(expected_key)} симв., в пакете: {len(got_key)} симв.)"
                )
                return

            if packet_type == "activity":
                self._process_activity(data)

            elif packet_type == "message":
                self._process_message(data)

            elif packet_type == "delivery_ack":
                self._handle_delivery_ack(data.get("msg_uid"))

            elif packet_type == "read_receipt":
                self._process_read_receipt(data)

            elif packet_type == "heart":
                self._process_heart(data)

            elif packet_type == "typing":
                self._process_typing(data)

            elif packet_type == "partner_offline":
                self._process_partner_offline(data)

            else:
                _log_throttled(
                    "unknown_packet_type",
                    f"RECV: неизвестный тип пакета: {packet_type!r}"
                )

        except Exception as e:
            _log_throttled(
                "bad_packet",
                f"RECV: не удалось разобрать пакет ({type(e).__name__}: {e}), "
                f"raw={raw[:200]!r}"
            )


    def _process_activity(self, data):
        self._partner_supports_e2e = bool(data.get("supports_e2e", False))
        is_cached_offline = bool(data.get("cached_offline", False))
        if data.get("enc_v") == 1 and data.get("enc_payload"):
            pairing_key = (load_settings().get("pairing_key") or "").strip()
            from core.crypto import decrypt_json
            dec = decrypt_json(data.get("enc_payload"), pairing_key)
            if dec is None:
                _log_throttled("e2e_act_dec_fail", "CRYPTO: не удалось расшифровать activity от партнёра")
                return
            data = dict(data)
            data["title"] = dec.get("title", "")
            data["extra_info"] = dec.get("extra_info")
            data["history"] = dec.get("history", [])

        with self._lock:
            if data.get("avatar_unchanged") and not data.get("avatar") and self.partner_data and self.partner_data.get("avatar"):
                data = dict(data)
                data["avatar"] = self.partner_data.get("avatar")
            self.partner_data = data

        self._last_server_packet = time.time()
        if is_cached_offline:
            _log(f"RECV: загружена последняя сохранённая активность партнёра ({data.get('app') or '—'}) [офлайн-кэш]")
            return

        self._last_seen = time.time()

        partner_name = data.get("name") or "Партнёр"
        app = data.get("app") or "—"
        _log_throttled(
            f"recv_act_{partner_name}",
            f"RECV: активность партнёра {partner_name} ({app})",
            min_interval=60
        )

        for cb in self._on_partner_update:
            try:
                cb(data)
            except Exception:
                pass

    def _process_read_receipt(self, data):
        s = load_settings()
        my_dev = (s.get("device_id") or "").strip()
        sender_dev = (data.get("device_id") or "").strip()
        if my_dev and sender_dev and my_dev == sender_dev:
            return
        up_to_uid = data.get("up_to_uid")
        try:
            updated_uids = self.chat.mark_read_outgoing(up_to_uid)
        except Exception:
            updated_uids = []
        if updated_uids:
            _log(f"MSG: партнёр прочитал {len(updated_uids)} сообщ.")
            for uid in updated_uids:
                for cb in list(self._on_delivery):
                    try:
                        cb(uid, 2)
                    except TypeError:
                        pass
                    except Exception:
                        pass


    def _process_message(self, data):
        if not data.get("offline_queued"):
            self._last_seen = time.time()
        # Защита от эха: если сообщение пришло от нашего же устройства (например оффлайн буфер)
        s = load_settings()
        my_dev = (s.get("device_id") or "").strip()
        sender_dev = (data.get("device_id") or "").strip()
        if my_dev and sender_dev and my_dev == sender_dev:
            return

        if data.get("enc_v") == 1 and data.get("enc_payload"):
            pairing_key = (s.get("pairing_key") or "").strip()
            from core.crypto import decrypt_json
            dec = decrypt_json(data.get("enc_payload"), pairing_key)
            if dec is None:
                _log_throttled("e2e_msg_dec_fail", "CRYPTO: не удалось расшифровать входящее сообщение")
                return
            data = dict(data)
            data["text"] = dec.get("text", "")
            data["reply_sender"] = dec.get("reply_sender")
            data["reply_text"] = dec.get("reply_text")
            data["sticker"] = dec.get("sticker")

        self._msgs_received += 1
        text = data.get("text", "")[:1000]
        sticker = data.get("sticker")
        _log(f"MSG: получено сообщение от {data.get('sender') or 'Партнёр'} ({len(text)} симв., sticker={sticker})")
        added = self.chat.add_message(
            sender=data.get("sender") or "Партнёр",
            text=text,
            incoming=True,
            msg_uid=data.get("msg_uid"),
            reply_to_uid=data.get("reply_to_uid"),
            reply_sender=data.get("reply_sender"),
            reply_text=(data.get("reply_text") or "")[:300] or None,
            sticker=sticker,
        )
        msg_uid = data.get("msg_uid")
        if msg_uid and self._client_socket is not None:
            try:
                self._send_raw(self._client_socket, {
                    "type": "delivery_ack",
                    "pairing_key": (s.get("pairing_key") or "").strip(),
                    "device_id": my_dev,
                    "msg_uid": msg_uid,
                })
            except Exception:
                pass
        if added is None:
            _log(f"MSG: дубликат сообщения (uid={data.get('msg_uid', '')[:8]}...) пропущен")
            return

        for cb in self._on_message:
            try:
                cb(data)
            except Exception:
                pass

    def _process_typing(self, data):
        self._last_seen = time.time()
        my_dev = (load_settings().get("device_id") or "").strip()
        if my_dev and data.get("device_id") == my_dev:
            return
        is_typing = bool(data.get("is_typing", False))
        for cb in list(self._on_typing):
            try:
                cb(is_typing)
            except Exception as e:
                _log(f"TYPING: ошибка в обработчике on_typing: {e}")

    def _process_heart(self, data):
        self._last_seen = time.time()
        now = time.time()
        if now - getattr(self, "_last_heart_received_at", 0) < 1.0:
            _log("HEART: входящее сердечко пропущено — спам-фильтр (слишком частые сигналы)")
            return
        self._last_heart_received_at = now
        sender = data.get("sender") or "Партнёр"
        _log(f"HEART: получено сердечко от {sender}")
        for cb in list(self._on_heart):
            try:
                cb(data)
            except Exception as e:
                _log(f"HEART: ошибка в обработчике on_heart: {e}")

    def _process_partner_offline(self, data):
        _log("RELAY: сервер сообщил, что партнёр отключился")
        # Сбрасываем last_seen, чтобы _watch_connection зафиксировал оффлайн
        self._last_seen = 0
    
    def _set_connected(self, val):
        # Оставлено для обратной совместимости, если что-то извне ещё
        # дёргает этот метод напрямую — но основная логика теперь в
        # _watch_connection() выше, основанной на _last_seen.
        if self._connected != val:
            self._connected = val
            for cb in self._on_status_change:
                try: cb(val)
                except Exception: pass
