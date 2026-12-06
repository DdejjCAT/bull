# это пизда, модуль для bull на момент 06.12.2026 содержит в 3 раза больше строк чем сам bull сука

from __future__ import annotations

def print_red_logo():
    # ANSI код для ярко-красного цвета
    RED = "\033[91m"
    # ANSI код для сброса цвета
    RESET = "\033[0m"
    
    logo = r"""
▄▄▄▄    █    ██  ██▓     ██▓    
▓█████▄  ██  ▓██▒▓██▒    ▓██▒    
▒██▒ ▄██▓██  ▒██░▒██░    ▒██░    
▒██░█▀  ▓▓█  ░██░▒██░    ▒██░    
░▓█  ▀█▓▒▒█████▓ ░██████▒░██████▒
░▒▓███▀▒░▒▓▒ ▒ ▒ ░ ▒░▓  ░░ ▒░▓  ░
▒░▒   ░ ░░▒░ ░ ░ ░ ░ ▒  ░░ ░ ▒  ░
 ░    ░  ░░░ ░ ░   ░ ░     ░ ░   
 ░         ░         ░  ░    ░  ░
      ░                          

Best Undetect Legit Loader
Music module
by @error_kill

"""
    # Добавляем красный цвет в начало и сброс в конец
    print(RED + logo + RESET)

import argparse
import array
import copy
import ctypes
import json
import os
import queue
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import tkinter as tk
from collections import Counter
from ctypes import POINTER, byref, c_ubyte, c_uint32, c_ulong, c_ulonglong, c_void_p, c_wchar_p
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from tkinter import filedialog, messagebox, simpledialog
from typing import Callable, Optional

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

try:
    import pygame
except Exception:
    pygame = None

try:
    import numpy as _np
except Exception:
    _np = None


# =============================================================== paths / events

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROFILES_DIR = os.path.join(BASE_DIR, "profiles")
AUDIO_EXTENSIONS = (".m4a", ".mp3", ".ogg", ".wav", ".flac")
DEFAULT_GSI_PORT = 32123

EVENTS: dict[str, dict[str, str]] = {
    "round_start":   {"label": "Старт раунда",        "icon": "🚀"},
    "round_end":     {"label": "Конец раунда",        "icon": "🏁"},
    "round_ten_seconds": {"label": "Последние 10 секунд", "icon": "⏳"},
    "bomb_planted":  {"label": "Бомба заложена",      "icon": "💣"},
    "bomb_defused":  {"label": "Бомба разминирована", "icon": "🛡"},
    "bomb_exploded": {"label": "Бомба взорвалась",    "icon": "💥"},
    "player_kill":   {"label": "Убийство",            "icon": "🎯"},
    "kill_headshot": {"label": "Хедшот",              "icon": "💀"},
    "ace":           {"label": "Эйс (5 киллов)",      "icon": "🔥"},
    "player_death":  {"label": "Смерть",              "icon": "☠"},
    "round_mvp":     {"label": "MVP раунда",          "icon": "⭐"},
    "match_found":   {"label": "Матч найден",         "icon": "🔎"},
    "match_win":     {"label": "Победа",              "icon": "🏆"},
    "match_loss":    {"label": "Поражение",           "icon": "📉"},
    "match_draw":    {"label": "Ничья",               "icon": "🤝"},
    "menu_music":    {"label": "Меню / лобби",        "icon": "🎵"},
}

EVENT_ALIASES = {
    "kill": "player_kill", "kills": "player_kill", "player_kill": "player_kill",
    "headshot": "kill_headshot", "hs": "kill_headshot", "kill_headshot": "kill_headshot",
    "death": "player_death", "died": "player_death", "player_death": "player_death",
    "mvp": "round_mvp", "round_mvp": "round_mvp",
    "match_start": "match_found", "match_begin": "match_found",
    "win": "match_win", "victory": "match_win",
    "loss": "match_loss", "defeat": "match_loss",
    "draw": "match_draw", "tie": "match_draw",
    "bomb": "bomb_planted", "planted": "bomb_planted",
    "defused": "bomb_defused", "exploded": "bomb_exploded",
    "round_start": "round_start", "round_end": "round_end",
    "ten_seconds": "round_ten_seconds", "last_10": "round_ten_seconds",
    "round_10s": "round_ten_seconds", "round_ten_seconds": "round_ten_seconds",
    "low_time": "round_ten_seconds", "time_low": "round_ten_seconds",
    "timer_low": "round_ten_seconds",
    "ace": "ace", "menu": "menu_music", "menu_music": "menu_music",
}

DEFAULT_CLIP = {"start": 0.0, "end": 5.0, "enabled": True}


def resolve_event(name: object) -> Optional[str]:
    key = str(name or "").strip().lower()
    key = EVENT_ALIASES.get(key, key)
    return key if key in EVENTS else None


def default_profile_data() -> dict:
    """Структура данных одного профиля."""
    return {
        "name": "Default",
        "file_path": "",
        "volume_game": 0.8,
        "volume_menu": 0.5,
        "fade_in_ms": 100,    # Затухание в начале (мс)
        "fade_out_ms": 200,   # Затухание в конце (мс)
        "auto_play": True,
        "memory_enabled": True,
        "gsi_enabled": False,
        "gsi_port": DEFAULT_GSI_PORT,
        "gsi_auto_install": True,
        "log_enabled": False,
        "log_path": "",
        "log_any_kill": False,
        "player_name": "",
        "clips": {key: dict(DEFAULT_CLIP) for key in EVENTS},
    }


# ================================================================== Profile Manager

class ProfileManager:
    def __init__(self, directory: str = PROFILES_DIR):
        self.directory = directory
        os.makedirs(self.directory, exist_ok=True)
        
        # Проверяем, есть ли вообще какие-то пользовательские профили
        has_custom_profiles = False
        try:
            for f in os.listdir(self.directory):
                if f.endswith(".json") and f != "Default.json":
                    has_custom_profiles = True
                    break
        except Exception:
            pass

        if not has_custom_profiles:
            self.current_profile_name = "НАСТРОЙТЕ ПЕСНИ"
        else:
            self.current_profile_name = "ВЫБЕРИТЕ ПЕСНЮ"
            
        self.data = default_profile_data()
        # Загружаем данные из Default.json, если он существует, чтобы сохранить настройки
        self.load("Default")

    def get_list(self) -> list[str]:
        profiles = []
        # Добавляем виртуальные названия в начало списка
        has_custom = False
        try:
            files = [f for f in os.listdir(self.directory) if f.endswith(".json")]
            if any(f != "Default.json" for f in files):
                has_custom = True
        except Exception:
            pass
            
        if has_custom:
            profiles.append("ВЫБЕРИТЕ ПЕСНЮ")
        else:
            profiles.append("НАСТРОЙТЕ ПЕСНИ")
            
        # Добавляем реальные профили
        try:
            for f in sorted(os.listdir(self.directory)):
                if f.endswith(".json"):
                    name = f[:-5]
                    if name != "Default":
                        profiles.append(name)
        except Exception:
            pass
        return profiles

    def load(self, name: str) -> bool:
        # Игнорируем виртуальные имена
        if name in ("ВЫБЕРИТЕ ПЕСНЮ", "НАСТРОЙТЕ ПЕСНИ"):
            return True
            
        path = os.path.join(self.directory, f"{name}.json")
        data = default_profile_data()
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8-sig") as fh:
                    loaded = json.load(fh)
                if isinstance(loaded, dict):
                    for k, v in loaded.items():
                        if k == "clips":
                            continue
                        if k in data:
                            data[k] = v
                    if isinstance(loaded.get("clips"), dict):
                        for evt_key, clip_val in loaded["clips"].items():
                            resolved = resolve_event(evt_key)
                            if resolved and isinstance(clip_val, dict):
                                try:
                                    s = float(clip_val.get("start", 0))
                                    e = float(clip_val.get("end", 5))
                                    en = bool(clip_val.get("enabled", True))
                                    data["clips"][resolved] = {"start": s, "end": e, "enabled": en}
                                except Exception:
                                    pass
            except Exception:
                pass
        self.data = data
        self.current_profile_name = name
        return True

    def save(self, name: Optional[str] = None) -> bool:
        target_name = name or self.current_profile_name
        path = os.path.join(self.directory, f"{target_name}.json")
        try:
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, ensure_ascii=False, indent=4)
            os.replace(tmp, path)
            if name:
                self.current_profile_name = name
            return True
        except Exception:
            return False

    def delete(self, name: str) -> bool:
        if name == "Default":
            return False
        path = os.path.join(self.directory, f"{name}.json")
        try:
            if os.path.exists(path):
                os.remove(path)
                return True
        except Exception:
            pass
        return False

    def create_new(self, name: str) -> bool:
        if not name or name == "Default":
            return False
        path = os.path.join(self.directory, f"{name}.json")
        if os.path.exists(path):
            return False
        new_data = default_profile_data()
        new_data["name"] = name
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(new_data, fh, ensure_ascii=False, indent=4)
            self.load(name)
            return True
        except Exception:
            return False
            
    def import_track_as_profile(self, file_path: str) -> Optional[str]:
        if not os.path.isfile(file_path):
            return None
        base_name = os.path.splitext(os.path.basename(file_path))[0]
        safe_name = re.sub(r'[^\w\-_\. ]', '_', base_name)
        if not safe_name: safe_name = "Imported"
        
        final_name = safe_name
        counter = 1
        while os.path.exists(os.path.join(self.directory, f"{final_name}.json")):
            final_name = f"{safe_name}_{counter}"
            counter += 1
            
        new_data = default_profile_data()
        new_data["name"] = final_name
        new_data["file_path"] = os.path.abspath(file_path)
        
        path = os.path.join(self.directory, f"{final_name}.json")
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(new_data, fh, ensure_ascii=False, indent=4)
            self.load(final_name)
            return final_name
        except Exception:
            return None


profile_manager = ProfileManager()


def format_time(seconds: float) -> str:
    seconds = max(0.0, float(seconds or 0.0))
    minutes = int(seconds // 60)
    rest = seconds - minutes * 60
    return f"{minutes}:{rest:05.2f}"


def apply_fade_envelope(data: bytes, rate: int, channels: int, fade_in_ms: float, fade_out_ms: float) -> bytes:
    """Применяет линейное затухание (fade in/out) к PCM-данным."""
    if (fade_in_ms <= 0 and fade_out_ms <= 0) or _np is None:
        return data
    
    try:
        # Преобразуем в float32 для безопасных математических операций
        samples = _np.frombuffer(data, dtype="<i2").reshape(-1, channels).astype("<f4")
        num_frames = len(samples)
        
        if fade_in_ms > 0:
            fade_in_frames = min(int((fade_in_ms / 1000.0) * rate), num_frames)
            if fade_in_frames > 0:
                ramp_in = _np.linspace(0.0, 1.0, fade_in_frames)[:, None]
                samples[:fade_in_frames] *= ramp_in
                
        if fade_out_ms > 0:
            fade_out_frames = min(int((fade_out_ms / 1000.0) * rate), num_frames)
            if fade_out_frames > 0:
                ramp_out = _np.linspace(1.0, 0.0, fade_out_frames)[:, None]
                samples[-fade_out_frames:] *= ramp_out
                
        return samples.astype("<i2").tobytes()
    except Exception:
        # Fallback: если что-то пошло не так, возвращаем исходные данные
        return data


# ============================================================== media foundation

_HRESULT = ctypes.c_long
_MF_VERSION = 0x00020070
_MF_LOCK = threading.Lock()


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", c_ubyte * 8),
    ]


def _guid(text: str) -> _GUID:
    parts = text.strip("{}").split("-")
    tail = [int(parts[3][i:i + 2], 16) for i in range(0, 4, 2)]
    tail += [int(parts[4][i:i + 2], 16) for i in range(0, 12, 2)]
    return _GUID(int(parts[0], 16), int(parts[1], 16), int(parts[2], 16),
                 (c_ubyte * 8)(*tail))


_MF_MT_MAJOR_TYPE = _guid("48eba18e-f8c9-4687-bf11-0a74c9f96a8f")
_MF_MT_SUBTYPE = _guid("f7e34c9a-42e8-4714-b74b-cb29d72c35e5")
_MF_MT_AUDIO_NUM_CHANNELS = _guid("37e48bf5-645e-4c5b-89de-ada9e29b696a")
_MF_MT_AUDIO_SAMPLES_PER_SECOND = _guid("5faeeae7-0290-4c31-9e8a-c534f68d9dba")
_MF_MT_AUDIO_BITS_PER_SAMPLE = _guid("f2deb57f-40fa-4764-aa33-ed4f2d1ff669")
_MFMediaType_Audio = _guid("73647561-0000-0010-8000-00aa00389b71")
_MFAudioFormat_PCM = _guid("00000001-0000-0010-8000-00aa00389b71")
_MF_SOURCE_READER_FIRST_AUDIO_STREAM = 0xFFFFFFFD
_MF_SOURCE_READERF_ENDOFSTREAM = 0x00000002


class AudioDecodeError(RuntimeError):
    pass


def _mf_method(obj, index: int, restype, *argtypes):
    table = ctypes.cast(obj, POINTER(POINTER(c_void_p)))[0]
    proto = ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)
    return proto(table[index])


def _mf_release(obj) -> None:
    try:
        if obj and obj.value:
            _mf_method(obj, 2, c_ulong)(obj)
    except Exception:
        pass


def _mf_set_guid(obj, key: _GUID, value: _GUID) -> int:
    fn = _mf_method(obj, 24, _HRESULT, POINTER(_GUID), POINTER(_GUID))
    return fn(obj, byref(key), byref(value))


def _mf_set_u32(obj, key: _GUID, value: int) -> int:
    fn = _mf_method(obj, 21, _HRESULT, POINTER(_GUID), c_uint32)
    return fn(obj, byref(key), c_uint32(value))


def _mf_get_u32(obj, key: _GUID, default: int = 0) -> int:
    out = c_uint32()
    fn = _mf_method(obj, 7, _HRESULT, POINTER(_GUID), POINTER(c_uint32))
    if fn(obj, byref(key), byref(out)) < 0:
        return default
    return int(out.value)


def _convert_pcm(data: bytes, rate: int, channels: int, bits: int,
                 target_rate: int, target_channels: int) -> bytes:
    if bits != 16:
        raise AudioDecodeError(f"неподдерживаемая разрядность PCM: {bits} бит")
    frame_bytes = max(1, channels * 2)
    data = data[:len(data) - (len(data) % frame_bytes)]
    if rate == target_rate and channels == target_channels:
        return data
    if _np is None:
        raise AudioDecodeError("для конвертации аудио нужен numpy")
    samples = _np.frombuffer(data, dtype="<i2")
    if channels > 1:
        samples = samples.reshape(-1, channels)
    else:
        samples = samples.reshape(-1, 1)

    if channels == 1 and target_channels == 2:
        samples = _np.repeat(samples, 2, axis=1)
    elif channels >= target_channels:
        samples = samples[:, :target_channels]
    else:
        samples = _np.repeat(samples, target_channels, axis=1)

    if rate != target_rate:
        frames = samples.shape[0]
        out_frames = max(1, int(frames * target_rate / rate))
        src = _np.arange(frames, dtype=_np.float64)
        dst = _np.linspace(0.0, max(0.0, frames - 1.0), out_frames)
        converted = _np.empty((out_frames, target_channels), dtype=_np.float64)
        for channel in range(target_channels):
            converted[:, channel] = _np.interp(dst, src, samples[:, channel])
        samples = _np.clip(converted, -32768, 32767).astype("<i2")
    return samples.astype("<i2", copy=False).tobytes()


