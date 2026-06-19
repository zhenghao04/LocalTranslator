# -*- coding: utf-8 -*-
"""A tiny Windows popup translator.

Run this file, keep it in the background, then press Alt+、 to show the
translator. The app detects Chinese vs English input and translates in the
opposite direction.
"""

from __future__ import annotations

import ctypes
import html
import json
import os
import queue
import re
import sqlite3
import subprocess
import sys
import threading
import time
import tkinter as tk
from ctypes import wintypes
from pathlib import Path
from tkinter import ttk
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


APP_NAME = "Quick Translator"
HOTKEY_LABEL = "Alt+、"
TRANSLATE_ENDPOINT = "https://api.mymemory.translated.net/get"
GOOGLE_TRANSLATE_ENDPOINT = "https://translate.googleapis.com/translate_a/single"
TRANSLATE_LIMIT = 4500
HOTKEY_DEBOUNCE_SECONDS = 0.45
BASE_DIR = Path(__file__).resolve().parent
DICTIONARY_DB_PATH = BASE_DIR / "data" / "translator_dictionary.sqlite3"
TRANSLATION_CACHE_DB_PATH = BASE_DIR / "data" / "translation_cache.sqlite3"
DICTIONARY_LOOKUP_LIMIT = 8
OFFLINE_VENV_PYTHON = BASE_DIR / ".venv-argos" / "Scripts" / "python.exe"
OFFLINE_WORKER_SCRIPT = BASE_DIR / "offline_translate_worker.py"
GOOGLE_TIMEOUT_SECONDS = 12
MYMEMORY_TIMEOUT_SECONDS = 8
OFFLINE_TIMEOUT_SECONDS = 45
ENABLE_OFFLINE_TRANSLATION = False
ENABLE_MYMEMORY_FALLBACK = False

IS_WINDOWS = os.name == "nt"

if IS_WINDOWS:
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    WH_KEYBOARD_LL = 13
    HC_ACTION = 0
    WM_KEYDOWN = 0x0100
    WM_SYSKEYDOWN = 0x0104
    WM_QUIT = 0x0012
    SW_RESTORE = 9
    VK_MENU = 0x12
    VK_OEM_5 = 0xDC
    VK_OEM_2 = 0xBF
    VK_OEM_102 = 0xE2
    VK_C = 0x43
    VK_CONTROL = 0x11
    KEYEVENTF_KEYUP = 0x0002

    HOTKEY_TRIGGER_KEYS = {VK_OEM_5, VK_OEM_2, VK_OEM_102}

    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    class MSG(ctypes.Structure):
        _fields_ = [
            ("hwnd", ctypes.c_void_p),
            ("message", ctypes.c_uint),
            ("wParam", ctypes.c_void_p),
            ("lParam", ctypes.c_void_p),
            ("time", ctypes.c_uint),
            ("pt", POINT),
        ]

    class KBDLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [
            ("vkCode", wintypes.DWORD),
            ("scanCode", wintypes.DWORD),
            ("flags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", wintypes.WPARAM),
        ]

    LOW_LEVEL_KEYBOARD_PROC = ctypes.WINFUNCTYPE(
        wintypes.LPARAM,
        ctypes.c_int,
        wintypes.WPARAM,
        wintypes.LPARAM,
    )

    user32.SetWindowsHookExW.argtypes = [
        ctypes.c_int,
        LOW_LEVEL_KEYBOARD_PROC,
        wintypes.HINSTANCE,
        wintypes.DWORD,
    ]
    user32.SetWindowsHookExW.restype = wintypes.HHOOK
    user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    user32.CallNextHookEx.restype = wintypes.LPARAM
    user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
    user32.UnhookWindowsHookEx.restype = wintypes.BOOL
    user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    user32.GetMessageW.restype = wintypes.BOOL
    user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
    user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    kernel32.GetCurrentThreadId.restype = wintypes.DWORD
    kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE
else:
    user32 = None
    kernel32 = None


def has_cjk(text: str) -> bool:
    for char in text:
        code = ord(char)
        if (
            0x4E00 <= code <= 0x9FFF
            or 0x3400 <= code <= 0x4DBF
            or 0x20000 <= code <= 0x2A6DF
            or 0x2A700 <= code <= 0x2B73F
            or 0x2B740 <= code <= 0x2B81F
            or 0x2B820 <= code <= 0x2CEAF
        ):
            return True
    return False


def detect_language_pair(text: str) -> tuple[str, str, str]:
    """Return source language, target language, and a display label."""
    if has_cjk(text):
        return "zh-CN", "en", "中文 -> English"
    return "en", "zh-CN", "English -> 中文"


