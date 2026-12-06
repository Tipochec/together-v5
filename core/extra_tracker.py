"""
Модуль расширенного отслеживания активности:
1. Медиаплееры (Яндекс Музыка, браузер и т.д.) через Windows SMTC.
2. Counter-Strike 2 (лобби, режим, раунд, карта, счёт) через официальный GSI (Game State Integration).
"""
import os
import sys
import json
import time
import atexit
import threading
import subprocess
from http.server import HTTPServer, BaseHTTPRequestHandler
from core.paths import data_path

# ── 1. Counter-Strike 2 GSI ──────────────────────────────────────────────────
CS2_GSI_PORT = 39728
_cs2_lock = threading.Lock()
_cs2_state = {
    "active": False,
    "activity": None,     # "menu", "playing"
    "map": None,          # "Mirage", "Dust II", etc.
    "mode": None,         # "competitive", "premier", etc.
    "round": None,        # 1..30
    "phase": None,        # "live", "warmup", "gameover", etc.
    "ct_score": 0,
    "t_score": 0,
    "last_seen": 0
}

MAP_NAMES = {
    "de_mirage": "Mirage",
    "de_dust2": "Dust II",
    "de_inferno": "Inferno",
    "de_nuke": "Nuke",
    "de_vertigo": "Vertigo",
    "de_ancient": "Ancient",
    "de_anubis": "Anubis",
    "de_overpass": "Overpass",
    "de_train": "Train",
    "cs_office": "Office",
    "cs_italy": "Italy",
}

def get_cs2_data():
    now = time.time()
    with _cs2_lock:
        if not _cs2_state["active"] or (now - _cs2_state["last_seen"] > 16):
            return None
        return {
            "activity": _cs2_state["activity"],
            "map": _cs2_state["map"],
            "mode": _cs2_state["mode"],
            "round": _cs2_state["round"],
            "phase": _cs2_state["phase"],
            "ct_score": _cs2_state["ct_score"],
            "t_score": _cs2_state["t_score"],
        }

def format_cs2_info():
    c = get_cs2_data()
    if not c:
        return None
    activity = c["activity"]
    if activity == "menu":
        return "🎮 CS2: В лобби"
    elif activity == "playing":
        m_name = c["map"] or "В матче"
        r_num = c["round"]
        phase = c["phase"]
        ct = c["ct_score"]
        t = c["t_score"]
        if phase == "warmup":
            return f"🎮 CS2: {m_name} (Разминка)"
        if r_num is not None:
            return f"🎮 CS2: {m_name} • Раунд {r_num} (CT {ct} : {t} T)"
        return f"🎮 CS2: {m_name}"
    return "🎮 CS2"

class _CS2GSIHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length < 0 or length > 1_048_576:
                self.send_response(413)
                self.end_headers()
                return
            raw = self.rfile.read(length).decode("utf-8", errors="ignore")
            data = json.loads(raw)
            player = data.get("player", {})
            map_data = data.get("map", {})
            activity = player.get("activity")  # "menu" or "playing"
            
            raw_map = map_data.get("name", "")
            friendly_map = MAP_NAMES.get(raw_map, raw_map.replace("de_", "").replace("cs_", "").capitalize())
            mode = map_data.get("mode")
            round_num = map_data.get("round")
            phase = map_data.get("phase")
            ct_score = map_data.get("team_ct", {}).get("score", 0)
            t_score = map_data.get("team_t", {}).get("score", 0)

            with _cs2_lock:
                _cs2_state["active"] = True
                _cs2_state["activity"] = activity or ("playing" if raw_map else "menu")
                _cs2_state["map"] = friendly_map if raw_map else None
                _cs2_state["mode"] = mode
                _cs2_state["round"] = round_num
                _cs2_state["phase"] = phase
                _cs2_state["ct_score"] = ct_score
                _cs2_state["t_score"] = t_score
                _cs2_state["last_seen"] = time.time()

            self.send_response(200)
            self.end_headers()
        except Exception:
            self.send_response(500)
            self.end_headers()

    def log_message(self, format, *args):
        # Подавляем консольный вывод HTTP-запросов
        pass