def _mf_decode(path: str, target_rate: int, target_channels: int) -> tuple[bytes, int, int]:
    if os.name != "nt":
        raise AudioDecodeError("Media Foundation доступен только на Windows")

    with _MF_LOCK:
        try:
            ole32 = ctypes.WinDLL("ole32.dll")
            mfplat = ctypes.WinDLL("mfplat.dll")
            mfreadwrite = ctypes.WinDLL("mfreadwrite.dll")
        except Exception as exc:
            raise AudioDecodeError(f"Media Foundation недоступен: {exc}") from exc

        ole32.CoInitializeEx.argtypes = [c_void_p, c_ulong]
        ole32.CoInitializeEx.restype = _HRESULT
        mfplat.MFStartup.argtypes = [c_ulong, c_ulong]
        mfplat.MFStartup.restype = _HRESULT
        mfplat.MFCreateMediaType.argtypes = [POINTER(c_void_p)]
        mfplat.MFCreateMediaType.restype = _HRESULT
        mfreadwrite.MFCreateSourceReaderFromURL.argtypes = [c_wchar_p, c_void_p, POINTER(c_void_p)]
        mfreadwrite.MFCreateSourceReaderFromURL.restype = _HRESULT

        com_ready = False
        mf_ready = False
        reader = c_void_p()
        output_type = c_void_p()
        current_type = c_void_p()
        try:
            hr = ole32.CoInitializeEx(None, 0)
            com_ready = hr >= 0
            hr = mfplat.MFStartup(_MF_VERSION, 0)
            if hr < 0:
                raise AudioDecodeError(f"MFStartup: 0x{hr & 0xFFFFFFFF:08X}")
            mf_ready = True

            hr = mfreadwrite.MFCreateSourceReaderFromURL(path, None, byref(reader))
            if hr < 0 or not reader.value:
                raise AudioDecodeError(f"MFCreateSourceReaderFromURL: 0x{hr & 0xFFFFFFFF:08X}")

            stream = _MF_SOURCE_READER_FIRST_AUDIO_STREAM
            hr = mfplat.MFCreateMediaType(byref(output_type))
            if hr < 0:
                raise AudioDecodeError(f"MFCreateMediaType: 0x{hr & 0xFFFFFFFF:08X}")

            _mf_set_guid(output_type, _MF_MT_MAJOR_TYPE, _MFMediaType_Audio)
            _mf_set_guid(output_type, _MF_MT_SUBTYPE, _MFAudioFormat_PCM)
            _mf_set_u32(output_type, _MF_MT_AUDIO_NUM_CHANNELS, target_channels)
            _mf_set_u32(output_type, _MF_MT_AUDIO_SAMPLES_PER_SECOND, target_rate)
            _mf_set_u32(output_type, _MF_MT_AUDIO_BITS_PER_SAMPLE, 16)

            set_type = _mf_method(reader, 7, _HRESULT, c_uint32, c_void_p, c_void_p)
            hr = set_type(reader, stream, None, output_type)
            if hr < 0:
                _mf_release(output_type)
                output_type = c_void_p()
                mfplat.MFCreateMediaType(byref(output_type))
                _mf_set_guid(output_type, _MF_MT_MAJOR_TYPE, _MFMediaType_Audio)
                _mf_set_guid(output_type, _MF_MT_SUBTYPE, _MFAudioFormat_PCM)
                hr = set_type(reader, stream, None, output_type)
                if hr < 0:
                    raise AudioDecodeError(f"SetCurrentMediaType: 0x{hr & 0xFFFFFFFF:08X}")

            get_type = _mf_method(reader, 6, _HRESULT, c_uint32, POINTER(c_void_p))
            hr = get_type(reader, stream, byref(current_type))
            if hr >= 0 and current_type.value:
                out_channels = _mf_get_u32(current_type, _MF_MT_AUDIO_NUM_CHANNELS, target_channels)
                out_rate = _mf_get_u32(current_type, _MF_MT_AUDIO_SAMPLES_PER_SECOND, target_rate)
                out_bits = _mf_get_u32(current_type, _MF_MT_AUDIO_BITS_PER_SAMPLE, 16)
            else:
                out_channels, out_rate, out_bits = target_channels, target_rate, 16
            out_channels = max(1, out_channels)
            out_rate = max(1, out_rate)

            read_sample = _mf_method(
                reader, 9, _HRESULT, c_uint32, c_uint32, POINTER(c_uint32),
                POINTER(c_uint32), POINTER(c_ulonglong), POINTER(c_void_p),
            )
            chunks: list[bytes] = []
            while True:
                actual_stream = c_uint32()
                flags = c_uint32()
                timestamp = c_ulonglong()
                sample = c_void_p()
                hr = read_sample(reader, stream, 0, byref(actual_stream), byref(flags),
                                 byref(timestamp), byref(sample))
                if hr < 0:
                    raise AudioDecodeError(f"ReadSample: 0x{hr & 0xFFFFFFFF:08X}")
                if flags.value & _MF_SOURCE_READERF_ENDOFSTREAM:
                    _mf_release(sample)
                    break
                if not sample.value:
                    continue

                buffer = c_void_p()
                try:
                    convert = _mf_method(sample, 41, _HRESULT, POINTER(c_void_p))
                    if convert(sample, byref(buffer)) >= 0 and buffer.value:
                        lock = _mf_method(buffer, 3, _HRESULT, POINTER(c_void_p),
                                          POINTER(c_uint32), POINTER(c_uint32))
                        ptr = c_void_p()
                        max_len = c_uint32()
                        cur_len = c_uint32()
                        if lock(buffer, byref(ptr), byref(max_len), byref(cur_len)) >= 0:
                            if cur_len.value and ptr.value:
                                chunks.append(ctypes.string_at(ptr.value, cur_len.value))
                            _mf_method(buffer, 4, _HRESULT)(buffer)
                finally:
                    _mf_release(buffer)
                    _mf_release(sample)

            data = b"".join(chunks)
            if len(data) < 64:
                raise AudioDecodeError("декодер вернул пустой аудиопоток")
            data = _convert_pcm(data, out_rate, out_channels, out_bits,
                                target_rate, target_channels)
            return data, target_rate, target_channels
        finally:
            _mf_release(current_type)
            _mf_release(output_type)
            _mf_release(reader)
            if mf_ready:
                try:
                    mfplat.MFShutdown()
                except Exception:
                    pass
            if com_ready:
                try:
                    ole32.CoUninitialize()
                except Exception:
                    pass

# ------------------------------------------------- fragmented mp4 (DASH / YouTube)

# Windows Media Foundation не умеет читать фрагментированный MP4 (moof/mdat),
# поэтому такие файлы разбираем сами: вытаскиваем AAC-кадры и подаём их
# декодеру MF как ADTS-поток.

_MP4_EXTRA_HEADER = {b"stsd": 8, b"mp4a": 28}
_AAC_SAMPLE_RATES = (96000, 88200, 64000, 48000, 44100, 32000, 24000,
                     22050, 16000, 12000, 11025, 8000, 7350)


def _mp4_boxes(data: bytes, start: int, end: int):
    """Итерирует ISO-BMFF боксы внутри диапазона."""
    off = start
    while off + 8 <= end:
        size, kind = struct.unpack(">I4s", data[off:off + 8])
        header = 8
        if size == 1:
            if off + 16 > end:
                return
            size = struct.unpack(">Q", data[off + 8:off + 16])[0]
            header = 16
        elif size == 0:
            size = end - off
        if size < header or off + size > end:
            return
        yield kind, off, header, size
        off += size


def _mp4_find(data: bytes, start: int, end: int, path: tuple[bytes, ...]) -> list[tuple[int, int]]:
    """Возвращает диапазоны (содержимое, конец) для вложенного пути боксов."""
    ranges = [(start, end)]
    for name in path:
        found: list[tuple[int, int]] = []
        for r_start, r_end in ranges:
            for kind, off, header, size in _mp4_boxes(data, r_start, r_end):
                if kind == name:
                    found.append((off + header + _MP4_EXTRA_HEADER.get(name, 0), off + size))
        ranges = found
        if not ranges:
            return []
    return ranges


def _mp4_read_descriptor_len(body: bytes, index: int) -> tuple[int, int]:
    value = 0
    for _ in range(4):
        byte = body[index]
        index += 1
        value = (value << 7) | (byte & 0x7F)
        if not byte & 0x80:
            break
    return value, index


def _mp4_audio_config(data: bytes) -> bytes:
    """Достаёт AudioSpecificConfig из esds (mp4a)."""
    path = (b"moov", b"trak", b"mdia", b"minf", b"stbl", b"stsd", b"mp4a")
    for start, end in _mp4_find(data, 0, len(data), path):
        for es_start, es_end in _mp4_find(data, start, end, (b"esds",)):
            body = data[es_start:es_end]
            if len(body) < 8:
                continue
            try:
                index = 4  # version / flags
                if body[index] != 0x03:
                    continue
                _, index = _mp4_read_descriptor_len(body, index + 1)
                index += 2  # ES_ID
                flags = body[index]
                index += 1
                if flags & 0x80:
                    index += 2
                if flags & 0x40:
                    index += 1 + body[index]
                if flags & 0x20:
                    index += 2
                if body[index] != 0x04:
                    continue
                _, index = _mp4_read_descriptor_len(body, index + 1)
                index += 13
                if body[index] != 0x05:
                    continue
                length, index = _mp4_read_descriptor_len(body, index + 1)
                return body[index:index + length]
            except (IndexError, ValueError):
                continue
    return b""


def _mp4_audio_track_id(data: bytes) -> Optional[int]:
    for start, end in _mp4_find(data, 0, len(data), (b"moov", b"trak")):
        handler = None
        for h_start, h_end in _mp4_find(data, start, end, (b"mdia", b"hdlr")):
            body = data[h_start:h_end]
            if len(body) >= 12:
                handler = body[8:12]
        if handler != b"soun":
            continue
        for t_start, t_end in _mp4_find(data, start, end, (b"tkhd",)):
            body = data[t_start:t_end]
            if len(body) < 16:
                continue
            version = body[0]
            offset = 20 if version == 1 else 12
            if len(body) >= offset + 4:
                return int.from_bytes(body[offset:offset + 4], "big")
    return None


def _fmp4_extract_aac(data: bytes) -> tuple[list[bytes], bytes]:
    """Возвращает AAC-кадры и AudioSpecificConfig из фрагментированного MP4."""
    asc = _mp4_audio_config(data)
    if len(asc) < 2:
        raise AudioDecodeError("в MP4 не найден AAC-конфиг")
    track_id = _mp4_audio_track_id(data)
    frames: list[bytes] = []
    for kind, off, header, size in _mp4_boxes(data, 0, len(data)):
        if kind != b"moof":
            continue
        for traf_start, traf_end in _mp4_find(data, off + header, off + size, (b"traf",)):
            base = off  # default-base-is-moof
            default_size: Optional[int] = None
            matched = track_id is None
            for t_kind, t_off, t_header, t_size in _mp4_boxes(data, traf_start, traf_end):
                if t_kind != b"tfhd":
                    continue
                body = data[t_off + t_header:t_off + t_size]
                if len(body) < 8:
                    continue
                flags = int.from_bytes(body[:4], "big") & 0xFFFFFF
                if track_id is not None:
                    matched = int.from_bytes(body[4:8], "big") == track_id
                pos = 8
                if flags & 0x01:
                    base = int.from_bytes(body[pos:pos + 8], "big")
                    pos += 8
                if flags & 0x02:
                    pos += 4
                if flags & 0x08:
                    pos += 4
                if flags & 0x10:
                    default_size = int.from_bytes(body[pos:pos + 4], "big")
                    pos += 4
            if not matched:
                continue
            for t_kind, t_off, t_header, t_size in _mp4_boxes(data, traf_start, traf_end):
                if t_kind != b"trun":
                    continue
                body = data[t_off + t_header:t_off + t_size]
                if len(body) < 8:
                    continue
                flags = int.from_bytes(body[:4], "big") & 0xFFFFFF
                count = int.from_bytes(body[4:8], "big")
                pos = 8
                data_offset = 0
                if flags & 0x001:
                    data_offset = int.from_bytes(body[pos:pos + 4], "big", signed=True)
                    pos += 4
                if flags & 0x004:
                    pos += 4
                cursor = base + data_offset
                for _ in range(count):
                    sample_size = default_size
                    if flags & 0x100:
                        pos += 4
                    if flags & 0x200:
                        sample_size = int.from_bytes(body[pos:pos + 4], "big")
                        pos += 4
                    if flags & 0x400:
                        pos += 4
                    if flags & 0x800:
                        pos += 4
                    if sample_size:
                        frames.append(data[cursor:cursor + sample_size])
                    cursor += sample_size or 0
    if not frames:
        raise AudioDecodeError("в фрагментированном MP4 нет аудиокадров")
    return frames, asc


def _adts_header(frame_len: int, asc: bytes) -> bytes:
    aot = (asc[0] >> 3) & 0x1F
    freq_index = ((asc[0] & 0x07) << 1) | ((asc[1] >> 7) & 0x01)
    channels = (asc[1] >> 3) & 0x0F
    total = frame_len + 7
    return bytes((
        0xFF, 0xF1,
        ((aot - 1) << 6) | (freq_index << 2) | (channels >> 2),
        ((channels & 0x03) << 6) | ((total >> 11) & 0x03),
        (total >> 3) & 0xFF,
        ((total & 0x07) << 5) | 0x1F,
        0xFC,
    ))


def _fmp4_to_adts(data: bytes) -> bytes:
    frames, asc = _fmp4_extract_aac(data)
    parts = [b"".join((_adts_header(len(frame), asc), frame)) for frame in frames]
    return b"".join(parts)


def _looks_like_fragmented_mp4(path: str) -> bool:
    try:
        with open(path, "rb") as fh:
            head = fh.read(1024 * 1024)
    except OSError:
        return False
    return b"dash" in head[:32] or b"moof" in head


def _decode_fragmented_mp4(path: str, rate: int, channels: int) -> tuple[bytes, int, int]:
    try:
        if os.path.getsize(path) > 512 * 1024 * 1024:
            raise AudioDecodeError("файл слишком большой для встроенного декодера")
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        raise AudioDecodeError(str(exc)) from exc
    if b"mp4a" not in data:
        raise AudioDecodeError("в файле нет AAC-дорожки")
    adts = _fmp4_to_adts(data)
    tmp_path = ""
    try:
        fd, tmp_path = tempfile.mkstemp(prefix="bullmusic_", suffix=".aac")
        with os.fdopen(fd, "wb") as fh:
            fh.write(adts)
        return _mf_decode(tmp_path, rate, channels)
    finally:
        if tmp_path:
            try:
                os.remove(tmp_path)
            except OSError:
                pass


# ====================================================================== player

def _pygame_ready() -> bool:
    return pygame is not None and pygame.mixer.get_init() is not None


def _mixer_format() -> tuple[int, int]:
    if pygame is not None:
        try:
            info = pygame.mixer.get_init()
            if info:
                return int(info[0]), int(info[2])
        except Exception:
            pass
    return 44100, 2


def _decode_pygame(path: str) -> tuple[bytes, int, int]:
    if pygame is None:
        raise AudioDecodeError("pygame не установлен")
    try:
        sound = pygame.mixer.Sound(path)
    except Exception as exc:
        raise AudioDecodeError(str(exc)) from exc
    raw = sound.get_raw()
    if not raw:
        raise AudioDecodeError("pygame вернул пустой поток")
    rate, channels = _mixer_format()
    return raw, rate, channels


def _decode_ffmpeg(path: str, rate: int, channels: int) -> tuple[bytes, int, int]:
    exe = shutil.which("ffmpeg")
    if not exe:
        try:
            import imageio_ffmpeg
            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            exe = None
    if not exe:
        raise AudioDecodeError("ffmpeg не найден")
    cmd = [exe, "-hide_banner", "-v", "error", "-i", path,
           "-f", "s16le", "-c:a", "pcm_s16le", "-ac", str(channels),
           "-ar", str(rate), "pipe:1"]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    try:
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                creationflags=flags, timeout=180)
    except Exception as exc:
        raise AudioDecodeError(f"ffmpeg: {exc}") from exc
    if result.returncode != 0 or not result.stdout:
        error = result.stderr.decode("utf-8", "ignore").strip()
        raise AudioDecodeError(f"ffmpeg: {error or 'не удалось декодировать файл'}")
    return result.stdout, rate, channels


def decode_audio(path: str) -> tuple[bytes, int, int, float]:
    if not os.path.isfile(path):
        raise AudioDecodeError("файл не найден")
    ext = os.path.splitext(path)[1].lower()
    rate, channels = _mixer_format()
    errors: list[str] = []

    if _pygame_ready() and ext in (".mp3", ".ogg", ".wav", ".flac"):
        try:
            raw, rate, channels = _decode_pygame(path)
            duration = len(raw) / float(rate * channels * 2)
            return raw, rate, channels, duration
        except Exception as exc:
            errors.append(f"pygame: {exc}")

    try:
        raw, rate, channels = _mf_decode(path, rate, channels)
        duration = len(raw) / float(rate * channels * 2)
        return raw, rate, channels, duration
    except Exception as exc:
        errors.append(f"media foundation: {exc}")

    if ext in (".m4a", ".m4b", ".mp4", ".mov") and _looks_like_fragmented_mp4(path):
        try:
            raw, rate, channels = _decode_fragmented_mp4(path, rate, channels)
            duration = len(raw) / float(rate * channels * 2)
            return raw, rate, channels, duration
        except Exception as exc:
            errors.append(f"fragmented mp4: {exc}")

    try:
        raw, rate, channels = _decode_ffmpeg(path, rate, channels)
        duration = len(raw) / float(rate * channels * 2)
        return raw, rate, channels, duration
    except Exception as exc:
        errors.append(f"ffmpeg: {exc}")

    if _pygame_ready():
        try:
            raw, rate, channels = _decode_pygame(path)
            duration = len(raw) / float(rate * channels * 2)
            return raw, rate, channels, duration
        except Exception as exc:
            errors.append(f"pygame: {exc}")

    raise AudioDecodeError("; ".join(errors[-3:]) or "неизвестный формат")