def translate_with_mymemory(text: str, source: str, target: str) -> str:
    clipped = text[:TRANSLATE_LIMIT]
    params = urlencode({"q": clipped, "langpair": f"{source}|{target}"})
    request = Request(
        f"{TRANSLATE_ENDPOINT}?{params}",
        headers={"User-Agent": "QuickTranslator/1.0"},
    )

    with urlopen(request, timeout=MYMEMORY_TIMEOUT_SECONDS) as response:
        payload = json.loads(response.read().decode("utf-8", errors="replace"))

    response_data = payload.get("responseData") or {}
    translated = response_data.get("translatedText")
    if not translated:
        matches = payload.get("matches") or []
        if matches:
            translated = matches[0].get("translation")

    if not translated:
        message = payload.get("responseDetails") or "Translation service returned no text."
        raise RuntimeError(str(message))

    return html.unescape(str(translated)).strip()


def translate_with_google(text: str, source: str, target: str) -> str:
    clipped = text[:TRANSLATE_LIMIT]
    params = urlencode(
        {
            "client": "gtx",
            "sl": source,
            "tl": target,
            "dt": "t",
            "q": clipped,
        }
    )
    request = Request(
        f"{GOOGLE_TRANSLATE_ENDPOINT}?{params}",
        headers={"User-Agent": "QuickTranslator/1.0"},
    )

    with urlopen(request, timeout=GOOGLE_TIMEOUT_SECONDS) as response:
        payload = json.loads(response.read().decode("utf-8", errors="replace"))

    translated_parts = []
    for part in payload[0] if payload else []:
        if part and part[0]:
            translated_parts.append(str(part[0]))

    translated = "".join(translated_parts).strip()
    if not translated:
        raise RuntimeError("Google translation endpoint returned no text.")
    return html.unescape(translated)


def translate_text_with_engine(text: str, source: str, target: str) -> tuple[str, str]:
    errors = []
    providers = [("Google 在线翻译", translate_with_google)]
    if ENABLE_MYMEMORY_FALLBACK:
        providers.append(("MyMemory 在线翻译", translate_with_mymemory))

    for label, provider in providers:
        try:
            return provider(text, source, target), label
        except Exception as exc:
            errors.append(f"{provider.__name__}: {exc}")
    raise RuntimeError("；".join(errors))


def translate_text(text: str, source: str, target: str) -> str:
    translated, _engine = translate_text_with_engine(text, source, target)
    return translated


class LocalDictionary:
    def __init__(self, db_path: Path = DICTIONARY_DB_PATH) -> None:
        self.db_path = db_path
        self.available = db_path.exists()
        self.summary = "词库未安装"
        if self.available:
            self.summary = self._load_summary()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _load_summary(self) -> str:
        try:
            with self._connect() as conn:
                rows = dict(conn.execute("SELECT key, value FROM meta").fetchall())
            ecdict_count = int(rows.get("ecdict_entries", "0"))
            cedict_count = int(rows.get("cedict_entries", "0"))
            return f"词库已加载：ECDICT {ecdict_count:,} 条，CC-CEDICT {cedict_count:,} 条"
        except Exception:
            self.available = False
            return "词库读取失败"

    def lookup(self, text: str, source_lang: str, limit: int = DICTIONARY_LOOKUP_LIMIT) -> list[sqlite3.Row]:
        if not self.available:
            return []

        candidates = self._candidate_terms(text, source_lang)
        if not candidates:
            return []

        placeholders = ",".join("?" for _ in candidates)
        params = [self._dictionary_lang(source_lang), *candidates]
        sql = f"""
            SELECT source, lang, term, reading, definition
            FROM entries
            WHERE lang = ? AND normalized IN ({placeholders})
            ORDER BY length(term) DESC, rank ASC, source ASC
            LIMIT ?
        """

        try:
            with self._connect() as conn:
                return list(conn.execute(sql, [*params, limit]).fetchall())
        except Exception:
            return []

    def format_entries(self, entries: list[sqlite3.Row]) -> str:
        if not entries:
            return ""

        lines = ["词库依据"]
        seen = set()
        index = 1
        for entry in entries:
            key = (entry["source"], entry["term"], entry["definition"])
            if key in seen:
                continue
            seen.add(key)

            reading = f" [{entry['reading']}]" if entry["reading"] else ""
            definition = self._shorten_definition(entry["definition"])
            lines.append(f"{index}. {entry['term']}{reading}：{definition} ({entry['source']})")
            index += 1

        return "\n".join(lines)

    def _candidate_terms(self, text: str, source_lang: str) -> list[str]:
        text = text.strip()
        if not text:
            return []

        if self._dictionary_lang(source_lang) == "en":
            return self._english_candidates(text)
        return self._chinese_candidates(text)

    @staticmethod
    def _dictionary_lang(source_lang: str) -> str:
        return "zh-CN" if source_lang.startswith("zh") else "en"

    @staticmethod
    def _normalize_english(text: str) -> str:
        return re.sub(r"\s+", " ", text.strip().lower())

    def _english_candidates(self, text: str) -> list[str]:
        candidates = []
        whole = self._normalize_english(text)
        words = re.findall(r"[A-Za-z][A-Za-z'-]*", text)

        if whole and len(words) <= 6:
            candidates.append(whole)

        for word in words[:16]:
            normalized = self._normalize_english(word)
            if normalized:
                candidates.append(normalized)

        return self._dedupe(candidates)

    def _chinese_candidates(self, text: str) -> list[str]:
        compact = "".join(re.findall(r"[\u3400-\u9fff]+", text))[:80]
        candidates = []
        if not compact:
            return candidates

        if len(compact) <= 16:
            candidates.append(compact)

        max_len = min(8, len(compact))
        for size in range(max_len, 1, -1):
            for index in range(0, len(compact) - size + 1):
                candidates.append(compact[index : index + size])
                if len(candidates) >= 80:
                    return self._dedupe(candidates)

        return self._dedupe(candidates)

    @staticmethod
    def _dedupe(values: list[str]) -> list[str]:
        seen = set()
        result = []
        for value in values:
            if value not in seen:
                seen.add(value)
                result.append(value)
        return result

    @staticmethod
    def _shorten_definition(text: str, limit: int = 180) -> str:
        text = text.replace("\\n", "; ")
        parts = []
        for part in text.split(";"):
            part = part.strip()
            if not part or part.startswith("CL:"):
                continue
            parts.append(part)
        text = "; ".join(parts)
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) <= limit:
            return text
        return text[: limit - 1].rstrip() + "..."