def _install_cs2_cfg():
    """Автоматически находит Steam-библиотеки и прописывает cfg-файл для CS2."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            steam_path, _ = winreg.QueryValueEx(key, "SteamPath")
        if not steam_path or not os.path.isdir(steam_path):
            return

        cfg_content = f'''"Together Integration"
{{
    "uri" "http://127.0.0.1:{CS2_GSI_PORT}"
    "timeout" "5.0"
    "buffer"  "0.1"
    "throttle" "0.5"
    "heartbeat" "10.0"
    "data"
    {{
        "provider"            "1"
        "map"                 "1"
        "round"               "1"
        "player_id"           "1"
        "player_state"        "1"
        "player_weapons"      "0"
        "player_match_stats"  "1"
    }}
}}
'''
        candidates = [
            os.path.join(steam_path, "steamapps", "common", "Counter-Strike Global Offensive", "game", "csgo", "cfg")
        ]
        vdf_path = os.path.join(steam_path, "steamapps", "libraryfolders.vdf")
        if os.path.isfile(vdf_path):
            try:
                with open(vdf_path, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if '"path"' in line.lower():
                            parts = line.split('"')
                            if len(parts) >= 4:
                                lib_dir = parts[3].replace(r"\\", os.sep).replace("/", os.sep)
                                cs2_dir = os.path.join(lib_dir, "steamapps", "common", "Counter-Strike Global Offensive", "game", "csgo", "cfg")
                                candidates.append(cs2_dir)
            except Exception:
                pass

        for cfg_dir in candidates:
            if os.path.isdir(cfg_dir):
                target_cfg = os.path.join(cfg_dir, "gamestate_integration_together.cfg")
                if not os.path.exists(target_cfg):
                    with open(target_cfg, "w", encoding="utf-8") as f:
                        f.write(cfg_content)
    except Exception:
        pass

class _ReusableHTTPServer(HTTPServer):
    allow_reuse_address = True


def _run_cs2_server():
    _install_cs2_cfg()
    try:
        server = _ReusableHTTPServer(("127.0.0.1", CS2_GSI_PORT), _CS2GSIHandler)
        server.serve_forever()
    except Exception:
        pass


# ── 2. Windows SMTC Media Tracker (Яндекс Музыка и другие) ────────────────────
_media_lock = threading.Lock()
_media_proc = None
_media_state = {
    "active": False,
    "app": None,
    "title": None,
    "artist": None,
    "status": None,       # "playing", "paused", "stopped"
    "last_seen": 0
}

def _cleanup_media_proc():
    global _media_proc
    if _media_proc and _media_proc.poll() is None:
        try:
            _media_proc.terminate()
        except Exception:
            pass

atexit.register(_cleanup_media_proc)

def get_media_data():
    now = time.time()
    with _media_lock:
        if not _media_state["active"] or (now - _media_state["last_seen"] > 15):
            return None
        title = (_media_state["title"] or "").strip()
        artist = (_media_state["artist"] or "").strip()
        status = _media_state["status"]
        if not title:
            return None
        return {
            "title": title,
            "artist": artist,
            "status": status,  # "playing" или "paused"
        }

def format_media_info():
    m = get_media_data()
    if not m:
        return None
    track = f"{m['artist']} — {m['title']}" if m.get("artist") else m["title"]
    if m["status"] == "playing":
        return f"🎵 {track}"
    elif m["status"] == "paused":
        return f"⏸ {track} (Пауза)"
    return None

_SMTC_PS_SCRIPT = r'''
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { 
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' 
}[0]

Function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}

[Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media, ContentType = WindowsRuntime] | Out-Null
[Windows.Media.Control.GlobalSystemMediaTransportControlsSession, Windows.Media, ContentType = WindowsRuntime] | Out-Null

try {
    $asyncOp = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()
    $mgr = Await $asyncOp ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager])
} catch {
    exit 1
}

while ($true) {
    try {
        $sessions = $mgr.GetSessions()
        $found = $null

        # Ищем ИСКЛЮЧИТЕЛЬНО Яндекс Музыку (играющую или на паузе)
        foreach ($s in $sessions) {
            $appId = ($s.SourceAppUserModelId -as [string])
            if ($appId -match '(?i)yandex|\u042F\u043D\u0434\u0435\u043A\u0441') {
                $found = $s
                break
            }
        }

        if ($found) {
            $props = Await ($found.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties])
            $info = $found.GetPlaybackInfo()
            $statusStr = switch ($info.PlaybackStatus) {
                4 { "playing" }
                5 { "paused" }
                3 { "paused" }
                default { $info.PlaybackStatus.ToString().ToLower() }
            }

            if (-not $props.Title) {
                $obj = @{ status = "idle" }
            } else {
                $obj = @{
                    app    = "yandex"
                    title  = $props.Title
                    artist = $props.Artist
                    status = if ($statusStr -eq "playing") { "playing" } else { "paused" }
                }
            }
        } else {
            $obj = @{ status = "idle" }
        }

        $jsonStr = ConvertTo-Json -Compress $obj
        [Console]::Out.WriteLine($jsonStr)
        [Console]::Out.Flush()
    } catch {
        [Console]::Out.WriteLine('{"status": "idle"}')
        [Console]::Out.Flush()
    }
    Start-Sleep -Milliseconds 1500
}
'''

def _run_media_worker():
    global _media_proc
    script_path = os.path.join(data_path(""), "media_stream.ps1")
    try:
        with open(script_path, "w", encoding="utf-8-sig") as f:
            f.write(_SMTC_PS_SCRIPT)
    except Exception:
        return

    CREATE_NO_WINDOW = 0x08000000
    while True:
        try:
            _media_proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                creationflags=CREATE_NO_WINDOW
            )

            while _media_proc.poll() is None:
                line = _media_proc.stdout.readline()
                if not line:
                    break
                line = line.strip()
                if not line or not line.startswith("{"):
                    continue
                try:
                    data = json.loads(line)
                    status = data.get("status")
                    with _media_lock:
                        if status in ("playing", "paused"):
                            _media_state["active"] = True
                            _media_state["app"] = data.get("app")
                            _media_state["title"] = data.get("title")
                            _media_state["artist"] = data.get("artist")
                            _media_state["status"] = status
                            _media_state["last_seen"] = time.time()
                        else:
                            _media_state["active"] = False
                            _media_state["status"] = "idle"
                except Exception:
                    pass
        except Exception:
            pass
        time.sleep(3)


# ── 3. Объединённая точка доступа ─────────────────────────────────────────────
_started = False

def start_extra_trackers():
    global _started
    if _started:
        return
    _started = True
    threading.Thread(target=_run_cs2_server, daemon=True).start()
    threading.Thread(target=_run_media_worker, daemon=True).start()

def get_extra_data():
    """
    Возвращает структурированный словарь дополнительной активности:
    {
        "music": { "title": "...", "artist": "...", "status": "playing" | "paused" } or None,
        "cs2": { "activity": "menu" | "playing", "map": "...", "round": ..., "phase": "...", "ct_score": ..., "t_score": ... } or None
    }
    Или None, если ничего не активно.
    """
    music = get_media_data()
    cs2 = get_cs2_data()
    if not music and not cs2:
        return None
    return {
        "music": music,
        "cs2": cs2,
    }

def get_extra_info():
    """
    Текстовый фоллбек:
    - только музыка: '🎵 LOURENZ — Мюли'
    - только CS2: '🎮 CS2: Mirage • Раунд 12 (CT 7 : 5 T)'
    - оба: '🎵 LOURENZ — Мюли — 🎮 CS2: Mirage • Раунд 12 (CT 7 : 5 T)'
    - ничего: None
    """
    music = format_media_info()
    cs2 = format_cs2_info()
    parts = []
    if music:
        parts.append(music)
    if cs2:
        parts.append(cs2)
    if parts:
        return " — ".join(parts)
    return None