def build_waveform(raw: bytes, rate: int, channels: int, buckets: int = 1200) -> list[float]:
    if not raw or rate <= 0 or channels <= 0:
        return []
    usable = len(raw) - (len(raw) % (channels * 2))
    samples = array.array("h")
    samples.frombytes(raw[:usable])
    if sys.byteorder != "little":
        samples.byteswap()
    frames = len(samples) // channels
    if frames <= 0:
        return []
    buckets = max(1, min(buckets, frames))
    frames_per_bucket = max(1, frames // buckets)
    peaks: list[float] = []
    for index in range(buckets):
        start = index * frames_per_bucket
        end = min(frames, start + frames_per_bucket)
        if start >= frames:
            peaks.append(0.0)
            continue
        step = max(1, (end - start) // 32)
        peak = 0
        for frame in range(start, end, step):
            base = frame * channels
            for channel in range(channels):
                value = samples[base + channel]
                if value < 0:
                    value = -value
                if value > peak:
                    peak = value
        peaks.append((peak / 32768.0) ** 0.65)
    return peaks


class MusicPlayer:
    def __init__(self):
        self._lock = threading.RLock()
        self.is_loaded = False
        self.file_path = ""
        self.duration = 0.0
        self.last_error = ""
        self._raw = b""
        self._rate = 44100
        self._channels = 2
        self._waveform: list[float] = []
        self._cache: dict[tuple, object] = {}
        self._cache_sizes: dict[tuple, int] = {}
        self._cache_bytes = 0
        self._event_channel = None
        self._track_channel = None
        self._track_sound = None
        self._track_playing = False
        self._track_offset = 0.0
        self._track_started_at = 0.0
        self._mixer_ready = False
        self._loop_key: Optional[str] = None   # событие, играющее зацикленно
        self._loop_until = 0.0                 # страховка от бесконечного цикла

        self._save_stop = threading.Event()
        self._save_dirty = threading.Event()
        self._saver = threading.Thread(target=self._saver_loop, name="music-saver", daemon=True)
        self._saver.start()

        self._init_mixer()
        path = str(profile_manager.data.get("file_path") or "").strip()
        if path and os.path.isfile(path):
            self.load_file(path, persist=False)

    @property
    def volume_game(self) -> float:
        with self._lock:
            return float(profile_manager.data.get("volume_game", 0.8))

    @property
    def volume_menu(self) -> float:
        with self._lock:
            return float(profile_manager.data.get("volume_menu", 0.5))

    @property
    def auto_play(self) -> bool:
        with self._lock:
            return bool(profile_manager.data.get("auto_play", True))

    @auto_play.setter
    def auto_play(self, value: bool) -> None:
        with self._lock:
            profile_manager.data["auto_play"] = bool(value)
        self._mark_dirty()

    def set_volume_game(self, value: float) -> None:
        value = min(1.0, max(0.0, float(value)))
        with self._lock:
            profile_manager.data["volume_game"] = value
        self._mark_dirty()

    def set_volume_menu(self, value: float) -> None:
        value = min(1.0, max(0.0, float(value)))
        with self._lock:
            profile_manager.data["volume_menu"] = value
        self._mark_dirty()

    def _mark_dirty(self) -> None:
        self._save_dirty.set()

    def _saver_loop(self) -> None:
        while not self._save_stop.wait(0.6):
            if self._loop_until and time.monotonic() >= self._loop_until:
                # Страховка: зацикленный звук не должен играть вечно.
                self._loop_until = 0.0
                self.stop_event_sound()
            if not self._save_dirty.is_set():
                continue
            self._save_dirty.clear()
            with self._lock:
                snapshot = copy.deepcopy(profile_manager.data)
            profile_manager.save()

    def shutdown(self) -> None:
        self._save_stop.set()
        try:
            self._saver.join(timeout=1.5)
        except Exception:
            pass
        self.stop_track()
        self.stop_event_sound()
        profile_manager.save()
        try:
            if pygame is not None and pygame.mixer.get_init():
                pygame.mixer.quit()
        except Exception:
            pass

    def _init_mixer(self) -> bool:
        if pygame is None:
            return False
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(16)
            self._event_channel = pygame.mixer.Channel(0)
            self._track_channel = pygame.mixer.Channel(1)
            self._event_channel.set_volume(self.volume_game)
            self._track_channel.set_volume(self.volume_game)
            self._mixer_ready = True
            return True
        except Exception:
            self._mixer_ready = False
            return False

    def ensure_mixer(self) -> bool:
        if self._mixer_ready and _pygame_ready():
            return True
        return self._init_mixer()

    def load_file(self, path: str, persist: bool = True) -> bool:
        path = os.path.abspath(os.path.expanduser(str(path)))
        self.ensure_mixer()
        try:
            raw, rate, channels, duration = decode_audio(path)
        except Exception as exc:
            self.last_error = str(exc)
            return False
        if len(raw) < 1024 or duration <= 0.0:
            self.last_error = "файл не содержит звука"
            return False

        with self._lock:
            self.stop_track()
            self.stop_event_sound()
            self._raw = raw
            self._rate = rate
            self._channels = channels
            self.duration = duration
            self.file_path = path
            self.is_loaded = True
            self.last_error = ""
            self._cache.clear()
            self._cache_sizes.clear()
            self._cache_bytes = 0
            self._waveform = build_waveform(raw, rate, channels)
            if persist:
                profile_manager.data["file_path"] = path
            self._normalize_clips()
        self._mark_dirty()
        return True

    def unload(self) -> None:
        with self._lock:
            self.stop_track()
            self.stop_event_sound()
            self.is_loaded = False
            self.file_path = ""
            self.duration = 0.0
            self._raw = b""
            self._waveform = []
            self._cache.clear()
            self._cache_sizes.clear()
            self._cache_bytes = 0
            profile_manager.data["file_path"] = ""
        self._mark_dirty()

    def waveform(self) -> list[float]:
        with self._lock:
            return list(self._waveform)

    def get_clip_info(self, name: str) -> dict:
        key = resolve_event(name)
        with self._lock:
            clip = profile_manager.data["clips"].get(key) if key else None
            
            # Если это меню/лобби И мы в профиле Default (или трек не выбран) — блокируем воспроизведение
            if key == "menu_music":
                is_default_profile = (profile_manager.current_profile_name == "Default")
                no_track_selected = not self.is_loaded or not self.file_path
                
                if is_default_profile or no_track_selected:
                    return {
                        "start": 0.0,
                        "end": 0.0, 
                        "enabled": False # Принудительно выключаем для Default
                    }

            if not isinstance(clip, dict):
                return dict(DEFAULT_CLIP)
                
            return {"start": float(clip.get("start", 0.0)),
                    "end": float(clip.get("end", 5.0)),
                    "enabled": bool(clip.get("enabled", True))}

    def set_clip(self, name: str, start: float, end: float,
                 enabled: Optional[bool] = None) -> bool:
        key = resolve_event(name)
        if not key:
            return False
        try:
            start = float(start)
            end = float(end)
        except (TypeError, ValueError):
            return False
        with self._lock:
            duration = self.duration
            if duration > 0.0:
                start = min(max(0.0, start), duration)
                end = min(max(0.0, end), duration)
            else:
                start = max(0.0, start)
                end = max(0.0, end)
            if end < start + 0.05:
                end = min(duration, start + 0.05) if duration > 0 else start + 0.05
            clip = profile_manager.data["clips"].setdefault(key, dict(DEFAULT_CLIP))
            clip["start"] = round(start, 3)
            clip["end"] = round(end, 3)
            if enabled is not None:
                clip["enabled"] = bool(enabled)
            self._drop_cache(key)
        self._mark_dirty()
        return True

    def set_clip_enabled(self, name: str, enabled: bool) -> None:
        key = resolve_event(name)
        if not key:
            return
        with self._lock:
            clip = profile_manager.data["clips"].setdefault(key, dict(DEFAULT_CLIP))
            clip["enabled"] = bool(enabled)
        self._mark_dirty()

    def _normalize_clips(self) -> None:
        duration = self.duration
        for key in EVENTS:
            clip = profile_manager.data["clips"].setdefault(key, dict(DEFAULT_CLIP))
            try:
                start = float(clip.get("start", 0.0))
                end = float(clip.get("end", 5.0))
            except (TypeError, ValueError):
                start, end = 0.0, min(5.0, duration) if duration else 5.0
            if duration > 0:
                start = min(max(0.0, start), duration)
                end = min(max(0.0, end), duration)
            if end < start + 0.05:
                end = min(duration, start + 5.0) if duration else start + 5.0
            clip["start"] = round(start, 3)
            clip["end"] = round(end, 3)
            clip.setdefault("enabled", True)

    def has_usable_clip(self, name: str) -> bool:
        clip = self.get_clip_info(name)
        # Для меню считаем клип usable, если трек загружен и длительность > 0
        if name == "menu_music" and self.is_loaded:
            return clip["end"] - clip["start"] >= 0.05
        return clip["enabled"] and (clip["end"] - clip["start"]) >= 0.05

    def _drop_cache(self, key: str) -> None:
        with self._lock:
            for cache_key in list(self._cache):
                if cache_key and cache_key[0] == key:
                    self._cache.pop(cache_key, None)
                    self._cache_bytes -= self._cache_sizes.pop(cache_key, 0)
            self._cache_bytes = max(0, self._cache_bytes)

    def _clip_sound(self, key: str):
        clip = self.get_clip_info(key)
        start, end = clip["start"], clip["end"]
        if end - start < 0.05:
            return None
        
        fade_in = int(profile_manager.data.get("fade_in_ms", 0))
        fade_out = int(profile_manager.data.get("fade_out_ms", 0))
        cache_key = (key, round(start, 3), round(end, 3), fade_in, fade_out)
        
        with self._lock:
            cached = self._cache.get(cache_key)
            if cached is not None:
                return cached

            raw = self._raw
            rate = self._rate
            channels = self._channels
            frame_size = channels * 2
            start_byte = int(start * rate) * frame_size
            end_byte = int(end * rate) * frame_size
            start_byte -= start_byte % frame_size
            end_byte -= end_byte % frame_size
            end_byte = min(end_byte, len(raw) - (len(raw) % frame_size))
            start_byte = min(start_byte, max(0, end_byte - frame_size))
            if end_byte <= start_byte:
                return None
            
            data = raw[start_byte:end_byte]
            
            if fade_in > 0 or fade_out > 0:
                data = apply_fade_envelope(data, rate, channels, fade_in, fade_out)

            if not self.ensure_mixer():
                return None
            try:
                sound = pygame.mixer.Sound(buffer=data)
            except Exception as exc:
                self.last_error = str(exc)
                return None
            
            self._cache[cache_key] = sound
            self._cache_sizes[cache_key] = len(data)
            self._cache_bytes += len(data)
            
            while self._cache and (len(self._cache) > 48 or self._cache_bytes > 128 * 1024 * 1024):
                old_key = next(iter(self._cache))
                self._cache.pop(old_key, None)
                self._cache_bytes -= self._cache_sizes.pop(old_key, 0)
            self._cache_bytes = max(0, self._cache_bytes)
            return sound

    def preview_clip(self, name: str, loop: bool = False) -> bool:
        key = resolve_event(name)
        if not key or not self.is_loaded:
            return False
        sound = self._clip_sound(key)
        if sound is None or self._event_channel is None:
            return False
        try:
            self._event_channel.stop()
            self._loop_key = None
            self._loop_until = 0.0
            vol = self.volume_menu if key == "menu_music" else self.volume_game
            self._event_channel.set_volume(vol)
            # ЦИКЛИЧНОСТЬ ДЛЯ МЕНЮ И ДЛЯ ВЗРЫВА БОМБЫ
            if key == "menu_music" or loop:
                self._event_channel.play(sound, loops=-1)
                self._loop_key = key
                if key == "menu_music":
                    # Меню играет "бесконечно" (24 часа), пока не будет остановлено явно
                    self._loop_until = time.monotonic() + 86400.0
                else:
                    self._loop_until = time.monotonic() + 30.0
            else:
                self._event_channel.play(sound)
            return True
        except Exception as exc:
            self.last_error = str(exc)
            return False

    def play_event(self, name: str, force: bool = True, loop: bool = False) -> bool:
        key = resolve_event(name)
        if not key or not self.is_loaded:
            return False
        clip = self.get_clip_info(key)
        if not force:
            if not self.auto_play or not clip["enabled"]:
                return False
        elif clip["end"] - clip["start"] < 0.05:
            return False
        # menu_music всегда играет циклично; остальные события — один раз
        should_loop = loop or (key == "menu_music")
        return self.preview_clip(key, loop=should_loop)

    def is_event_looping(self, name: Optional[str] = None) -> bool:
        """Играет ли сейчас зацикленное событие (по умолчанию — любое)."""
        if self._loop_key is None or time.monotonic() >= self._loop_until:
            return False
        if name is None:
            return True
        key = resolve_event(name)
        return bool(key) and self._loop_key == key

    def stop_event_sound(self) -> None:
        self._loop_key = None
        self._loop_until = 0.0
        try:
            if self._event_channel is not None:
                self._event_channel.stop()
        except Exception:
            pass

    def play_track(self, start: float = 0.0) -> bool:
        if not self.is_loaded or not self.ensure_mixer():
            return False
        with self._lock:
            raw = self._raw
            rate = self._rate
            channels = self._channels
        start = min(max(0.0, float(start)), max(0.0, self.duration - 0.05))
        frame_size = channels * 2
        start_byte = int(start * rate) * frame_size
        start_byte -= start_byte % frame_size
        data = raw[start_byte:]
        if not data:
            return False
        try:
            sound = pygame.mixer.Sound(buffer=data)
            self._event_channel.stop()
            self._track_channel.stop()
            self._track_sound = sound
            self._track_channel.set_volume(self.volume_game)
            self._track_channel.play(sound)
            self._track_offset = start
            self._track_started_at = time.perf_counter()
            self._track_playing = True
            return True
        except Exception as exc:
            self.last_error = str(exc)
            self._track_playing = False
            return False

    def track_position(self) -> float:
        if not self._track_playing:
            return self._track_offset
        try:
            busy = self._track_channel is not None and self._track_channel.get_busy()
        except Exception:
            busy = False
        if not busy:
            self._track_playing = False
            self._track_offset = self.duration
            return self._track_offset
        position = self._track_offset + (time.perf_counter() - self._track_started_at)
        return min(self.duration, max(0.0, position))

    def is_track_playing(self) -> bool:
        if not self._track_playing:
            return False
        try:
            if self._track_channel is None or not self._track_channel.get_busy():
                self._track_playing = False
                self._track_offset = self.duration
                return False
        except Exception:
            self._track_playing = False
        return self._track_playing

    def pause_track(self) -> None:
        position = self.track_position()
        self._track_playing = False
        self._track_offset = position
        try:
            if self._track_channel is not None:
                self._track_channel.stop()
        except Exception:
            pass

    def stop_track(self) -> None:
        """Останавливает воспроизведение трека."""
        self._track_playing = False
        self._track_offset = 0.0
        self._track_sound = None
        try:
            if self._track_channel is not None:
                self._track_channel.stop()
        except Exception:
            pass

    def seek_track(self, position: float) -> None:
        position = min(max(0.0, float(position)), self.duration)
        if self.is_track_playing():
            self.play_track(position)
        else:
            self._track_offset = position

player = MusicPlayer()

# =============================================================== game state (GSI)

class _GSIHandler(BaseHTTPRequestHandler):
    server_version = "BullMusic/1.0"
    def _reply(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", "2")
        self.end_headers()
        try: self.wfile.write(b"ok")
        except Exception: pass
    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b"{}"
            data = json.loads(body.decode("utf-8", "ignore") or "{}")
            callback = getattr(self.server, "callback", None)
            if callback: callback(data)
        except Exception: pass
        self._reply()
    def do_GET(self) -> None: self._reply()
    def log_message(self, fmt, *args) -> None: pass

class GSIServer:
    def __init__(self, port: int, callback: Callable[[dict], None]):
        self.httpd = ThreadingHTTPServer(("127.0.0.1", int(port)), _GSIHandler)
        self.httpd.daemon_threads = True
        self.httpd.callback = callback
        self.port = int(port)
        self._thread = threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.2}, name="music-gsi", daemon=True)
    def start(self) -> None: self._thread.start()
    def stop(self) -> None:
        try: self.httpd.shutdown()
        except Exception: pass
        try: self.httpd.server_close()
        except Exception: pass

GSI_CFG_NAME = "gamestate_integration_bull_music.cfg"

def gsi_cfg_text(port: int) -> str:
    return f'''"BULL Music Integration"
{{
    "uri"       "http://127.0.0.1:{int(port)}/"
    "timeout"   "5.0"
    "buffer"    "0.1"
    "throttle"  "0.1"
    "heartbeat" "10.0"
    "data"
    {{
        "provider"            "1"
        "map"                 "1"
        "round"               "1"
        "player_id"           "1"
        "player_state"        "1"
        "player_match_stats"  "1"
        "player_weapons"      "0"
    }}
}}
'''

def _steam_libraries() -> list[str]:
    roots: list[str] = []
    if os.name == "nt":
        try:
            import winreg
            for hive, subkey, value_name in (
                (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
            ):
                try:
                    with winreg.OpenKey(hive, subkey) as key:
                        value, _ = winreg.QueryValueEx(key, value_name)
                        if value: roots.append(str(value))
                except Exception: pass
        except Exception: pass
    for env_name in ("ProgramFiles(x86)", "ProgramFiles"):
        base = os.environ.get(env_name)
        if base: roots.append(os.path.join(base, "Steam"))
    libraries: list[str] = []
    for root in roots:
        root = os.path.normpath(os.path.expandvars(root))
        if os.path.isdir(root): libraries.append(root)
        for vdf in (os.path.join(root, "steamapps", "libraryfolders.vdf"),
                    os.path.join(root, "config", "libraryfolders.vdf")):
            try:
                with open(vdf, "r", encoding="utf-8", errors="ignore") as fh: text = fh.read()
            except Exception: continue
            for match in re.finditer(r'"path"\s+"([^"]+)"', text):
                path = match.group(1).replace("\\\\", "\\")
                if os.path.isdir(path): libraries.append(path)
    unique: list[str] = []
    for path in libraries:
        path = os.path.normpath(path)
        if path.lower() not in {item.lower() for item in unique}: unique.append(path)
    return unique

def find_cs2_dirs() -> list[str]:
    names = ("Counter-Strike Global Offensive", "Counter-Strike 2", "CS2")
    found: list[str] = []
    for library in _steam_libraries():
        for name in names:
            path = os.path.join(library, "steamapps", "common", name)
            if os.path.isdir(path) and path.lower() not in {item.lower() for item in found}: found.append(path)
    return found

def find_cs2_cfg_dir() -> Optional[str]:
    for root in find_cs2_dirs():
        for relative in (os.path.join("game", "csgo", "cfg"), os.path.join("csgo", "cfg")):
            path = os.path.join(root, relative)
            if os.path.isdir(path): return path
    return None

def install_gsi_cfg(port: int, cfg_dir: Optional[str] = None) -> tuple[Optional[str], str]:
    folder = cfg_dir or find_cs2_cfg_dir()
    if not folder: return None, "папка game/csgo/cfg не найдена"
    folder = os.path.abspath(folder)
    if os.path.basename(folder).lower() == "csgo": folder = os.path.join(folder, "cfg")
    elif os.path.basename(folder).lower() == "game": folder = os.path.join(folder, "csgo", "cfg")
    if not os.path.isdir(folder): return None, f"папка не существует: {folder}"
    path = os.path.join(folder, GSI_CFG_NAME)
    try:
        with open(path, "w", encoding="utf-8") as fh: fh.write(gsi_cfg_text(port))
        return path, ""
    except Exception as exc: return None, str(exc)

# ================================================================== memory io

DUMPER_URL = "https://raw.githubusercontent.com/a2x/cs2-dumper/main/output/"
MEMORY_CACHE_FILE = os.path.join(BASE_DIR, "music_offsets_cache.json")
ENTITY_CHUNK_SHIFT = 9
ENTITY_CHUNK_SIZE = 512
ENTITY_CHUNK_BASE = 0x10
ENTITY_STRIDE_CANDIDATES = (0x70, 0x78)
TEAM_T = 2
TEAM_CT = 3
_dumper_data: Optional[dict] = None
_dumper_at = 0.0
_dumper_failed_at = 0.0

def _read_local_offsets() -> Optional[dict]:
    for path in (MEMORY_CACHE_FILE, os.path.join(BASE_DIR, "cs2_offsets_cache.json")):
        try:
            with open(path, "r", encoding="utf-8") as fh: data = json.load(fh)
        except Exception: continue
        if isinstance(data, dict) and data.get("offsets") and data.get("client"): return data
    return None

def load_dumper_data(force: bool = False) -> Optional[dict]:
    global _dumper_data, _dumper_at, _dumper_failed_at
    now = time.monotonic()
    if _dumper_data is not None and not force and now - _dumper_at < 600.0: return _dumper_data
    local = _read_local_offsets()
    if local is not None and not force:
        try: age = time.time() - os.path.getmtime(MEMORY_CACHE_FILE)
        except OSError: age = 0.0
        if age < 24 * 3600:
            _dumper_data = local
            _dumper_at = now
            return local
    if not force and local is None and now - _dumper_failed_at < 30.0: return None
    try:
        with urllib.request.urlopen(DUMPER_URL + "offsets.json", timeout=6) as response: offsets = json.loads(response.read().decode("utf-8"))
        with urllib.request.urlopen(DUMPER_URL + "client_dll.json", timeout=6) as response: client = json.loads(response.read().decode("utf-8"))
        data = {"offsets": offsets, "client": client}
        try:
            with open(MEMORY_CACHE_FILE, "w", encoding="utf-8") as fh: json.dump(data, fh)
        except Exception: pass
        _dumper_data = data
        _dumper_at = now
        return data
    except Exception:
        _dumper_failed_at = now
        if local is not None:
            _dumper_data = local
            _dumper_at = now
            return local
        return None

def _walk_field(classes: dict, class_name: str, field: str, default=None):
    seen: set[str] = set()
    name: Optional[str] = class_name
    while name and name not in seen:
        seen.add(name)
        entry = classes.get(name) or {}
        fields = entry.get("fields") or {}
        if field in fields: return fields[field]
        name = entry.get("parent")
    return default

class MemoryOffsets:
    def __init__(self, data: dict) -> None:
        try:
            client = data["offsets"]["client.dll"]
            classes = data["client"]["client.dll"]["classes"]
        except (KeyError, TypeError) as exc: raise RuntimeError("в данных offsets нет client.dll") from exc
        def required(name: str) -> int:
            try: return int(client[name])
            except (KeyError, TypeError, ValueError) as exc: raise RuntimeError(f"нет offset {name}") from exc
        def field(class_name: str, name: str) -> int:
            value = _walk_field(classes, class_name, name, None)
            if value is None: raise RuntimeError(f"нет поля {class_name}.{name}")
            return int(value)
        def optional(class_name: str, name: str) -> int:
            value = _walk_field(classes, class_name, name, 0)
            try: return int(value or 0)
            except (TypeError, ValueError): return 0
        self.entity_list = required("dwEntityList")
        self.local_controller = required("dwLocalPlayerController")
        self.local_pawn = required("dwLocalPlayerPawn")
        self.game_rules = required("dwGameRules")
        self.planted_c4 = int(client.get("dwPlantedC4") or 0)
        self.team = field("C_BaseEntity", "m_iTeamNum")
        self.health = optional("C_BaseEntity", "m_iHealth")
        self.life_state = optional("C_BaseEntity", "m_lifeState")
        self.player_pawn_handle = field("CCSPlayerController", "m_hPlayerPawn")
        self.pawn_is_alive = optional("CCSPlayerController", "m_bPawnIsAlive")
        self.mvps = optional("CCSPlayerController", "m_iMVPs")
        self.action_tracking = optional("CCSPlayerController", "m_pActionTrackingServices")
        self.round_kills = optional("CCSPlayerController_ActionTrackingServices", "m_iNumRoundKills")
        self.round_headshots = optional("CCSPlayerController_ActionTrackingServices", "m_iNumRoundKillsHeadshots")
        self.bomb_planted = optional("C_CSGameRules", "m_bBombPlanted")
        self.warmup = optional("C_CSGameRules", "m_bWarmupPeriod")
        self.game_phase = optional("C_CSGameRules", "m_gamePhase")
        self.round_end_reason = optional("C_CSGameRules", "m_eRoundWinReason")
        self.round_end_reason2 = optional("C_CSGameRules", "m_eRoundEndReason")
        self.round_end_winner = optional("C_CSGameRules", "m_iRoundEndWinnerTeam")
        self.round_win_status = optional("C_CSGameRules", "m_iRoundWinStatus")
        self.round_start_count = optional("C_CSGameRules", "m_nRoundStartCount")
        self.round_end_count = optional("C_CSGameRules", "m_nRoundEndCount")
        self.match_end_count = optional("C_CSGameRules", "m_nMatchEndCount")
        self.round_time = optional("C_CSGameRules", "m_iRoundTime")
        self.freeze_time = optional("C_CSGameRules", "m_iFreezeTime")
        self.freeze_period = optional("C_CSGameRules", "m_bFreezePeriod")
        self.has_match_started = optional("C_CSGameRules", "m_bHasMatchStarted")
        self.total_rounds = optional("C_CSGameRules", "m_totalRoundsPlayed")
        self.round_results = optional("C_CSGameRules", "m_iMatchStats_RoundResults")
        self.c4_defused = optional("C_PlantedC4", "m_bBombDefused")
        self.c4_exploded = optional("C_PlantedC4", "m_bHasExploded")

class MemoryMonitor:
    def __init__(self, host) -> None:
        self.host = host
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._pm = None
        self._client = 0
        self._client_size = 0
        self._stride = ENTITY_STRIDE_CANDIDATES[0]
        self._off: Optional[MemoryOffsets] = None
        self._attached = False
        self._in_game = False
        self._error = ""
        self._prev_start: Optional[int] = None
        self._prev_end: Optional[int] = None
        self._prev_match_end: Optional[int] = None
        self._prev_match_started: Optional[bool] = None
        self._prev_phase = 0
        self._prev_mvps: Optional[int] = None
        self._prev_kills: Optional[int] = None
        self._prev_headshots: Optional[int] = None
        self._prev_alive: Optional[bool] = None
        self._prev_bomb: Optional[bool] = None
        self._prev_defused: Optional[bool] = None
        self._prev_exploded: Optional[bool] = None
        self._ct_score = 0
        self._t_score = 0
        self._match_active = False
        self._round_kill_base = 0
        self._round_headshot_base = 0
        self._round_won = False  # Флаг победы в раунде
        self._round_started_at: Optional[float] = None  # monotonic, старт раунда
        self._round_live_at: Optional[float] = None  # monotonic, конец фризтайма
        self._prev_freeze_period: Optional[bool] = None
        self._ten_fired = False  # «последние 10 секунд» уже сыграли
        # --- детект лобби / карты (см. _process) ---
        self._menu_last_attempt = 0.0   # когда последний раз пробовали включить меню-трек
        self._menu_since: Optional[float] = None  # с какого момента мы «не в игре»
        self._last_in_game_at = 0.0     # когда последний раз точно были на карте

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive(): return
            self._stop.clear()
            self._thread = threading.Thread(target=self._loop, name="music-memory", daemon=True)
            self._thread.start()
    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread.is_alive(): thread.join(timeout=2.0)
        with self._lock: self._thread = None
    def snapshot(self) -> dict:
        with self._lock:
            return {"running": self._thread is not None and self._thread.is_alive(), "attached": self._attached, "in_game": self._in_game, "error": self._error, "ct_score": self._ct_score, "t_score": self._t_score}
    def _loop(self) -> None:
        try:
            while not self._stop.is_set():
                if not self._attached:
                    if not self._attach(): self._stop.wait(2.0); continue
                try:
                    state = self._collect()
                    self._process(state)
                except Exception as exc:
                    self._detach()
                    with self._lock: self._error = f"чтение памяти: {exc}"
                    self._stop.wait(1.0); continue
                self._stop.wait(0.08)
        finally: self._detach()
    def _attach(self) -> bool:
        if os.name != "nt":
            with self._lock: self._error = "чтение памяти доступно только в Windows"; return False
        try: import pymem; import pymem.process
        except Exception as exc:
            with self._lock: self._error = f"нужен pymem: {exc}"; return False
        try: pm = pymem.Pymem("cs2.exe")
        except Exception:
            with self._lock: self._error = "ожидание cs2.exe"; return False
        try: module = pymem.process.module_from_name(pm.process_handle, "client.dll")
        except Exception:
            try: pm.close_process()
            except Exception: pass
            with self._lock: self._error = "client.dll не найден"; return False
        data = load_dumper_data()
        if not data:
            try: pm.close_process()
            except Exception: pass
            with self._lock: self._error = "нет offsets (проверь интернет)"; return False
        try: offsets = MemoryOffsets(data)
        except Exception as exc:
            try: pm.close_process()
            except Exception: pass
            with self._lock: self._error = str(exc); return False
        with self._lock:
            self._pm = pm
            self._client = module.lpBaseOfDll
            self._client_size = module.SizeOfImage
            self._off = offsets
            self._attached = True
            self._error = ""
            self._prev_start = None; self._prev_end = None; self._prev_match_end = None
            self._prev_match_started = None; self._prev_phase = 0
            self._prev_mvps = None; self._prev_kills = None; self._prev_headshots = None
            self._prev_alive = None; self._prev_bomb = None; self._prev_defused = None; self._prev_exploded = None
            self._ct_score = 0; self._t_score = 0; self._match_active = False
            self._round_kill_base = 0; self._round_headshot_base = 0
            self._round_won = False
            self._round_started_at = None; self._ten_fired = False
            self._round_live_at = None; self._prev_freeze_period = None
            self._menu_last_attempt = 0.0; self._menu_since = None; self._last_in_game_at = 0.0
        self._stride = self._detect_stride()
        return True
    def _detach(self) -> None:
        with self._lock: pm = self._pm; self._pm = None; self._attached = False; self._in_game = False
        if pm is not None:
            try: pm.close_process()
            except Exception: pass
    def _detect_stride(self) -> int:
        client = self._client; size = self._client_size
        try:
            list_ptr = self._u64(client + self._off.entity_list)
            if not list_ptr: return ENTITY_STRIDE_CANDIDATES[0]
            chunk = self._u64(list_ptr + ENTITY_CHUNK_BASE)
            if not chunk: return ENTITY_STRIDE_CANDIDATES[0]
        except Exception: return ENTITY_STRIDE_CANDIDATES[0]
        best_stride, best_score = ENTITY_STRIDE_CANDIDATES[0], -1
        for stride in ENTITY_STRIDE_CANDIDATES:
            score = 0
            for slot in range(1, 16):
                try:
                    instance = self._u64(chunk + stride * slot)
                    if not instance: continue
                    vtable = self._u64(instance)
                    if client <= vtable < client + size: score += 1
                except Exception: continue
            if score > best_score: best_stride, best_score = stride, score
        return best_stride
    def _u8(self, address: int) -> int: return self._pm.read_bytes(address, 1)[0]
    def _u32(self, address: int) -> int: return struct.unpack("<I", self._pm.read_bytes(address, 4))[0]
    def _i32(self, address: int) -> int: return struct.unpack("<i", self._pm.read_bytes(address, 4))[0]
    def _u64(self, address: int) -> int: return struct.unpack("<Q", self._pm.read_bytes(address, 8))[0]
    def _bool(self, address: int) -> bool: return bool(self._pm.read_bytes(address, 1)[0])
    def _entity(self, handle: int) -> int:
        if not handle: return 0
        index = handle & 0x7FFF
        list_ptr = self._u64(self._client + self._off.entity_list)
        if not list_ptr: return 0
        chunk = self._u64(list_ptr + ENTITY_CHUNK_BASE + 8 * (index >> ENTITY_CHUNK_SHIFT))
        if not chunk: return 0
        return self._u64(chunk + self._stride * (index & (ENTITY_CHUNK_SIZE - 1)))
    def _collect(self) -> Optional[dict]:
        off = self._off; client = self._client
        assert self._pm is not None and off is not None and client
        controller = self._u64(client + off.local_controller)
        if not controller: return None
        rules = self._u64(client + off.game_rules)
        if not rules: return None
        handle = self._u32(controller + off.player_pawn_handle) if off.player_pawn_handle else 0
        pawn = self._entity(handle) if handle else 0
        if not pawn:
            try: pawn = self._u64(client + off.local_pawn)
            except Exception: pawn = 0
        team = self._i32(controller + off.team) if off.team else 0
        if team not in (TEAM_T, TEAM_CT) and pawn and off.team: team = self._i32(pawn + off.team)
        alive: Optional[bool] = None
        if off.pawn_is_alive: alive = self._bool(controller + off.pawn_is_alive)
        if pawn and off.health:
            try:
                if self._i32(pawn + off.health) <= 0: alive = False
            except Exception: pass
        kills: Optional[int] = None; headshots: Optional[int] = None
        if off.action_tracking:
            action = self._u64(controller + off.action_tracking)
            if action:
                if off.round_kills: kills = self._i32(action + off.round_kills)
                if off.round_headshots: headshots = self._i32(action + off.round_headshots)
        c4 = 0
        if off.planted_c4:
            try: c4 = self._u64(client + off.planted_c4)
            except Exception: c4 = 0
        defused = bool(self._bool(c4 + off.c4_defused)) if c4 and off.c4_defused else False
        exploded = bool(self._bool(c4 + off.c4_exploded)) if c4 and off.c4_exploded else False
        return {"rules": rules, "team": team, "warmup": self._bool(rules + off.warmup) if off.warmup else False,
                "start_count": self._i32(rules + off.round_start_count) if off.round_start_count else 0,
                "end_count": self._i32(rules + off.round_end_count) if off.round_end_count else 0,
                "match_end_count": self._i32(rules + off.match_end_count) if off.match_end_count else 0,
                "has_started": self._bool(rules + off.has_match_started) if off.has_match_started else False,
                "round_end_reason": (self._i32(rules + off.round_end_reason) if off.round_end_reason else 0),
                "round_end_reason2": (self._i32(rules + off.round_end_reason2) if off.round_end_reason2 else 0),
                "round_end_winner": self._i32(rules + off.round_end_winner) if off.round_end_winner else 0,
                "round_win_status": self._i32(rules + off.round_win_status) if off.round_win_status else 0,
                "round_time": self._i32(rules + off.round_time) if off.round_time else 0,
                "freeze_time": self._i32(rules + off.freeze_time) if off.freeze_time else 0,
                "freeze_period": self._bool(rules + off.freeze_period) if off.freeze_period else False,
                "bomb_planted": self._bool(rules + off.bomb_planted) if off.bomb_planted else False,
                "game_phase": self._i32(rules + off.game_phase) if off.game_phase else 0,
                "c4_defused": defused, "c4_exploded": exploded, "kills": kills, "headshots": headshots,
                "alive": alive, "mvps": self._i32(controller + off.mvps) if off.mvps else None}

    def _process(self, state: Optional[dict]) -> None:
        now = time.monotonic()

        # --- ЛОББИ / КАРТА ---
        # state is None: движок ещё не отдал контроллер/правила — это главное меню
        # или загрузка карты. Если только что были в игре, музыку не трогаем,
        # чтобы загрузка между картами не включала меню-трек.
        if state is None:
            if self._last_in_game_at and now - self._last_in_game_at < 12.0:
                return
            self._set_in_game(False)
            self._apply_menu_music(False, now)
            return

        host = self.host; team = state["team"]
        if team in (TEAM_T, TEAM_CT): host.set_local_team(team)
        warmup = bool(state["warmup"])

        # В лобби: команда 0 и счётчики раундов нулевые.
        # На карте (варм/матч/смерть/тренировочная карта): команда 2/3
        # ИЛИ уже идёт счёт раундов/матча. game_phase для этого не годится —
        # в лобби, в мастерской и в матче он одинаковый (1).
        in_game = self._is_in_game(state)
        if in_game:
            self._last_in_game_at = now
        self._set_in_game(in_game)
        self._apply_menu_music(in_game, now)
        
        # Сброс флага победы при старте нового раунда или матча
        if self._prev_start is None or (state["start_count"] != self._prev_start and state["start_count"] > self._prev_start):
             self._round_won = False

        if self._prev_start is None:
            # Инициализация переменных при первом запуске
            self._prev_start = state["start_count"]; self._prev_end = state["end_count"]
            self._prev_match_end = state["match_end_count"]; self._prev_match_started = state["has_started"]
            self._prev_phase = state.get("game_phase", 0); self._prev_mvps = state["mvps"]
            self._prev_kills = state["kills"]; self._prev_headshots = state["headshots"]
            self._prev_alive = state["alive"]; self._prev_bomb = state["bomb_planted"]
            self._prev_defused = state["c4_defused"]; self._prev_exploded = state["c4_exploded"]
            self._prev_freeze_period = state.get("freeze_period")
            self._round_kill_base = state["kills"] or 0; self._round_headshot_base = state["headshots"] or 0
            self._match_active = state.get("game_phase", 0) >= 2
            
            
            self._seed_scores(state["rules"])
            
            return
        
        phase = state.get("game_phase", 0)
        if phase >= 2 and self._prev_phase < 2:
            if not self._match_active: self._match_active = True; host.fire("match_found", "memory")
        self._prev_phase = phase
        if state["has_started"] and not self._prev_match_started:
            if not self._match_active and not warmup: self._match_active = True; host.fire("match_found", "memory")
        self._prev_match_started = state["has_started"]
        
        start = state["start_count"]
        if start != self._prev_start:
            if start > self._prev_start:
                for _ in range(min(3, start - self._prev_start)):
                    if warmup: continue
                    self._reset_round_state(state)
                    self._round_started_at = time.monotonic()
                    self._round_live_at = None
                    self._ten_fired = False
                    if not self._match_active: self._match_active = True; host.fire("match_found", "memory")
                    host.fire("round_start", "memory")
            else: self._ct_score = 0; self._t_score = 0; self._match_active = False; self._reset_round_state(state)
            self._prev_start = start

        # Матч закончился вместе с этим раундом? Тогда конец раунда молчит,
        # чтобы не перебить победу/поражение.
        match_ending = (self._prev_match_end is not None
                        and state["match_end_count"] > self._prev_match_end)

        end = state["end_count"]
        round_just_ended = False
        if end != self._prev_end:
            if end > self._prev_end:
                round_just_ended = True
                for _ in range(min(3, end - self._prev_end)):
                    if not warmup: self._finish_round(state, quiet=match_ending)
            self._prev_end = end

        # Отслеживаем конец фризтайма — от него считаем таймер раунда.
        freeze_period = bool(state.get("freeze_period"))
        if self._prev_freeze_period is None:
            self._prev_freeze_period = freeze_period
        elif self._prev_freeze_period and not freeze_period:
            self._round_live_at = time.monotonic()
        self._prev_freeze_period = freeze_period

        # «Последние 10 секунд» — для раунда ИЛИ для бомбы
        if (not warmup and self._match_active and not round_just_ended
                and not freeze_period and not self._ten_fired):
            
            remaining = None
            BOMB_TIMER = 40.0  # Время до взрыва бомбы в CS2
            
            planted_now = bool(state.get("bomb_planted"))
            
            if planted_now:
                # Бомба заложена — считаем остаток до взрыва
                # Примечание: для точного отсчета бомбы через память нужен timestamp закладки, 
                # но в текущей реализации MemoryMonitor его нет, используем фазу или общий таймер
                # В GSI это работает лучше, но здесь попробуем оценить по общему времени раунда
                remaining = self._round_remaining(state) 
            else:
                # Бомбы нет — считаем остаток раунда
                remaining = self._round_remaining(state)
            
            if remaining is not None and 0.0 < remaining <= 10.0:
                self._ten_fired = True
                host.fire("round_ten_seconds", "memory")
            
        planted = state["bomb_planted"]
        if self._prev_bomb is None: self._prev_bomb = planted
        elif planted != self._prev_bomb:
            if planted and not warmup and not self._round_won:
                host.fire("bomb_planted", "memory")
            self._prev_bomb = planted
            
        for value, key in ((state["c4_defused"], "bomb_defused"), (state["c4_exploded"], "bomb_exploded")):
            field = "_prev_defused" if key == "bomb_defused" else "_prev_exploded"
            previous = getattr(self, field)
            if previous is None: setattr(self, field, value)
            elif value and not previous and not warmup and not self._round_won:
                host.fire(key, "memory"); setattr(self, field, value)
            else: setattr(self, field, value)
            
        kills = state["kills"]
        if kills is not None:
            headshots = state["headshots"] or 0; previous_kills = self._prev_kills
            if previous_kills is None or kills < previous_kills:
                self._prev_kills = kills; self._prev_headshots = headshots
                self._round_kill_base = kills; self._round_headshot_base = headshots
            elif kills > previous_kills:
                delta = min(5, kills - previous_kills)
                headshot_delta = max(0, min(delta, headshots - (self._prev_headshots or 0)))
                self._prev_kills = kills; self._prev_headshots = headshots
                round_kills = kills - self._round_kill_base
                
                if not warmup:
                    # Определяем, был ли переход через порог 5 киллов
                    previous_round_kills = round_kills - delta
                    crossed_ace_threshold = (previous_round_kills < 5 and round_kills >= 5)
                    
                    for index in range(delta):
                        current_round_kill = previous_round_kills + index + 1
                        
                        # Если это 5-й килл (переход через порог) - играем Ace
                        if crossed_ace_threshold and current_round_kill == 5:
                            host.fire("ace", "memory")
                        elif index < headshot_delta:
                            host.fire("kill_headshot", "memory")
                        else:
                            host.fire("player_kill", "memory")

        alive = state["alive"]
        if alive is not None:
            if self._prev_alive is None: self._prev_alive = alive
            elif self._prev_alive and not alive and not warmup: host.fire("player_death", "memory"); self._prev_alive = alive
            else: self._prev_alive = alive
            
        mvps = state["mvps"]
        if mvps is not None:
            if self._prev_mvps is None or mvps < self._prev_mvps: self._prev_mvps = mvps
            elif mvps > self._prev_mvps:
                delta = min(3, mvps - self._prev_mvps); self._prev_mvps = mvps
                if not warmup:
                    for _ in range(delta): host.fire("round_mvp", "memory")
                    
        match_end = state["match_end_count"]
        if match_end != self._prev_match_end:
            if match_end > self._prev_match_end:
                for _ in range(min(2, match_end - self._prev_match_end)): self._finish_match(team)
            self._prev_match_end = match_end

    @staticmethod
    def _is_in_game(state: Optional[dict]) -> bool:
        """Лобби/главное меню против карты (включая тренировочную) и матча."""
        if not state:
            return False
        try:
            team = int(state.get("team") or 0)
            start = int(state.get("start_count") or 0)
            end = int(state.get("end_count") or 0)
            match_end = int(state.get("match_end_count") or 0)
        except (TypeError, ValueError):
            return False
        return team in (TEAM_T, TEAM_CT) or start > 0 or end > 0 or match_end > 0

    def _set_in_game(self, value: bool) -> None:
        with self._lock:
            self._in_game = bool(value)

    def _apply_menu_music(self, in_game: bool, now: float) -> None:
        """Включает меню-трек только вне карты (лобби/главное меню)."""
        host = self.host
        player = host.player
        if in_game:
            self._menu_since = None
            if player.is_event_looping("menu_music"):
                player.stop_event_sound()
            return

        if self._menu_since is None:
            self._menu_since = now
        # Небольшая задержка: короткие переходы между картами не должны
        # запускать меню-музыку.
        if now - self._menu_since < 3.0:
            return
        if not player.has_usable_clip("menu_music"):
            return
        if player.is_event_looping("menu_music"):
            return
        if now - self._menu_last_attempt < 2.0:
            return
        self._menu_last_attempt = now
        try:
            channel = getattr(player, "_event_channel", None)
            if channel is not None and not channel.get_busy():
                host.fire("menu_music", "memory")
        except Exception:
            pass

    def _reset_round_state(self, state: Optional[dict] = None) -> None:
        data = state or {}
        kills = data.get("kills") or 0; headshots = data.get("headshots") or 0
        self._round_kill_base = kills; self._round_headshot_base = headshots
        self._prev_kills = kills; self._prev_headshots = headshots
        # Флаги бомбы берём из текущего состояния, а не сбрасываем в False:
        # иначе застрявший в памяти флаг "взорвалась" заново запускает звук
        # на каждом старте раунда (в тренировочных картах — постоянно).
        self._prev_alive = None
        self._prev_bomb = bool(data.get("bomb_planted"))
        self._prev_defused = bool(data.get("c4_defused"))
        self._prev_exploded = bool(data.get("c4_exploded"))
        self._round_won = False # Сброс флага победы
        self._ten_fired = False
        self._round_live_at = None

    def _round_remaining(self, state: dict) -> Optional[float]:
        """Сколько секунд осталось до конца раунда (по таймеру раунда)."""
        round_time = int(state.get("round_time") or 0)
        if round_time <= 0:
            return None
        if self._round_live_at is not None:
            elapsed = time.monotonic() - self._round_live_at
        elif self._round_started_at is not None:
            freeze = max(0, int(state.get("freeze_time") or 0))
            elapsed = time.monotonic() - self._round_started_at - freeze
        else:
            return None
        return round_time - elapsed

    def _finish_round(self, state: dict, quiet: bool = False) -> None:
        if not quiet:
            self.host.fire("round_end", "memory")
            reasons = {state.get("round_end_reason", 0), state.get("round_end_reason2", 0)}
            if 7 in reasons: self.host.fire("bomb_defused", "memory")
            elif 1 in reasons: self.host.fire("bomb_exploded", "memory")
        
        winner = state["round_end_winner"]
        if winner not in (TEAM_T, TEAM_CT):
            status = state.get("round_win_status", 0)
            winner = TEAM_CT if status == 1 else TEAM_T if status == 2 else 0
            
        if winner == TEAM_T: self._t_score += 1
        elif winner == TEAM_CT: self._ct_score += 1
        
        # Если наша команда победила, ставим флаг
        my_team = state.get("team", 0)
        if my_team not in (TEAM_T, TEAM_CT): my_team = 0
        if winner == my_team:
            self._round_won = True

    def _finish_match(self, team: int) -> None:
        if self._ct_score == self._t_score: key = "match_draw"
        elif ((team == TEAM_CT and self._ct_score > self._t_score) or (team == TEAM_T and self._t_score > self._ct_score)): key = "match_win"
        else: key = "match_loss"
        self.host.fire(key, "memory"); self._ct_score = 0; self._t_score = 0; self._match_active = False
        self._prev_start = None; self._prev_end = None
        self._round_won = False # Сброс флага победы
        self._round_started_at = None; self._ten_fired = False
        self._round_live_at = None

    def _seed_scores(self, rules: int) -> None:
        off = self._off
        if not off or not rules or not off.total_rounds or not off.round_results: return
        try:
            rounds = max(0, min(30, self._i32(rules + off.total_rounds)))
            values = [self._i32(rules + off.round_results + 4 * index) for index in range(rounds)]
        except Exception: return
        if not values: return
        if all(value in (0, TEAM_T, TEAM_CT) for value in values):
            self._ct_score = sum(1 for value in values if value == TEAM_CT)
            self._t_score = sum(1 for value in values if value == TEAM_T)
        elif all(value in (0, 1, 2) for value in values):
            self._ct_score = sum(1 for value in values if value == 1)
            self._t_score = sum(1 for value in values if value == 2)

EVENT_COOLDOWN = {
    "round_start": 1.2, "round_end": 0.8, "player_kill": 0.30, "kill_headshot": 0.30,
    "ace": 0.8, "player_death": 0.9, "round_mvp": 0.8, "bomb_planted": 0.8,
    "bomb_defused": 0.8, "bomb_exploded": 0.8, "match_found": 2.0, "match_win": 2.0,
    "match_loss": 2.0, "match_draw": 2.0, "round_ten_seconds": 3.0,
}

# Порядок важности звуков при одновременном срабатывании:
# эйс → MVP → победа/поражение → конец раунда.
# Играет только самый важный, остальные в этот момент не играют.
MATCH_RESULT_EVENTS = ("match_win", "match_loss", "match_draw")
IMPORTANT_EVENTS = ("ace", "round_mvp", "match_win", "match_loss", "match_draw")
PRIORITY_HOLD_MAX = 5.0  # сек: максимум, сколько важный звук держит приоритет
EVENT_PRIORITY = {
    "ace": 100,
    "round_mvp": 90,
    "match_win": 80, "match_loss": 80, "match_draw": 80,
    "match_found": 60,
    "round_ten_seconds": 45,
    "bomb_exploded": 40, "bomb_defused": 40, "bomb_planted": 40,
    "round_start": 30,
    "round_end": 20,
    "kill_headshot": 15,
    "player_kill": 10, "player_death": 10,
    "menu_music": 5,
}

PRIORITY_HOLD_TIME = 2.5 

class EventMonitor:
    def __init__(self, music_player: MusicPlayer):
        self.player = music_player
        self._lock = threading.RLock()
        self._listeners: list[Callable[[str, str, bool], None]] = []
        self._stop = threading.Event()
        self._running = False
        self._memory: Optional[MemoryMonitor] = None
        self._gsi: Optional[GSIServer] = None
        self._log_thread: Optional[threading.Thread] = None
        self._log_path: Optional[str] = None
        self._log_pos = 0; self._log_lines = 0; self._gsi_packets = 0; self._total_events = 0
        self._counters: Counter = Counter()
        self._last_event = ""; self._last_event_at = 0.0; self._last_fire: dict[str, float] = {}
        self._last_gsi_at = 0.0; self._state: dict = {}; self._seen = False
        self._local_name = str(profile_manager.data.get("player_name") or "").strip()
        self._local_team = ""
        self._port = int(profile_manager.data.get("gsi_port", DEFAULT_GSI_PORT))
        self._gsi_error = ""; self._log_error = ""
        self._round_won = False 
        self._ten_fired = False
        
        # --- НОВЫЕ ПЕРЕМЕННЫЕ ДЛЯ ПРИОРИТЕТА ---
        self._priority_until = 0.0  # Время, до которого действует высокий приоритет
        self._current_priority_level = 0 # Текущий уровень приоритета
        # --------------------------------------
        # В момент важного события играет только самое приоритетное.
        self._priority_level = 0

    def add_listener(self, callback: Callable[[str, str, bool], None]) -> None:
        with self._lock:
            if callback not in self._listeners: self._listeners.append(callback)
    def remove_listener(self, callback: Callable[[str, str, bool], None]) -> None:
        with self._lock:
            if callback in self._listeners: self._listeners.remove(callback)
    def _emit(self, key: str, source: str, played: bool) -> None:
        with self._lock: listeners = list(self._listeners)
        for callback in listeners:
            try: callback(key, source, played)
            except Exception: pass
    @property
    def port(self) -> int:
        with self._lock: return self._port
    def set_player_name(self, name: str) -> None:
        with self._lock: self._local_name = str(name or "").strip()
    def set_local_team(self, team) -> None:
        try: number = int(team)
        except (TypeError, ValueError): return
        with self._lock: self._local_team = "CT" if number == TEAM_CT else "T" if number == TEAM_T else ""
    def start(self) -> None:
        with self._lock:
            if self._running: return
            self._running = True; self._stop.clear()
            want_memory = bool(profile_manager.data.get("memory_enabled", True))
            want_gsi = bool(profile_manager.data.get("gsi_enabled", False))
            want_log = bool(profile_manager.data.get("log_enabled", False))
        if want_memory: self._start_memory()
        if want_gsi: self._start_gsi()
        if want_log: self._start_log()
    def stop(self) -> None:
        with self._lock:
            if not self._running: return
            self._running = False; self._stop.set()
            memory = self._memory; self._memory = None
            gsi = self._gsi; self._gsi = None
            log_thread = self._log_thread; self._log_thread = None
        if memory is not None: memory.stop()
        if gsi is not None: gsi.stop()
        if log_thread is not None and log_thread.is_alive(): log_thread.join(timeout=1.0)
    def restart(self) -> None: self.stop(); self.start()
    def _start_memory(self) -> None:
        with self._lock:
            memory = self._memory
            if memory is None: memory = MemoryMonitor(self); self._memory = memory
        memory.start()
    def _start_gsi(self) -> None:
        base_port = int(profile_manager.data.get("gsi_port", DEFAULT_GSI_PORT))
        last_error = ""
        for offset in range(12):
            port = base_port + offset
            try: server = GSIServer(port, self._handle_gsi)
            except Exception as exc: last_error = str(exc); continue
            server.start()
            with self._lock:
                self._gsi = server; self._port = port; self._gsi_error = ""
                profile_manager.data["gsi_port"] = port
            profile_manager.save()
            return
        with self._lock: self._gsi_error = last_error or "не удалось открыть порт"
        
    def _handle_gsi(self, data: dict) -> None:
        if not isinstance(data, dict) or not data: return
        now = time.monotonic(); events: list[str] = []
        with self._lock:
            self._gsi_packets += 1; self._last_gsi_at = now
            prev = self._state; first = not self._seen
            def integer(value, fallback=None):
                try:
                    if value is None or value == "": return fallback
                    return int(value)
                except (TypeError, ValueError): return fallback
            player_data = data.get("player") or {}; state = player_data.get("state") or {}
            stats = player_data.get("match_stats") or {}; round_data = data.get("round") or {}
            map_data = data.get("map") or {}
            name = str(player_data.get("name") or "").strip()
            if name: self._local_name = name
            team = str(player_data.get("team") or prev.get("team") or "")
            if team: self._local_team = team
            
            # Сброс флага победы при смене раунда
            round_num = integer(map_data.get("round"), prev.get("round"))
            if prev.get("round") is not None and round_num is not None and round_num > prev.get("round"):
                self._round_won = False
                self._ten_fired = False

            hp = integer(state.get("health"), prev.get("hp"))
            kills = integer(stats.get("kills"), prev.get("kills"))
            mvps = integer(stats.get("mvps"), prev.get("mvps"))
            round_kills = integer(state.get("round_kills"), prev.get("round_kills"))
            round_hs = integer(state.get("round_killhs"), prev.get("round_hs"))
            
            round_phase = str(round_data.get("phase") or prev.get("phase") or "")
            bomb = str(round_data.get("bomb") if "bomb" in round_data else (prev.get("bomb") or ""))
            map_phase = str(map_data.get("phase") or prev.get("map_phase") or "")
            map_name = str(map_data.get("name") or prev.get("map_name") or "")
            ct_score = integer((map_data.get("team_ct") or {}).get("score"), prev.get("ct_score"))
            t_score = integer((map_data.get("team_t") or {}).get("score"), prev.get("t_score"))
            win_team = str(round_data.get("win_team") or "")
            try:
                phase_ends_in = float((data.get("phase_countdowns") or {}).get("phase_ends_in"))
            except (TypeError, ValueError):
                phase_ends_in = None

            if not first:
                if hp is not None and prev.get("hp") is not None and hp <= 0 < prev.get("hp"): events.append("player_death")
                
                if kills is not None and prev.get("kills") is not None and kills > prev.get("kills"):
                    # Логика Ace Priority для GSI
                    is_ace = (round_kills is not None and round_kills >= 5)
                    if is_ace:
                         events.append("ace")
                    else:
                        if (round_hs is not None and prev.get("round_hs") is not None and round_hs > prev.get("round_hs") and self.player.has_usable_clip("kill_headshot")): 
                            events.append("kill_headshot")
                        else: 
                            events.append("player_kill")
                            
                if mvps is not None and prev.get("mvps") is not None and mvps > prev.get("mvps"): events.append("round_mvp")
                
                if round_num is not None and prev.get("round") is not None:
                    if round_num > prev.get("round"): events.append("round_start")
                    elif round_num < prev.get("round"): events.append("match_found")
                    
                if round_phase == "over" and prev.get("phase") != "over":
                    # Конец матча: играем победу/поражение, а не конец раунда.
                    if map_phase != "gameover":
                        events.append("round_end")
                    # Проверка победы для GSI
                    my_team = "CT" if self._local_team == "CT" else "T" if self._local_team == "T" else ""
                    if win_team and my_team and win_team == my_team:
                        self._round_won = True

                if (round_phase == "live" and phase_ends_in is not None
                        and 0.0 < phase_ends_in <= 10.0 and not self._ten_fired):
                    self._ten_fired = True
                    events.append("round_ten_seconds")
                        
                if bomb and bomb != prev.get("bomb"):
                    mapped = {"planted": "bomb_planted", "defused": "bomb_defused", "exploded": "bomb_exploded"}.get(bomb)
                    # Блокировка бомбы при победе
                    if mapped and not self._round_won:
                        events.append(mapped)
                        
                if map_name and prev.get("map_name") and map_name != prev.get("map_name"): events.append("match_found")
                if (map_phase == "live" and prev.get("map_phase") == "warmup"): events.append("match_found")
                if map_phase == "gameover" and prev.get("map_phase") != "gameover":
                    result = self._match_result(ct_score, t_score, team, win_team)
                    if result: events.append(result)
                    
            self._state = {"hp": hp, "kills": kills, "mvps": mvps, "round_kills": round_kills, "round_hs": round_hs,
                           "round": round_num, "phase": round_phase, "bomb": bomb, "map_phase": map_phase,
                           "map_name": map_name, "team": team, "ct_score": ct_score, "t_score": t_score}
            self._seen = True
        for key in events: self.fire(key, "gsi")

    @staticmethod
    def _match_result(ct_score, t_score, team: str, win_team: str) -> Optional[str]:
        if ct_score is None or t_score is None: return None
        if ct_score == t_score: return "match_draw"
        if team == "CT": return "match_win" if ct_score > t_score else "match_loss"
        if team == "T": return "match_win" if t_score > ct_score else "match_loss"
        return None
        
    def _start_log(self) -> None:
        self._log_thread = threading.Thread(target=self._log_loop, name="music-log", daemon=True)
        self._log_thread.start()
    def _candidate_logs(self) -> list[str]:
        candidates: list[str] = []
        configured = str(profile_manager.data.get("log_path") or "").strip()
        if configured: candidates.append(configured)
        cs2_log = find_cs2_console_log()
        if cs2_log: candidates.append(cs2_log)
        candidates.append(os.path.join(BASE_DIR, "cs_events.log"))
        candidates.append(os.path.join(BASE_DIR, "console.log"))
        unique: list[str] = []
        for path in candidates:
            if path and path not in unique: unique.append(path)
        return unique
    def _pick_log(self) -> Optional[str]:
        for path in self._candidate_logs():
            if os.path.isfile(path): return path
        return None
    def _log_loop(self) -> None:
        while not self._stop.is_set():
            if self._log_path is None:
                path = self._pick_log()
                if not path: self._stop.wait(1.5); continue
                self._log_path = path
                try: self._log_pos = os.path.getsize(path); self._log_error = ""
                except OSError: self._log_pos = 0
            path = self._log_path
            try:
                size = os.path.getsize(path)
                if size < self._log_pos: self._log_pos = 0
                if size == self._log_pos: self._stop.wait(0.25); continue
                with open(path, "rb") as fh:
                    fh.seek(self._log_pos); chunk = fh.read(); self._log_pos = fh.tell()
            except FileNotFoundError: self._log_path = None; self._log_pos = 0; self._stop.wait(1.0); continue
            except Exception as exc: self._log_error = str(exc); self._stop.wait(1.0); continue
            for raw_line in chunk.splitlines():
                self._log_lines += 1
                try: self._parse_log_line(raw_line.decode("utf-8", "ignore"))
                except Exception: pass
                
    def _parse_log_line(self, line: str) -> None:
        if not line or time.monotonic() - self._last_gsi_at < 3.0: return
        low = line.lower()
        local = (self._local_name or str(profile_manager.data.get("player_name") or "")).strip()
        any_kill = bool(profile_manager.data.get("log_any_kill", False))
        
        # Сброс флага при старте раунда в логах
        if 'world triggered "round_start"' in low:
            self._round_won = False
            
        kill = re.search(r'"([^"<]+)(?:<[^>]*>)*"\s+killed\s+"([^"<]+)(?:<[^>]*>)*"\s+with\s+"([^"]+)"(.*)', line, re.IGNORECASE)
        if kill:
            attacker = kill.group(1).strip(); victim = kill.group(2).strip()
            headshot = "headshot" in kill.group(4).lower()
            if local and attacker.casefold() == local.casefold(): 
                # Упрощенная логика для логов, так как сложно отследить точное количество киллов в реальном времени через парсинг строк без состояния
                self.fire("kill_headshot" if headshot else "player_kill", "log")
            elif local and victim.casefold() == local.casefold(): self.fire("player_death", "log")
            elif any_kill and not local: self.fire("kill_headshot" if headshot else "player_kill", "log")
            return
            
        if 'world triggered "round_start"' in low: self.fire("round_start", "log")
        elif 'world triggered "round_end"' in low:
            # Конец матча: конец раунда не играем, приоритет у победы/поражения.
            if "game over" not in low and "match over" not in low:
                self.fire("round_end", "log")
            # Попытка определить победу по логам (сложно, но можно по фразе "won the round")
            if "won the round" in low and local:
                 self._round_won = True # Грубая эвристика
                 
        elif "bomb has been planted" in low: 
            if not self._round_won: self.fire("bomb_planted", "log")
        elif "bomb has been defused" in low: 
            if not self._round_won: self.fire("bomb_defused", "log")
        elif "bomb has exploded" in low or "the bomb has exploded" in low: 
            if not self._round_won: self.fire("bomb_exploded", "log")
            
        elif "match found" in low or "match ready" in low: self.fire("match_found", "log")
        elif re.search(r"\b(?:counter-terrorists|terrorists)\s+win\b", low):
            winner = "CT" if "counter-terrorists" in low else "T"
            if "game over" in low or "match over" in low:
                team = self._local_team
                if team: self.fire("match_win" if winner == team else "match_loss", "log")
            else:
                self.fire("round_end", "log")
                if winner == self._local_team: self._round_won = True
                
        elif "was the mvp" in low:
            if not local or local.casefold() in low: self.fire("round_mvp", "log")
        elif local and re.search(rf'"{re.escape(local)}(?:<[^>]*>)*"[^\n]*(committed suicide|was killed|has died)', line, re.IGNORECASE):
            self.fire("player_death", "log")

    def _hold_seconds(self, key: str) -> float:
        """Сколько важный звук держит приоритет (длительность его клипа)."""
        try:
            clip = self.player.get_clip_info(key)
            duration = float(clip.get("end", 0.0)) - float(clip.get("start", 0.0))
        except Exception:
            duration = 0.0
        return max(0.8, min(PRIORITY_HOLD_MAX, duration or 2.0))

    def fire(self, name: str, source: str = "auto") -> bool:
        key = resolve_event(name)
        if not key: return False
        
        # --- ЛОГИРОВАНИЕ ---
        # print(f"[EVENT] Received: {name} (key: {key}) from {source}")
        
        now = time.monotonic()
        
        # --- ВАЖНОЕ ИСПРАВЛЕНИЕ: Сброс приоритета, если время истекло ---
        with self._lock:
            if now >= self._priority_until and self._priority_level > 0:
                self._priority_level = 0
                self._priority_until = 0.0

        # --- СПЕЦИАЛЬНАЯ ЛОГИКА ДЛЯ МЕНЮ/ЛОББИ ---
        if key == "menu_music":
            if self.player.is_event_looping("menu_music"):
                # print(f"[IGNORED] menu_music is already looping")
                return False
            
            # Безопасная проверка приоритета после сброса
            with self._lock:
                current_priority = self._priority_level
                
            if current_priority > EVENT_PRIORITY.get("menu_music", 0):
                 # print(f"[BLOCKED] menu_music blocked by higher priority event ({current_priority})")
                 return False

        cooldown = EVENT_COOLDOWN.get(key, 0.6)
        priority = EVENT_PRIORITY.get(key, 10)
        
        with self._lock:
            if now - self._last_fire.get(key, 0.0) < cooldown: 
                # print(f"[COOLDOWN] {key} is on cooldown")
                return False
                
            # Пока важное событие в приоритете, менее важные не играют.
            if now < self._priority_until and priority <= self._priority_level:
                # print(f"[PRIORITY] {key} blocked by active priority ({self._priority_level})")
                return False
                
            self._last_fire[key] = now; self._counters[key] += 1; self._total_events += 1
            self._last_event = key; self._last_event_at = now
            self._priority_level = priority
            self._priority_until = now + 0.2  # держим минимум до старта звука
            
        played = self.player.play_event(key, force=False, loop=(key == "menu_music"))
        
        with self._lock:
            if not played:
                # print(f"[FAILED] Could not play {key}")
                if self._priority_level <= priority:
                    self._priority_until = 0.0
                    self._priority_level = 0
            elif key in IMPORTANT_EVENTS and self._priority_level <= priority:
                hold_time = self._hold_seconds(key)
                self._priority_until = time.monotonic() + hold_time
                # print(f"[PLAYING] {key} (Priority held for {hold_time:.2f}s)")
            else:
                # print(f"[PLAYING] {key}")
                pass
                
        self._emit(key, source, played)
        return played

    def _get_clip_duration(self, key: str) -> float:
        """Получает длительность клипа для расчета времени блокировки приоритета."""
        try:
            clip = self.player.get_clip_info(key)
            duration = float(clip.get("end", 0.0)) - float(clip.get("start", 0.0))
            return max(0.5, duration) # Минимум 0.5 сек блокировки
        except Exception:
            return 1.0

    def test_event(self, name: str) -> bool:
        key = resolve_event(name)
        if not key: return False
        played = self.player.play_event(key, force=True)
        self._emit(key, "test", played)
        return played
    def snapshot(self) -> dict:
        with self._lock:
            memory = self._memory.snapshot() if self._memory is not None else {"running": False, "attached": False, "in_game": False, "error": "", "ct_score": 0, "t_score": 0}
            return {"running": self._running, "memory": memory, "gsi": self._gsi is not None, "gsi_port": self._port,
                    "gsi_packets": self._gsi_packets, "gsi_error": self._gsi_error, "log_path": self._log_path or "",
                    "log_lines": self._log_lines, "log_error": self._log_error, "events": self._total_events,
                    "counters": dict(self._counters), "last_event": self._last_event, "last_event_at": self._last_event_at,
                    "local_name": self._local_name, "local_team": self._local_team}
    def status_text(self) -> str:
        info = self.snapshot(); parts: list[str] = []
        memory = info["memory"]
        if profile_manager.data.get("memory_enabled", True):
            if memory["running"]:
                if memory["attached"]: parts.append("память: CS2" + (" · в игре" if memory["in_game"] else " · меню"))
                else: parts.append(f"память: {memory['error'] or 'ожидание cs2.exe'}")
            else: parts.append("память: поток не запущен")
            if memory["attached"] and (memory["ct_score"] or memory["t_score"]): parts.append(f"счёт {memory['ct_score']}:{memory['t_score']}")
        if profile_manager.data.get("gsi_enabled", False):
            if info["gsi"]: parts.append(f"GSI :{info['gsi_port']} · {info['gsi_packets']} пак.")
            elif info["gsi_error"]: parts.append(f"GSI ошибка: {info['gsi_error']}")
            else: parts.append("GSI выкл.")
        if profile_manager.data.get("log_enabled", False):
            if info["log_path"]: parts.append(f"лог: {os.path.basename(info['log_path'])} · {info['log_lines']} стр.")
            else: parts.append("лог не найден")
        if info["last_event"]:
            label = EVENTS.get(info["last_event"], {}).get("label", info["last_event"])
            parts.append(f"последнее: {label}")
        return " | ".join(parts)

monitor = EventMonitor(player)
def start_monitor() -> EventMonitor: monitor.start(); return monitor
def stop_monitor() -> None: monitor.stop()

# ======================================================================== GUI

BG = "#0f0f1a"; PANEL = "#171725"; PANEL2 = "#1e1e30"; BORDER = "#2c2c44"
FG = "#e8e8f2"; MUTED = "#8f8fa8"; ACCENT = "#7a40e3"; ACCENT2 = "#9b68f0"
GOOD = "#4bd97a"; BAD = "#e65050"; WARN = "#f0a93b"; SELECT = "#2a2050"
FONT = ("Segoe UI", 10); FONT_SMALL = ("Segoe UI", 9); FONT_BOLD = ("Segoe UI", 10, "bold"); FONT_TITLE = ("Segoe UI", 16, "bold")

class MusicApp:
    def __init__(self, root: tk.Tk, music_player: MusicPlayer, event_monitor: EventMonitor):
        self.root = root; self.player = music_player; self.monitor = event_monitor
        self.ui_queue: queue.Queue = queue.Queue()
        self.selected_key = "round_start"
        self._syncing_editor = False; self._progress_dragging = False
        self._drag_marker: Optional[str] = None; self._rows: dict[str, dict] = {}
        self._playhead_item = None; self._last_status_refresh = 0.0; self.gsi_note = ""
        self.root.title("BULL // Music"); self.root.configure(bg=BG)
        self.root.geometry("960x760"); self.root.minsize(820, 640)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.track_var = tk.StringVar(); self.time_var = tk.StringVar(value="0:00.00 / 0:00.00")
        self.last_event_var = tk.StringVar(value="событий пока нет"); self.status_var = tk.StringVar(value="")
        self.start_var = tk.StringVar(); self.end_var = tk.StringVar()
        self.nick_var = tk.StringVar(value=str(profile_manager.data.get("player_name") or ""))
        self.auto_var = tk.BooleanVar(value=bool(profile_manager.data.get("auto_play", True)))
        self.mem_var = tk.BooleanVar(value=bool(profile_manager.data.get("memory_enabled", True)))
        self.gsi_var = tk.BooleanVar(value=bool(profile_manager.data.get("gsi_enabled", False)))
        self.volume_game_var = tk.DoubleVar(value=self.player.volume_game)
        self.volume_menu_var = tk.DoubleVar(value=self.player.volume_menu)
        self.fade_in_var = tk.IntVar(value=int(profile_manager.data.get("fade_in_ms", 100)))
        self.fade_out_var = tk.IntVar(value=int(profile_manager.data.get("fade_out_ms", 200)))
        self.profile_var = tk.StringVar(value=profile_manager.current_profile_name)
        self._build_ui()
        self.monitor.add_listener(self._on_event_thread)
        self._sync_from_player(initial=True)
        self.root.after(80, self._tick)

    def _label(self, parent, text: str, font=FONT, fg=FG, bg=BG) -> tk.Label:
        return tk.Label(parent, text=text, font=font, fg=fg, bg=bg)
    def _button(self, parent, text: str, command, accent: bool = False, **kwargs) -> tk.Button:
        bg = ACCENT if accent else PANEL2; active = ACCENT2 if accent else BORDER
        return tk.Button(parent, text=text, command=command, font=FONT_SMALL, bg=bg, fg="#ffffff" if accent else FG,
                         activebackground=active, activeforeground="#ffffff" if accent else FG, relief="flat", bd=0,
                         padx=10, pady=5, cursor="hand2", highlightthickness=0, **kwargs)
    def _entry(self, parent, textvariable=None, width=12, **kwargs) -> tk.Entry:
        return tk.Entry(parent, textvariable=textvariable, width=width, font=FONT_SMALL, bg=PANEL2, fg=FG,
                        insertbackground=FG, relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER,
                        highlightcolor=ACCENT, **kwargs)
    def _check(self, parent, text: str, variable: tk.BooleanVar, command=None) -> tk.Checkbutton:
        return tk.Checkbutton(parent, text=text, variable=variable, command=command, font=FONT_SMALL, bg=PANEL, fg=FG,
                              activebackground=PANEL, activeforeground=FG, selectcolor=PANEL2, highlightthickness=0, bd=0, cursor="hand2")

    def _build_ui(self) -> None:
        outer = tk.Frame(self.root, bg=BG, padx=14, pady=10); outer.pack(fill="both", expand=True)
        
        header = tk.Frame(outer, bg=BG); header.pack(fill="x", pady=(0, 8))
        self._label(header, "BULL // MUSIC", font=FONT_TITLE, fg=ACCENT2).pack(side="left")
        
        prof_frame = tk.Frame(header, bg=BG)
        prof_frame.pack(side="left", padx=20)
        self._label(prof_frame, "Профиль:", font=FONT_SMALL, fg=MUTED).pack(side="left", padx=(0, 5))
        
        self.profile_combo = tk.OptionMenu(prof_frame, self.profile_var, *profile_manager.get_list(), command=self._change_profile)
        self.profile_combo.configure(bg=PANEL2, fg=FG, activebackground=BORDER, activeforeground=FG,
                                     relief="flat", bd=0, highlightthickness=0, font=FONT_SMALL, width=15)
        self.profile_combo.pack(side="left")
        
        self._button(prof_frame, "💾", self._save_current_profile, width=2).pack(side="left", padx=(5, 2))
        self._button(prof_frame, "🗑", self._delete_profile, width=2).pack(side="left", padx=2)
        self._button(prof_frame, "➕", self._new_profile_dialog, width=2).pack(side="left", padx=2)

        self.header_status = self._label(header, "", font=FONT_SMALL, fg=MUTED)
        self.header_status.pack(side="right", pady=(6, 0))

        track_bar = tk.Frame(outer, bg=PANEL, padx=10, pady=8, highlightbackground=BORDER, highlightthickness=1)
        track_bar.pack(fill="x")
        self._label(track_bar, "Трек", font=FONT_BOLD, bg=PANEL).pack(side="left", padx=(0, 8))
        track_entry = self._entry(track_bar, textvariable=self.track_var, width=42)
        track_entry.configure(state="readonly", readonlybackground=PANEL2)
        track_entry.pack(side="left", fill="x", expand=True)
        self.load_btn = self._button(track_bar, "Выбрать трек", self._choose_file, accent=True)
        self.load_btn.pack(side="left", padx=(8, 0))
        self._button(track_bar, "📥 Импорт", self._import_track, accent=False).pack(side="left", padx=(6, 0))
        self._button(track_bar, "GSI cfg", self._install_gsi).pack(side="left", padx=(6, 0))

        transport = tk.Frame(outer, bg=BG, pady=8); transport.pack(fill="x")
        self.play_btn = self._button(transport, "▶ Играть", self._toggle_track, accent=True)
        self.play_btn.pack(side="left")
        self._button(transport, "⏹ Стоп", self._stop_track).pack(side="left", padx=(6, 0))
        
        vol_frame = tk.Frame(transport, bg=BG); vol_frame.pack(side="left", padx=(16, 0))
        self._label(vol_frame, "Игра", font=FONT_SMALL, fg=MUTED).pack(side="left", padx=(0, 4))
        self.volume_game_scale = tk.Scale(vol_frame, from_=0.0, to=1.0, resolution=0.01, orient="horizontal",
                                          showvalue=False, length=90, bg=BG, fg=FG, troughcolor=PANEL2,
                                          activebackground=ACCENT2, highlightthickness=0, bd=0, command=self._on_volume_game)
        self.volume_game_scale.set(self.player.volume_game); self.volume_game_scale.pack(side="left")
        self.volume_game_label = self._label(vol_frame, f"{int(self.player.volume_game * 100)}%", font=FONT_SMALL, fg=MUTED)
        self.volume_game_label.pack(side="left", padx=(4, 10))

        self._label(vol_frame, "Меню", font=FONT_SMALL, fg=MUTED).pack(side="left", padx=(0, 4))
        self.volume_menu_scale = tk.Scale(vol_frame, from_=0.0, to=1.0, resolution=0.01, orient="horizontal",
                                          showvalue=False, length=90, bg=BG, fg=FG, troughcolor=PANEL2,
                                          activebackground=ACCENT2, highlightthickness=0, bd=0, command=self._on_volume_menu)
        self.volume_menu_scale.set(self.player.volume_menu); self.volume_menu_scale.pack(side="left")
        self.volume_menu_label = self._label(vol_frame, f"{int(self.player.volume_menu * 100)}%", font=FONT_SMALL, fg=MUTED)
        self.volume_menu_label.pack(side="left", padx=(4, 0))

        self._label(transport, "Файл", font=FONT_SMALL, fg=MUTED).pack(side="right", padx=(0, 6))
        self.last_event_label = self._label(transport, "", font=FONT_SMALL, fg=MUTED)
        self.last_event_label.configure(textvariable=self.last_event_var)
        self.last_event_label.pack(side="right")

        # Fade Controls
        fade_bar = tk.Frame(outer, bg=BG); fade_bar.pack(fill="x", pady=(0, 4))
        self._label(fade_bar, "Затухание:", font=FONT_SMALL, fg=ACCENT2).pack(side="left", padx=(0, 8))
        
        self._label(fade_bar, "В начале (мс):", font=FONT_SMALL, fg=MUTED).pack(side="left")
        self.fade_in_scale = tk.Scale(fade_bar, from_=0, to=1000, resolution=10, orient="horizontal",
                                      showvalue=True, length=120, bg=BG, fg=FG, troughcolor=PANEL2,
                                      activebackground=ACCENT2, highlightthickness=0, bd=0, font=FONT_SMALL,
                                      command=self._on_fade_change)
        self.fade_in_scale.set(self.fade_in_var.get()); self.fade_in_scale.pack(side="left", padx=(4, 16))

        self._label(fade_bar, "В конце (мс):", font=FONT_SMALL, fg=MUTED).pack(side="left")
        self.fade_out_scale = tk.Scale(fade_bar, from_=0, to=1000, resolution=10, orient="horizontal",
                                       showvalue=True, length=120, bg=BG, fg=FG, troughcolor=PANEL2,
                                       activebackground=ACCENT2, highlightthickness=0, bd=0, font=FONT_SMALL,
                                       command=self._on_fade_change)
        self.fade_out_scale.set(self.fade_out_var.get()); self.fade_out_scale.pack(side="left", padx=(4, 0))
        
        if _np is None:
            self._label(fade_bar, "⚠ numpy не найден, затухание отключено", font=FONT_SMALL, fg=WARN).pack(side="right", padx=(0, 8))

        progress_bar = tk.Frame(outer, bg=BG); progress_bar.pack(fill="x", pady=(0, 4))
        self.time_label = self._label(progress_bar, "", font=FONT_SMALL, fg=MUTED)
        self.time_label.configure(textvariable=self.time_var)
        self.time_label.pack(side="right", padx=(8, 0))
        self.progress = tk.Scale(progress_bar, from_=0.0, to=1.0, resolution=0.01, orient="horizontal",
                                 showvalue=False, bg=BG, fg=FG, troughcolor=PANEL2,
                                 activebackground=ACCENT2, highlightthickness=0, bd=0)
        self.progress.pack(side="left", fill="x", expand=True)
        self.progress.bind("<ButtonPress-1>", self._on_progress_press)
        self.progress.bind("<ButtonRelease-1>", self._on_progress_release)

        self.wave_canvas = tk.Canvas(outer, height=112, bg=PANEL, highlightthickness=1,
                                     highlightbackground=BORDER, cursor="crosshair")
        self.wave_canvas.pack(fill="x", pady=(4, 8))
        self.wave_canvas.bind("<Configure>", lambda _event: self._redraw_waveform())
        self.wave_canvas.bind("<Button-1>", self._on_wave_press)
        self.wave_canvas.bind("<B1-Motion>", self._on_wave_drag)
        self.wave_canvas.bind("<ButtonRelease-1>", self._on_wave_release)

        editor = tk.Frame(outer, bg=PANEL, padx=10, pady=8, highlightbackground=BORDER, highlightthickness=1)
        editor.pack(fill="x")
        self.editor_label = self._label(editor, "", font=FONT_BOLD, bg=PANEL)
        self.editor_label.grid(row=0, column=0, columnspan=8, sticky="w", pady=(0, 6))
        self._label(editor, "Начало, сек", font=FONT_SMALL, fg=MUTED, bg=PANEL).grid(row=1, column=0, sticky="w")
        self.start_entry = self._entry(editor, textvariable=self.start_var, width=9)
        self.start_entry.grid(row=1, column=1, padx=(6, 12))
        self.start_entry.bind("<Return>", self._apply_editor); self.start_entry.bind("<FocusOut>", self._apply_editor)
        self._label(editor, "Конец, сек", font=FONT_SMALL, fg=MUTED, bg=PANEL).grid(row=1, column=2, sticky="w")
        self.end_entry = self._entry(editor, textvariable=self.end_var, width=9)
        self.end_entry.grid(row=1, column=3, padx=(6, 12))
        self.end_entry.bind("<Return>", self._apply_editor); self.end_entry.bind("<FocusOut>", self._apply_editor)
        self._button(editor, "S = позиция", self._set_start_here).grid(row=1, column=4, padx=(0, 6))
        self._button(editor, "E = позиция", self._set_end_here).grid(row=1, column=5, padx=(0, 6))
        self._button(editor, "Весь трек", self._set_whole_track).grid(row=1, column=6, padx=(0, 6))
        self._button(editor, "▶ Проверить", self._preview_selected, accent=True).grid(row=1, column=7)

        settings = tk.Frame(outer, bg=BG, pady=8); settings.pack(fill="x")
        self._check(settings, "Авто-проигрывание", self.auto_var, self._on_auto_changed).pack(side="left")
        self._check(settings, "Память CS2", self.mem_var, self._on_monitor_settings).pack(side="left", padx=(14, 0))
        self._check(settings, "GSI", self.gsi_var, self._on_monitor_settings).pack(side="left", padx=(8, 0))
        self._label(settings, "Ник в CS2", font=FONT_SMALL, fg=MUTED).pack(side="left", padx=(18, 4))
        nick_entry = self._entry(settings, textvariable=self.nick_var, width=16)
        nick_entry.pack(side="left"); nick_entry.bind("<Return>", self._apply_nickname); nick_entry.bind("<FocusOut>", self._apply_nickname)
        self._label(settings, "Тест", font=FONT_SMALL, fg=MUTED).pack(side="left", padx=(18, 4))
        self._test_values = {f"{info['icon']} {info['label']}": key for key, info in EVENTS.items()}
        default_test = next((display for display, key in self._test_values.items() if key == "player_kill"), next(iter(self._test_values)))
        self.test_var = tk.StringVar(value=default_test)
        self.test_combo = tk.OptionMenu(settings, self.test_var, *self._test_values.keys())
        self.test_combo.configure(bg=PANEL2, fg=FG, activebackground=BORDER, activeforeground=FG,
                                  relief="flat", bd=0, highlightthickness=0, font=FONT_SMALL, width=18)
        self.test_combo.pack(side="left")
        self._button(settings, "▶", self._test_selected, accent=True).pack(side="left", padx=(4, 0))

        list_header = tk.Frame(outer, bg=BG); list_header.pack(fill="x", pady=(2, 4))
        self._label(list_header, "СОБЫТИЯ", font=FONT_BOLD, fg=MUTED).pack(side="left")
        self._label(list_header, "клик по названию — выбрать для нарезки волной", font=FONT_SMALL, fg=MUTED).pack(side="left", padx=(10, 0))
        list_box = tk.Frame(outer, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        list_box.pack(fill="both", expand=True)
        self.list_canvas = tk.Canvas(list_box, bg=PANEL, highlightthickness=0)
        scrollbar = tk.Scrollbar(list_box, orient="vertical", command=self.list_canvas.yview)
        self.list_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.list_canvas.pack(side="left", fill="both", expand=True)
        self.list_inner = tk.Frame(self.list_canvas, bg=PANEL)
        self.list_window = self.list_canvas.create_window((0, 0), window=self.list_inner, anchor="nw")
        self.list_inner.bind("<Configure>", lambda _event: self.list_canvas.configure(scrollregion=self.list_canvas.bbox("all")))
        self.list_canvas.bind("<Configure>", lambda event: self.list_canvas.itemconfigure(self.list_window, width=event.width))
        self.list_canvas.bind("<Enter>", lambda _event: self.list_canvas.bind_all("<MouseWheel>", self._on_wheel))
        self.list_canvas.bind("<Leave>", lambda _event: self.list_canvas.unbind_all("<MouseWheel>"))
        self._build_rows()

        status_bar = tk.Frame(outer, bg=BG); status_bar.pack(fill="x", pady=(6, 0))
        self.status_label = self._label(status_bar, "", font=FONT_SMALL, fg=MUTED)
        self.status_label.configure(textvariable=self.status_var)
        self.status_label.pack(side="left")
        self._label(status_bar, "S/E — поставить границу по позиции плеера", font=FONT_SMALL, fg=MUTED).pack(side="right")

    def _build_rows(self) -> None:
        for key, info in EVENTS.items():
            row = tk.Frame(self.list_inner, bg=PANEL, padx=8, pady=4, highlightbackground=BORDER, highlightthickness=1)
            row.pack(fill="x", padx=4, pady=2)
            enabled = tk.BooleanVar(value=self.player.get_clip_info(key)["enabled"])
            check = tk.Checkbutton(row, variable=enabled, command=lambda k=key, v=enabled: self._toggle_clip(k, v),
                                   bg=PANEL, activebackground=PANEL, selectcolor=PANEL2, highlightthickness=0, bd=0, cursor="hand2")
            check.pack(side="left")
            name = self._label(row, f"{info['icon']}  {info['label']}", font=FONT_BOLD, bg=PANEL)
            name.pack(side="left", padx=(4, 8))
            times = self._label(row, "", font=FONT_SMALL, fg=MUTED, bg=PANEL); times.pack(side="left")
            e_btn = self._button(row, "E", lambda k=key: self._set_end_here_for(k), width=2); e_btn.pack(side="right", padx=(3, 0))
            s_btn = self._button(row, "S", lambda k=key: self._set_start_here_for(k), width=2); s_btn.pack(side="right", padx=(3, 0))
            preview = self._button(row, "▶", lambda k=key: self._preview_key(k), width=2); preview.pack(side="right", padx=(3, 0))
            for widget in (row, name, times): widget.bind("<Button-1>", lambda _event, k=key: self._select_event(k))
            self._rows[key] = {"frame": row, "check": check, "enabled": enabled, "name": name, "times": times,
                               "preview": preview, "s": s_btn, "e": e_btn}
            self._refresh_row(key)

    def _paint_row(self, key: str, color: str) -> None:
        row_info = self._rows.get(key)
        if not row_info: return
        row_info["frame"].configure(bg=color)
        for name in ("name", "times"): row_info[name].configure(bg=color)
        row_info["check"].configure(bg=color, activebackground=color)

    def _on_wheel(self, event) -> None:
        try: self.list_canvas.yview_scroll(int(-event.delta / 120), "units")
        except Exception: pass

    def _sync_from_player(self, initial: bool = False) -> None:
        if self.player.is_loaded:
            self.track_var.set(self.player.file_path)
            self.progress.configure(to=max(1.0, self.player.duration))
            self.time_var.set(f"{format_time(0)} / {format_time(self.player.duration)}")
        else:
            self.track_var.set("трек не выбран")
            self.progress.configure(to=1.0)
            self.time_var.set("0:00.00 / 0:00.00")
        self.auto_var.set(self.player.auto_play)
        self.mem_var.set(bool(profile_manager.data.get("memory_enabled", True)))
        self.gsi_var.set(bool(profile_manager.data.get("gsi_enabled", False)))
        self.nick_var.set(str(profile_manager.data.get("player_name") or ""))
        self.volume_game_scale.set(self.player.volume_game)
        self.volume_menu_scale.set(self.player.volume_menu)
        
        self.fade_in_var.set(int(profile_manager.data.get("fade_in_ms", 100)))
        self.fade_out_var.set(int(profile_manager.data.get("fade_out_ms", 200)))
        self.fade_in_scale.set(self.fade_in_var.get())
        self.fade_out_scale.set(self.fade_out_var.get())
        
        self.profile_var.set(profile_manager.current_profile_name)
        for key in EVENTS: self._refresh_row(key)
        self._select_event(self.selected_key)
        self._redraw_waveform()
        if initial: self._update_status()

    def _refresh_row(self, key: str) -> None:
        row_info = self._rows.get(key)
        if not row_info: return
        clip = self.player.get_clip_info(key)
        row_info["times"].configure(text=f"{format_time(clip['start'])}  →  {format_time(clip['end'])}")
        row_info["enabled"].set(bool(clip["enabled"]))
        self._paint_row(key, SELECT if key == self.selected_key else PANEL)

    def _select_event(self, key: str) -> None:
        key = resolve_event(key) or "round_start"
        self.selected_key = key
        info = EVENTS[key]
        self.editor_label.configure(text=f"{info['icon']}  {info['label']}")
        self._sync_editor()
        for row_key in EVENTS: self._paint_row(row_key, SELECT if row_key == self.selected_key else PANEL)
        self._redraw_waveform()

    def _sync_editor(self) -> None:
        clip = self.player.get_clip_info(self.selected_key)
        self._syncing_editor = True
        self.start_var.set(f"{clip['start']:.2f}")
        self.end_var.set(f"{clip['end']:.2f}")
        self._syncing_editor = False

    def _on_event_thread(self, key: str, source: str, played: bool) -> None:
        self.ui_queue.put(("event", key, source, played))

    def _poll_queue(self) -> None:
        try:
            while True:
                item = self.ui_queue.get_nowait()
                if item[0] == "event":
                    _kind, key, source, played = item
                    info = EVENTS.get(key, {})
                    suffix = "" if played else " (клип выключен/пуст)"
                    self.last_event_var.set(f"{info.get('icon', '•')} {info.get('label', key)}{suffix}")
                    self._flash_event(key)
                elif item[0] == "loaded":
                    _kind, ok, path, error = item
                    self.load_btn.configure(state="normal")
                    if ok:
                        self._sync_from_player()
                        self._update_status()
                        self.last_event_var.set(f"загружен: {os.path.basename(path)}")
                    else:
                        self._update_status()
                        messagebox.showerror("BULL Music", f"Не удалось загрузить трек:\n{error}")
        except queue.Empty: pass

    def _flash_event(self, key: str) -> None:
        if key not in self._rows: return
        self._paint_row(key, ACCENT)
        self.root.after(320, lambda: self._refresh_row(key))

    def _update_status(self) -> None:
        parts = [self.monitor.status_text()]
        if self.player.is_loaded: parts.append(f"{os.path.basename(self.player.file_path)} · {format_time(self.player.duration)}")
        else: parts.append("трек не загружен")
        if not self.player._mixer_ready: parts.append("аудиоустройство недоступно")
        if self.player.last_error: parts.append(f"ошибка: {self.player.last_error}")
        note = getattr(self, "gsi_note", "")
        if note: parts.append(note)
        self.status_var.set("   |   ".join(parts))
        snap = self.monitor.snapshot()
        indicators: list[str] = []
        memory = snap.get("memory", {})
        if profile_manager.data.get("memory_enabled", True):
            dot = "●" if memory.get("attached") else "○"
            indicators.append(f"{dot} Память")
        if profile_manager.data.get("gsi_enabled", False):
            dot = "●" if snap.get("gsi") else "○"
            indicators.append(f"{dot} GSI :{snap.get('gsi_port', self.monitor.port)}")
        self.header_status.configure(text="   ".join(indicators))

    def _tick(self) -> None:
        self._poll_queue()
        if self.player.is_loaded:
            position = self.player.track_position()
            if not self._progress_dragging:
                try: self.progress.set(position)
                except Exception: pass
            self.time_var.set(f"{format_time(position)} / {format_time(self.player.duration)}")
            self._update_playhead()
            self.play_btn.configure(text="⏸ Пауза" if self.player.is_track_playing() else "▶ Играть")
        now = time.monotonic()
        if now - self._last_status_refresh > 0.6:
            self._last_status_refresh = now
            self._update_status()
        self.root.after(80, self._tick)

    def _toggle_track(self) -> None:
        if self.player.is_track_playing(): self.player.pause_track(); return
        position = self.player.track_position()
        if position >= max(0.0, self.player.duration - 0.1): position = 0.0
        self.player.play_track(position)

    def _stop_track(self) -> None:
        self.player.stop_track()
        try: self.progress.set(0.0)
        except Exception: pass

    def _on_progress_press(self, _event=None) -> None: self._progress_dragging = True
    def _on_progress_release(self, _event=None) -> None:
        self._progress_dragging = False
        try: self.player.seek_track(float(self.progress.get()))
        except Exception: pass

    def _on_volume_game(self, value) -> None:
        try: numeric = float(value)
        except (TypeError, ValueError): return
        self.player.set_volume_game(numeric)
        self.volume_game_label.configure(text=f"{int(numeric * 100)}%")

    def _on_volume_menu(self, value) -> None:
        try: numeric = float(value)
        except (TypeError, ValueError): return
        self.player.set_volume_menu(numeric)
        self.volume_menu_label.configure(text=f"{int(numeric * 100)}%")

    def _on_fade_change(self, value) -> None:
        try:
            fade_in = int(self.fade_in_scale.get())
            fade_out = int(self.fade_out_scale.get())
            profile_manager.data["fade_in_ms"] = fade_in
            profile_manager.data["fade_out_ms"] = fade_out
            # Очищаем кэш звуков, чтобы применить новые настройки затухания
            with self.player._lock:
                self.player._cache.clear()
                self.player._cache_sizes.clear()
                self.player._cache_bytes = 0
        except Exception:
            pass

    def _on_auto_changed(self) -> None: self.player.auto_play = bool(self.auto_var.get())

    def _on_monitor_settings(self) -> None:
        profile_manager.data["memory_enabled"] = bool(self.mem_var.get())
        profile_manager.data["gsi_enabled"] = bool(self.gsi_var.get())
        profile_manager.data["log_enabled"] = False
        profile_manager.save()
        self.monitor.restart()
        if self.gsi_var.get():
            path, error = install_gsi_cfg(self.monitor.port)
            self.gsi_note = f"GSI cfg: {path}" if path else f"GSI cfg: {error}"
        else: self.gsi_note = ""
        self._update_status()

    def _apply_nickname(self, _event=None) -> None:
        name = self.nick_var.get().strip()
        profile_manager.data["player_name"] = name
        self.monitor.set_player_name(name)
        profile_manager.save()

    def _change_profile(self, name: str) -> None:
        if name != profile_manager.current_profile_name:
            self.player.stop_track()
            self.player.stop_event_sound()
            profile_manager.load(name)
            path = str(profile_manager.data.get("file_path") or "").strip()
            if path and os.path.isfile(path):
                self.player.load_file(path, persist=False)
            else:
                self.player.unload()
            self._sync_from_player()
            self._update_status()

    def _save_current_profile(self) -> None:
        profile_manager.save()
        self.last_event_var.set("Профиль сохранен")

    def _delete_profile(self) -> None:
        name = profile_manager.current_profile_name
        if name == "Default":
            messagebox.showwarning("BULL Music", "Нельзя удалить профиль Default")
            return
        if messagebox.askyesno("BULL Music", f"Удалить профиль '{name}'?"):
            if profile_manager.delete(name):
                self._change_profile("Default")
                self.profile_combo['menu'].delete(0, 'end')
                for p in profile_manager.get_list():
                    self.profile_combo['menu'].add_command(label=p, command=tk._setit(self.profile_var, p, self._change_profile))
                self.last_event_var.set(f"Профиль {name} удален")
            else:
                messagebox.showerror("BULL Music", "Ошибка удаления")

    def _new_profile_dialog(self) -> None:
        name = simpledialog.askstring("Новый профиль", "Введите имя нового профиля:")
        if name:
            if profile_manager.create_new(name):
                self._change_profile(name)
                self.profile_combo['menu'].delete(0, 'end')
                for p in profile_manager.get_list():
                    self.profile_combo['menu'].add_command(label=p, command=tk._setit(self.profile_var, p, self._change_profile))
            else:
                messagebox.showerror("BULL Music", "Профиль с таким именем уже существует")

    def _import_track(self) -> None:
        path = filedialog.askopenfilename(
            title="Импортировать трек (создать новый профиль)",
            initialdir=BASE_DIR,
            filetypes=[("Аудио", "*.m4a *.mp3 *.ogg *.wav *.flac"), ("Все файлы", "*.*")],
        )
        if path:
            new_name = profile_manager.import_track_as_profile(path)
            if new_name:
                self.player.load_file(path, persist=False)
                self._change_profile(new_name)
                self.profile_combo['menu'].delete(0, 'end')
                for p in profile_manager.get_list():
                    self.profile_combo['menu'].add_command(label=p, command=tk._setit(self.profile_var, p, self._change_profile))
                self.last_event_var.set(f"Импортировано: {new_name}")
            else:
                messagebox.showerror("BULL Music", "Ошибка импорта")

    def _apply_editor(self, _event=None) -> None:
        if self._syncing_editor: return
        key = self.selected_key
        try:
            start = float(self.start_var.get().replace(",", "."))
            end = float(self.end_var.get().replace(",", "."))
        except (TypeError, ValueError): self._sync_editor(); return
        self.player.set_clip(key, start, end)
        self._sync_editor(); self._refresh_row(key); self._redraw_waveform()

    def _set_start_here(self) -> None: self._set_start_here_for(self.selected_key)
    def _set_end_here(self) -> None: self._set_end_here_for(self.selected_key)
    def _set_start_here_for(self, key: str) -> None:
        clip = self.player.get_clip_info(key); position = self.player.track_position()
        start = min(max(0.0, position), max(0.0, clip["end"] - 0.05))
        self.player.set_clip(key, start, clip["end"])
        if key == self.selected_key: self._sync_editor(); self._redraw_waveform()
        self._refresh_row(key)
    def _set_end_here_for(self, key: str) -> None:
        clip = self.player.get_clip_info(key); position = self.player.track_position()
        end = max(clip["start"] + 0.05, position)
        self.player.set_clip(key, clip["start"], end)
        if key == self.selected_key: self._sync_editor(); self._redraw_waveform()
        self._refresh_row(key)
    def _set_whole_track(self) -> None:
        if not self.player.is_loaded: return
        self.player.set_clip(self.selected_key, 0.0, self.player.duration)
        self._sync_editor(); self._refresh_row(self.selected_key); self._redraw_waveform()
    def _preview_selected(self) -> None: self._preview_key(self.selected_key)
    def _preview_key(self, key: str) -> None:
        if not self.player.is_loaded: self.last_event_var.set("сначала загрузи трек"); return
        if self.player.is_track_playing(): self.player.pause_track()
        self.player.preview_clip(key)
    def _toggle_clip(self, key: str, variable: tk.BooleanVar) -> None:
        self.player.set_clip_enabled(key, bool(variable.get())); self._refresh_row(key)
    def _test_selected(self) -> None:
        display = self.test_var.get(); key = self._test_values.get(display, "player_kill")
        if not self.player.is_loaded: self.last_event_var.set("сначала загрузи трек"); return
        self.monitor.test_event(key)

    def _redraw_waveform(self) -> None:
        canvas = self.wave_canvas
        try: canvas.delete("all")
        except Exception: return
        width = max(40, canvas.winfo_width()); height = max(40, canvas.winfo_height())
        canvas.create_rectangle(0, 0, width, height, fill=PANEL, outline="")
        if not self.player.is_loaded or self.player.duration <= 0:
            canvas.create_text(width / 2, height / 2, text="Загрузи трек, чтобы нарезать моменты", fill=MUTED, font=FONT)
            self._playhead_item = None; return
        peaks = self.player.waveform(); duration = self.player.duration
        clip = self.player.get_clip_info(self.selected_key); mid = height / 2.0
        bars = max(80, min(520, width))
        for index in range(bars):
            if peaks: value = peaks[min(len(peaks) - 1, int(index * len(peaks) / bars))]
            else: value = 0.0
            amplitude = value * (height * 0.46)
            x0 = index * width / bars; x1 = (index + 1) * width / bars
            time_at = (x0 + x1) * 0.5 / width * duration
            color = ACCENT2 if clip["start"] <= time_at <= clip["end"] else "#3a3a58"
            if amplitude >= 0.5: canvas.create_rectangle(x0, mid - amplitude, max(x0 + 1.0, x1 - 0.4), mid + amplitude, fill=color, outline="")
        start_x = clip["start"] / duration * width; end_x = clip["end"] / duration * width
        canvas.create_rectangle(start_x, 0, end_x, height, fill=ACCENT, stipple="gray25", outline="")
        canvas.create_line(start_x, 0, start_x, height, fill=ACCENT2, width=3)
        canvas.create_line(end_x, 0, end_x, height, fill=ACCENT2, width=3)
        canvas.create_text(max(4, min(width - 4, start_x + 4)), height - 9, text=format_time(clip["start"]), anchor="w", fill=FG, font=FONT_SMALL)
        canvas.create_text(max(4, min(width - 4, end_x - 4)), height - 9, text=format_time(clip["end"]), anchor="e", fill=FG, font=FONT_SMALL)
        position = self.player.track_position()
        play_x = min(width, max(0.0, position / duration * width))
        self._playhead_item = canvas.create_line(play_x, 0, play_x, height, fill="#ffffff", width=1)

    def _update_playhead(self) -> None:
        if self._playhead_item is None or not self.player.is_loaded or self.player.duration <= 0: return
        width = max(1, self.wave_canvas.winfo_width()); position = self.player.track_position()
        x = min(width, max(0.0, position / self.player.duration * width))
        try: self.wave_canvas.coords(self._playhead_item, x, 0, x, self.wave_canvas.winfo_height())
        except Exception: self._playhead_item = None

    def _wave_time(self, x: int) -> float:
        width = max(1, self.wave_canvas.winfo_width())
        return min(self.player.duration, max(0.0, x / width * self.player.duration))

    def _on_wave_press(self, event) -> None:
        if not self.player.is_loaded or self.player.duration <= 0: return
        clip = self.player.get_clip_info(self.selected_key)
        width = max(1, self.wave_canvas.winfo_width())
        start_x = clip["start"] / self.player.duration * width
        end_x = clip["end"] / self.player.duration * width
        self._drag_marker = None
        if abs(event.x - start_x) <= 9: self._drag_marker = "start"
        elif abs(event.x - end_x) <= 9: self._drag_marker = "end"
        if self._drag_marker: self._move_marker(self._drag_marker, event.x)
        else: self.player.seek_track(self._wave_time(event.x))

    def _on_wave_drag(self, event) -> None:
        if self._drag_marker: self._move_marker(self._drag_marker, event.x)

    def _on_wave_release(self, _event=None) -> None:
        self._drag_marker = None; profile_manager.save()

    def _move_marker(self, which: str, x: int) -> None:
        position = self._wave_time(x); clip = self.player.get_clip_info(self.selected_key)
        if which == "start":
            start = min(position, max(0.0, clip["end"] - 0.05))
            self.player.set_clip(self.selected_key, start, clip["end"])
        else:
            end = max(position, clip["start"] + 0.05)
            self.player.set_clip(self.selected_key, clip["start"], end)
        self._sync_editor(); self._refresh_row(self.selected_key); self._redraw_waveform()

    def _choose_file(self) -> None:
        path = filedialog.askopenfilename(title="Выбери трек", initialdir=os.path.dirname(self.player.file_path) if self.player.file_path else BASE_DIR,
                                          filetypes=[("Аудио (m4a, mp3, ogg)", "*.m4a *.mp3 *.ogg"), ("Все поддерживаемые", "*.m4a *.mp3 *.ogg *.wav *.flac"), ("Все файлы", "*.*")])
        if path: self._start_load(path)

    def _start_load(self, path: str) -> None:
        self.load_btn.configure(state="disabled"); self.last_event_var.set(f"загрузка: {os.path.basename(path)}...")
        threading.Thread(target=self._load_worker, args=(path,), daemon=True).start()

    def _load_worker(self, path: str) -> None:
        try: ok = self.player.load_file(path)
        except Exception as exc: self.player.last_error = str(exc); ok = False
        self.ui_queue.put(("loaded", ok, path, self.player.last_error))

    def _install_gsi(self) -> None:
        path, error = install_gsi_cfg(self.monitor.port)
        if not path:
            folder = filedialog.askdirectory(title="Выбери папку .../game/csgo/cfg (GSI не нашёл CS2 автоматически)")
            if not folder: return
            path, error = install_gsi_cfg(self.monitor.port, folder)
        if path:
            self.gsi_note = f"GSI cfg: {path}"; self._update_status()
            messagebox.showinfo("BULL Music", f"Конфиг установлен:\n{path}\n\nПерезапусти CS2, чтобы игра начала отправлять события.")
        else:
            self.gsi_note = f"GSI cfg: {error}"; self._update_status()
            messagebox.showerror("BULL Music", f"Не удалось установить GSI cfg:\n{error}")

    def _on_close(self) -> None:
        try: profile_manager.save()
        except Exception: pass
        try: self.monitor.remove_listener(self._on_event_thread); self.monitor.stop()
        except Exception: pass
        try: self.player.shutdown()
        except Exception: pass
        self.root.destroy()

def run_gui() -> int:
    if os.name == "nt":
        try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception: pass
    root = tk.Tk()
    app = MusicApp(root, player, monitor)
    monitor.start()
    if profile_manager.data.get("gsi_enabled", False) and profile_manager.data.get("gsi_auto_install", True):
        path, error = install_gsi_cfg(monitor.port)
        app.gsi_note = f"GSI cfg: {path}" if path else f"GSI cfg: {error}"
    app._update_status()
    try: root.mainloop()
    finally:
        try:
            if root.winfo_exists(): app._on_close()
        except Exception: pass
    return 0

def run_monitor_cli() -> int:
    try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass
    def listener(key: str, source: str, played: bool) -> None:
        info = EVENTS.get(key, {}); stamp = time.strftime("%H:%M:%S"); status = "play" if played else "skip"
        print(f"[{stamp}] {info.get('label', key)} ({source}, {status})", flush=True)
    monitor.add_listener(listener); monitor.start()
    if profile_manager.data.get("memory_enabled", True): print("Память: читаю состояние CS2 (pymem, как bull.py)")
    if profile_manager.data.get("gsi_enabled", False):
        print(f"GSI слушает 127.0.0.1:{monitor.port}")
        if profile_manager.data.get("gsi_auto_install", True):
            path, error = install_gsi_cfg(monitor.port)
            if path: print(f"GSI cfg: {path}")
            else: print(f"GSI cfg не установлен: {error}")
    if not player.is_loaded: print("Трек не выбран. Запусти без --monitor и выбери файл в GUI.")
    print("Ожидаю события CS2. Ctrl+C — выход.")
    try:
        while True: time.sleep(0.5)
    except KeyboardInterrupt: print("\nВыход.")
    finally: monitor.stop(); player.shutdown()
    return 0

def main() -> int:
    try: sys.stdout.reconfigure(encoding="utf-8", errors="replace"); sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass
    parser = argparse.ArgumentParser(description="BULL Music — клипы CS2 по событиям")
    parser.add_argument("--monitor", action="store_true", help="без GUI, только приём событий")
    parser.add_argument("--install-gsi", action="store_true", help="установить GSI cfg и выйти")
    parser.add_argument("--port", type=int, default=None, help="порт GSI (по умолчанию 32123)")
    args = parser.parse_args()
    if args.port:
        profile_manager.data["gsi_port"] = int(args.port); profile_manager.save()
    if args.install_gsi:
        path, error = install_gsi_cfg(args.port or int(profile_manager.data.get("gsi_port", DEFAULT_GSI_PORT)))
        if path:
            profile_manager.save(); print(f"GSI cfg установлен: {path}"); print("Перезапусти CS2, чтобы настройки применились."); return 0
        print(f"Не удалось установить GSI cfg: {error}"); return 1
    if args.monitor: return run_monitor_cli()
    return run_gui()

if __name__ == "__main__":
    raise SystemExit(main())