class TranslationCache:
    def __init__(self, db_path: Path = TRANSLATION_CACHE_DB_PATH) -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        self._ready = False
        self._init_database()

    def _init_database(self) -> None:
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS translations (
                        source TEXT NOT NULL,
                        target TEXT NOT NULL,
                        text TEXT NOT NULL,
                        translated TEXT NOT NULL,
                        engine TEXT NOT NULL,
                        updated_at INTEGER NOT NULL,
                        PRIMARY KEY (source, target, text)
                    )
                    """
                )
            self._ready = True
        except Exception:
            self._ready = False

    def get(self, text: str, source: str, target: str) -> tuple[str, str] | None:
        if not self._ready:
            return None
        try:
            with self._lock, sqlite3.connect(self.db_path) as conn:
                row = conn.execute(
                    """
                    SELECT translated, engine
                    FROM translations
                    WHERE source = ? AND target = ? AND text = ?
                    """,
                    (source, target, text),
                ).fetchone()
            if row:
                return str(row[0]), str(row[1])
        except Exception:
            return None
        return None

    def set(self, text: str, source: str, target: str, translated: str, engine: str) -> None:
        if not self._ready or not translated.strip():
            return
        try:
            with self._lock, sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO translations(source, target, text, translated, engine, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(source, target, text) DO UPDATE SET
                        translated = excluded.translated,
                        engine = excluded.engine,
                        updated_at = excluded.updated_at
                    """,
                    (source, target, text, translated, engine, int(time.time())),
                )
        except Exception:
            pass


class OfflineTranslatorClient:
    def __init__(
        self,
        python_path: Path = OFFLINE_VENV_PYTHON,
        worker_script: Path = OFFLINE_WORKER_SCRIPT,
        enabled: bool = ENABLE_OFFLINE_TRANSLATION,
    ) -> None:
        self.python_path = python_path
        self.worker_script = worker_script
        self.enabled = enabled
        self.process: subprocess.Popen | None = None
        self.response_queue: queue.Queue[dict] = queue.Queue()
        self.lock = threading.Lock()
        self.available = enabled and python_path.exists() and worker_script.exists()
        self.ready = False
        if not enabled:
            self.summary = "离线整句翻译已关闭"
        else:
            self.summary = "离线整句翻译可用，首次翻译会加载模型" if self.available else "离线整句翻译未安装"

    def translate(self, text: str, source: str, target: str) -> str:
        if not self.available:
            raise RuntimeError(self.summary)
        with self.lock:
            self._ensure_worker()
            request = {
                "text": text[:TRANSLATE_LIMIT],
                "source": self._normalize_code(source),
                "target": self._normalize_code(target),
            }
            assert self.process is not None and self.process.stdin is not None
            self.process.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
            self.process.stdin.flush()
            response = self.response_queue.get(timeout=OFFLINE_TIMEOUT_SECONDS)
            if response.get("ok"):
                translated = str(response.get("translated") or "").strip()
                if translated:
                    return translated
            raise RuntimeError(str(response.get("error") or "离线翻译没有返回结果"))

    def stop(self) -> None:
        with self.lock:
            if self.process and self.process.poll() is None:
                try:
                    if self.process.stdin:
                        self.process.stdin.write(json.dumps({"quit": True}) + "\n")
                        self.process.stdin.flush()
                except Exception:
                    pass
                try:
                    self.process.terminate()
                except Exception:
                    pass
            self.process = None
            self.ready = False

    def warm_up(self) -> None:
        if not self.available:
            return
        with self.lock:
            self._ensure_worker()

    def _ensure_worker(self) -> None:
        if self.process and self.process.poll() is None and self.ready:
            return

        creationflags = 0
        if IS_WINDOWS:
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        self.process = subprocess.Popen(
            [str(self.python_path), str(self.worker_script)],
            cwd=str(BASE_DIR),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=creationflags,
        )
        self.ready = False
        threading.Thread(target=self._read_stdout, daemon=True).start()

        response = self.response_queue.get(timeout=OFFLINE_TIMEOUT_SECONDS)
        if response.get("ready"):
            pairs = response.get("pairs") or []
            self.ready = True
            self.summary = f"离线整句翻译已启用：{', '.join(pairs) or 'Argos'}"
            return

        raise RuntimeError(str(response.get("error") or "离线翻译 worker 启动失败"))

    def _read_stdout(self) -> None:
        if not self.process or not self.process.stdout:
            return
        for line in self.process.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                payload = {"ok": False, "error": line}
            self.response_queue.put(payload)

    @staticmethod
    def _normalize_code(code: str) -> str:
        if code.startswith("zh"):
            return "zh"
        return code


class LowLevelHotkeyListener:
    """Listen for the global popup hotkey without relying on Tk's message loop."""

    def __init__(self, callback) -> None:
        self.callback = callback
        self.thread: threading.Thread | None = None
        self.thread_id = 0
        self.hook_handle = None
        self.ready_event = threading.Event()
        self.stop_event = threading.Event()
        self.last_triggered_at = 0.0
        self._callback_proc = None

    def start(self) -> bool:
        if not IS_WINDOWS:
            return False

        self.thread = threading.Thread(target=self._run_message_loop, name="HotkeyListener", daemon=True)
        self.thread.start()
        self.ready_event.wait(timeout=2)
        return bool(self.hook_handle)

    def stop(self) -> None:
        if not IS_WINDOWS:
            return

        self.stop_event.set()
        if self.thread_id:
            user32.PostThreadMessageW(self.thread_id, WM_QUIT, 0, 0)
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1)

    def _run_message_loop(self) -> None:
        self.thread_id = int(kernel32.GetCurrentThreadId())
        self._callback_proc = LOW_LEVEL_KEYBOARD_PROC(self._handle_keyboard_event)
        module_handle = kernel32.GetModuleHandleW(None)
        self.hook_handle = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._callback_proc, module_handle, 0)
        self.ready_event.set()

        if not self.hook_handle:
            return

        msg = MSG()
        try:
            while not self.stop_event.is_set():
                result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if result == 0 or result == -1:
                    break
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            if self.hook_handle:
                user32.UnhookWindowsHookEx(self.hook_handle)
                self.hook_handle = None

    def _handle_keyboard_event(self, n_code: int, w_param: int, l_param: int):
        if n_code == HC_ACTION and w_param in (WM_KEYDOWN, WM_SYSKEYDOWN):
            keyboard = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            if int(keyboard.vkCode) in HOTKEY_TRIGGER_KEYS and self._alt_is_down():
                now = time.monotonic()
                if now - self.last_triggered_at >= HOTKEY_DEBOUNCE_SECONDS:
                    self.last_triggered_at = now
                    try:
                        self.callback()
                    except Exception:
                        pass
                return 1

        return user32.CallNextHookEx(self.hook_handle, n_code, w_param, l_param)

    @staticmethod
    def _alt_is_down() -> bool:
        return bool(user32.GetAsyncKeyState(VK_MENU) & 0x8000)


class TranslatorApp:
    def __init__(self, start_hidden: bool = False) -> None:
        self.root = tk.Tk()
        if start_hidden:
            self.root.withdraw()

        self.root.title(APP_NAME)
        self.root.geometry("620x520")
        self.root.minsize(460, 420)

        self.status_text = tk.StringVar(value="正在启动...")
        self.direction_text = tk.StringVar(value="输入文字后自动识别方向")
        self.hotkey_registered = False
        self.hotkey_listener: LowLevelHotkeyListener | None = None
        self.hotkey_queue: queue.Queue[str] = queue.Queue()
        self.pending_job: str | None = None
        self.last_submitted_text = ""
        self.translation_token = 0
        self.suppress_input_modified = False
        self.result_queue: queue.Queue[dict] = queue.Queue()
        self.is_translating = False
        self.dictionary = LocalDictionary()
        self.translation_cache = TranslationCache()
        self.offline_translator = OfflineTranslatorClient()

        self._build_ui()
        self._bind_events()

        self.hotkey_registered = self._register_hotkey()
        if self.hotkey_registered:
            self.status_text.set(f"快捷键 {HOTKEY_LABEL} 已启用；{self.dictionary.summary}；{self.offline_translator.summary}。")
        else:
            self.status_text.set(f"全局快捷键未启用；{self.dictionary.summary}；{self.offline_translator.summary}。")

        self._poll_hotkey_events()
        self._poll_results()
        self.root.after(1200, self._start_offline_warmup)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_window)

    def _build_ui(self) -> None:
        self.root.configure(bg="#f4f1ec")

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Shell.TFrame", background="#f4f1ec")
        style.configure("Panel.TFrame", background="#ffffff")
        style.configure("Title.TLabel", background="#f4f1ec", foreground="#191919", font=("Segoe UI", 18, "bold"))
        style.configure("Body.TLabel", background="#f4f1ec", foreground="#4c4c4c", font=("Segoe UI", 10))
        style.configure("Panel.TLabel", background="#ffffff", foreground="#2a2a2a", font=("Segoe UI", 10, "bold"))
        style.configure("Hint.TLabel", background="#ffffff", foreground="#6b6b6b", font=("Segoe UI", 9))
        style.configure("Status.TLabel", background="#f4f1ec", foreground="#555555", font=("Segoe UI", 9))
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"), padding=(12, 7))
        style.configure("Tool.TButton", font=("Segoe UI", 9), padding=(10, 6))

        outer = ttk.Frame(self.root, padding=18, style="Shell.TFrame")
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer, style="Shell.TFrame")
        header.pack(fill="x")

        title_wrap = ttk.Frame(header, style="Shell.TFrame")
        title_wrap.pack(side="left", fill="x", expand=True)
        ttk.Label(title_wrap, text="快捷翻译", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            title_wrap,
            text=f"{HOTKEY_LABEL} 呼出；选中文字时会尝试自动带入",
            style="Body.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        ttk.Button(header, text="隐藏", command=self.hide_window, style="Tool.TButton").pack(side="right", padx=(8, 0))
        ttk.Button(header, text="退出", command=self.quit, style="Tool.TButton").pack(side="right")

        panel = ttk.Frame(outer, padding=14, style="Panel.TFrame")
        panel.pack(fill="both", expand=True, pady=(16, 10))

        top_bar = ttk.Frame(panel, style="Panel.TFrame")
        top_bar.pack(fill="x", pady=(0, 8))
        ttk.Label(top_bar, textvariable=self.direction_text, style="Panel.TLabel").pack(side="left")
        ttk.Button(top_bar, text="交换", command=self.swap_text, style="Tool.TButton").pack(side="right", padx=(8, 0))
        ttk.Button(top_bar, text="复制译文", command=self.copy_output, style="Tool.TButton").pack(side="right")

        ttk.Label(panel, text="输入", style="Hint.TLabel").pack(anchor="w")
        input_frame = ttk.Frame(panel, style="Panel.TFrame")
        input_frame.pack(fill="both", expand=True, pady=(4, 12))
        self.input_text = tk.Text(
            input_frame,
            height=7,
            wrap="word",
            undo=True,
            font=("Segoe UI", 11),
            relief="flat",
            padx=10,
            pady=10,
            bg="#fafafa",
            fg="#171717",
            insertbackground="#171717",
            selectbackground="#b7d7ff",
        )
        self.input_text.pack(side="left", fill="both", expand=True)
        input_scroll = ttk.Scrollbar(input_frame, command=self.input_text.yview)
        input_scroll.pack(side="right", fill="y")
        self.input_text.configure(yscrollcommand=input_scroll.set)

        action_bar = ttk.Frame(panel, style="Panel.TFrame")
        action_bar.pack(fill="x", pady=(0, 12))
        ttk.Button(action_bar, text="立即翻译", command=self.translate_now, style="Accent.TButton").pack(side="left")
        ttk.Button(action_bar, text="清空", command=self.clear_all, style="Tool.TButton").pack(side="left", padx=(8, 0))
        ttk.Button(action_bar, text="粘贴", command=self.paste_input, style="Tool.TButton").pack(side="left", padx=(8, 0))

        ttk.Label(panel, text="词库依据 / 译文", style="Hint.TLabel").pack(anchor="w")
        output_frame = ttk.Frame(panel, style="Panel.TFrame")
        output_frame.pack(fill="both", expand=True, pady=(4, 0))
        self.output_text = tk.Text(
            output_frame,
            height=7,
            wrap="word",
            font=("Segoe UI", 11),
            relief="flat",
            padx=10,
            pady=10,
            bg="#f7fbf9",
            fg="#111111",
            insertbackground="#111111",
            selectbackground="#b7d7ff",
        )
        self.output_text.pack(side="left", fill="both", expand=True)
        output_scroll = ttk.Scrollbar(output_frame, command=self.output_text.yview)
        output_scroll.pack(side="right", fill="y")
        self.output_text.configure(yscrollcommand=output_scroll.set)
        self.output_text.configure(state="disabled")

        ttk.Label(outer, textvariable=self.status_text, style="Status.TLabel").pack(anchor="w")

    def _bind_events(self) -> None:
        self.input_text.bind("<KeyRelease>", self._schedule_translation)
        self.input_text.bind("<<Modified>>", self._on_input_modified)
        self.root.bind("<Escape>", lambda _event: self.hide_window())
        self.root.bind("<Control-Return>", lambda _event: self.translate_now())
        self.root.bind("<Control-l>", lambda _event: self.clear_all())

    def _on_input_modified(self, _event: tk.Event | None = None) -> None:
        if not self.input_text.edit_modified():
            return
        self.input_text.edit_modified(False)
        if self.suppress_input_modified:
            return
        self._schedule_translation()

    def _register_hotkey(self) -> bool:
        if not IS_WINDOWS:
            return False
        self.hotkey_listener = LowLevelHotkeyListener(lambda: self.hotkey_queue.put("hotkey"))
        return self.hotkey_listener.start()

    def _unregister_hotkey(self) -> None:
        if self.hotkey_listener:
            self.hotkey_listener.stop()
            self.hotkey_listener = None
        self.hotkey_registered = False

    def _poll_hotkey_events(self) -> None:
        try:
            while True:
                self.hotkey_queue.get_nowait()
                self.on_hotkey()
        except queue.Empty:
            pass
        self.root.after(80, self._poll_hotkey_events)

    def _poll_results(self) -> None:
        try:
            while True:
                result = self.result_queue.get_nowait()
                text = str(result.get("text", ""))
                token = int(result.get("token") or -1)
                if text != self.last_submitted_text or token != self.translation_token:
                    continue

                self.is_translating = False
                output = str(result.get("output", ""))
                status = str(result.get("status", ""))
                if output:
                    self._set_output(output)
                if status:
                    self.status_text.set(status)

                if result.get("partial"):
                    self.is_translating = True
                    continue

                error = result.get("error")
                dictionary_hits = int(result.get("dictionary_hits") or 0)
                engine = str(result.get("engine") or "")
                if error:
                    self.status_text.set(str(error))
                else:
                    if dictionary_hits:
                        self.status_text.set(f"已翻译 {len(text)} 个字符；词库命中 {dictionary_hits} 条；来源：{engine}。")
                    else:
                        self.status_text.set(f"已翻译 {len(text)} 个字符；来源：{engine}。")
        except queue.Empty:
            pass
        self.root.after(100, self._poll_results)

    def _start_offline_warmup(self) -> None:
        if not self.offline_translator.available:
            return
        threading.Thread(target=self._warm_up_offline_translator, daemon=True).start()

    def _warm_up_offline_translator(self) -> None:
        try:
            self.offline_translator.warm_up()
        except Exception:
            pass

    def on_hotkey(self) -> None:
        self.status_text.set("正在读取选中文字...")
        self._capture_after_hotkey_release()

    def _capture_after_hotkey_release(self, attempts: int = 0) -> None:
        if IS_WINDOWS and self._hotkey_keys_are_down() and attempts < 15:
            self.root.after(40, lambda: self._capture_after_hotkey_release(attempts + 1))
            return

        before_sequence = self._clipboard_sequence()
        self._send_ctrl_c()
        self.root.after(180, lambda: self._finish_hotkey_capture(before_sequence))

    def _finish_hotkey_capture(self, before_sequence: int | None) -> None:
        captured = ""
        after_sequence = self._clipboard_sequence()
        if before_sequence is not None and after_sequence is not None and after_sequence != before_sequence:
            captured = self._clipboard_get_text().strip()

        self.show_window()
        if captured:
            self._replace_input(captured)
            self.translate_now()
        else:
            self.input_text.focus_set()

    def show_window(self) -> None:
        self.root.deiconify()
        self.root.state("normal")
        self.root.lift()
        self.root.attributes("-topmost", True)
        self._center_window()
        self._force_foreground_window()
        self.root.after(80, self._force_foreground_window)
        self.root.after(600, lambda: self.root.attributes("-topmost", False))
        self.input_text.focus_set()

    def _force_foreground_window(self) -> None:
        if not IS_WINDOWS:
            return
        try:
            hwnd = wintypes.HWND(self.root.winfo_id())
            user32.ShowWindow(hwnd, SW_RESTORE)
            user32.SetForegroundWindow(hwnd)
            self.root.lift()
            self.input_text.focus_force()
        except tk.TclError:
            pass

    def hide_window(self) -> None:
        self.root.withdraw()

    def quit(self) -> None:
        self._unregister_hotkey()
        self.offline_translator.stop()
        self.root.destroy()

    def _center_window(self) -> None:
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = max(0, (screen_width - width) // 2)
        y = max(0, (screen_height - height) // 3)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _schedule_translation(self, _event: tk.Event | None = None) -> None:
        if self.pending_job:
            self.root.after_cancel(self.pending_job)
        self.pending_job = self.root.after(650, self.translate_now)

    def translate_now(self) -> None:
        if self.pending_job:
            self.root.after_cancel(self.pending_job)
            self.pending_job = None

        text = self._current_input().strip()
        if not text:
            self.translation_token += 1
            self.last_submitted_text = ""
            self.direction_text.set("输入文字后自动识别方向")
            self._set_output("")
            self.status_text.set(f"快捷键 {HOTKEY_LABEL} 已启用；{self.dictionary.summary}；{self.offline_translator.summary}。")
            return

        source, target, label = detect_language_pair(text)
        self.direction_text.set(label)
        self.translation_token += 1
        token = self.translation_token
        self.last_submitted_text = text
        self.is_translating = True
        self.status_text.set("正在翻译...")

        thread = threading.Thread(
            target=self._translation_worker,
            args=(token, text, source, target),
            daemon=True,
        )
        thread.start()

    def _translation_worker(self, token: int, text: str, source: str, target: str) -> None:
        dictionary_entries = self.dictionary.lookup(text, source)
        dictionary_section = self.dictionary.format_entries(dictionary_entries)
        dictionary_hits = len(dictionary_entries)

        if dictionary_section:
            self.result_queue.put(
                {
                    "token": token,
                    "text": text,
                    "output": f"{dictionary_section}\n\n整句翻译\n正在翻译...",
                    "status": f"词库命中 {dictionary_hits} 条；正在整句翻译...",
                    "dictionary_hits": dictionary_hits,
                    "partial": True,
                }
            )

        cached = self.translation_cache.get(text, source, target)
        if cached and cached[1] == "Google 在线翻译":
            translated, cached_engine = cached
            output = self._compose_translation_output(dictionary_section, f"{cached_engine}（缓存）", translated)
            self.result_queue.put(
                {
                    "token": token,
                    "text": text,
                    "output": output,
                    "dictionary_hits": dictionary_hits,
                    "engine": f"{cached_engine}（缓存）",
                }
            )
            return

        offline_error = ""
        if self.offline_translator.available:
            try:
                translated = self.offline_translator.translate(text, source, target)
                if len(text) > TRANSLATE_LIMIT:
                    translated += f"\n\n[仅翻译前 {TRANSLATE_LIMIT} 个字符]"
                self.translation_cache.set(text, source, target, translated, "离线整句翻译")
                output = self._compose_translation_output(dictionary_section, "离线整句翻译", translated)
                self.result_queue.put(
                    {
                        "token": token,
                        "text": text,
                        "output": output,
                        "dictionary_hits": dictionary_hits,
                        "engine": "离线整句翻译",
                    }
                )
                return
            except Exception as exc:
                offline_error = f"离线翻译不可用：{exc}"

        try:
            translated, engine = translate_text_with_engine(text, source, target)
            if len(text) > TRANSLATE_LIMIT:
                translated += f"\n\n[仅翻译前 {TRANSLATE_LIMIT} 个字符]"
            if engine == "Google 在线翻译":
                self.translation_cache.set(text, source, target, translated, engine)
            output = self._compose_translation_output(dictionary_section, engine, translated)
            self.result_queue.put(
                {
                    "token": token,
                    "text": text,
                    "output": output,
                    "dictionary_hits": dictionary_hits,
                    "engine": engine,
                }
            )
        except HTTPError as exc:
            message = f"翻译服务返回 HTTP {exc.code}，请稍后重试。"
            if offline_error:
                message = f"{offline_error}；{message}"
            self.result_queue.put({"token": token, "text": text, "output": dictionary_section, "error": message, "dictionary_hits": dictionary_hits})
        except URLError:
            message = "无法连接翻译服务，请检查网络后重试。"
            if offline_error:
                message = f"{offline_error}；{message}"
            self.result_queue.put({"token": token, "text": text, "output": dictionary_section, "error": message, "dictionary_hits": dictionary_hits})
        except TimeoutError:
            message = "翻译超时，请稍后再试。"
            if offline_error:
                message = f"{offline_error}；{message}"
            self.result_queue.put({"token": token, "text": text, "output": dictionary_section, "error": message, "dictionary_hits": dictionary_hits})
        except Exception as exc:
            message = f"翻译失败：{exc}"
            if offline_error:
                message = f"{offline_error}；{message}"
            self.result_queue.put({"token": token, "text": text, "output": dictionary_section, "error": message, "dictionary_hits": dictionary_hits})

    @staticmethod
    def _compose_translation_output(dictionary_section: str, engine: str, translated: str) -> str:
        output_sections = []
        if dictionary_section:
            output_sections.append(dictionary_section)
        output_sections.append(f"{engine}\n{translated}")
        return "\n\n".join(output_sections)

    def _current_input(self) -> str:
        return self.input_text.get("1.0", "end-1c")

    def _replace_input(self, text: str) -> None:
        self.suppress_input_modified = True
        try:
            self.input_text.delete("1.0", "end")
            self.input_text.insert("1.0", text)
            self.input_text.edit_modified(False)
        finally:
            self.suppress_input_modified = False

    def _set_output(self, text: str) -> None:
        self.output_text.configure(state="normal")
        self.output_text.delete("1.0", "end")
        self.output_text.insert("1.0", text)
        self.output_text.configure(state="disabled")

    def clear_all(self) -> None:
        self._replace_input("")
        self._set_output("")
        self.direction_text.set("输入文字后自动识别方向")
        self.status_text.set("已清空。")
        self.input_text.focus_set()

    def paste_input(self) -> None:
        text = self._clipboard_get_text()
        if text:
            self._replace_input(text)
            self.translate_now()

    def copy_output(self) -> None:
        output = self.output_text.get("1.0", "end-1c").strip()
        if not output:
            self.status_text.set("没有可复制的译文。")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(output)
        self.status_text.set("译文已复制。")

    def swap_text(self) -> None:
        source_text = self._current_input().strip()
        output_text = self.output_text.get("1.0", "end-1c").strip()
        if not output_text:
            self.status_text.set("还没有译文可以交换。")
            return
        self._replace_input(output_text)
        self._set_output(source_text)
        self.translate_now()

    def _clipboard_get_text(self) -> str:
        try:
            return self.root.clipboard_get()
        except tk.TclError:
            return ""

    def _clipboard_sequence(self) -> int | None:
        if not IS_WINDOWS:
            return None
        try:
            return int(user32.GetClipboardSequenceNumber())
        except Exception:
            return None

    def _hotkey_keys_are_down(self) -> bool:
        if not IS_WINDOWS:
            return False
        keys = [VK_MENU, *HOTKEY_TRIGGER_KEYS]
        return any(user32.GetAsyncKeyState(key) & 0x8000 for key in keys)

    def _send_ctrl_c(self) -> None:
        if not IS_WINDOWS:
            return
        # Let the previously focused app receive Ctrl+C before this window appears.
        user32.keybd_event(VK_CONTROL, 0, 0, 0)
        user32.keybd_event(VK_C, 0, 0, 0)
        user32.keybd_event(VK_C, 0, KEYEVENTF_KEYUP, 0)
        user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.03)

    def run(self, start_hidden: bool = False) -> None:
        if start_hidden:
            self.hide_window()
        else:
            self.show_window()
        self.root.mainloop()


def main() -> int:
    start_hidden = "--hidden" in sys.argv[1:]
    app = TranslatorApp(start_hidden=start_hidden)
    app.run(start_hidden=start_hidden)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
