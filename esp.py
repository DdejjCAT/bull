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
ESP module
by @error_kill

"""
    # Добавляем красный цвет в начало и сброс в конец
    print(RED + logo + RESET)

"""CS2 external ESP overlay with separate tkinter GUI window.

Visual-only: boxes, health, distance, skeleton, snaplines, off-screen arrows,
rotating radar, Steam avatars and cstracker.gg stats under each player.
Memory is read with pymem, the overlay is GLFW + pyimgui on top of the game
window. GUI is a separate tkinter window with a players/stats tab.

INSERT - open/close GUI window.
END    - exit completely.
"""



import ctypes
import io
import json
import math
import os
import queue
import re
import struct
import sys
import time
import urllib.request
import threading
import tkinter as tk
import webbrowser
from html import unescape
from tkinter import ttk, colorchooser

try:
    from PIL import Image
except Exception:
    Image = None

try:
    from curl_cffi import requests as curl_requests
except Exception:
    curl_requests = None

import glfw
import imgui
import pymem
import pymem.process
import win32con
import win32gui
from imgui.integrations.glfw import GlfwRenderer
import OpenGL.GL as gl

# ---------------------------------------------------------------- configuration

DUMPER_URL = "https://raw.githubusercontent.com/a2x/cs2-dumper/main/output/"
CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cs2_offsets_cache.json")
FONT_FILE = r"C:\Windows\Fonts\segoeui.ttf"
FONT_SIZE = 16.0

GAME_WINDOW_CLASS = "SDL_app"
GAME_WINDOW_TITLE = "Counter-Strike 2"

MENU_VK = win32con.VK_INSERT
EXIT_VK = win32con.VK_END

MAX_CONTROLLERS = 64
MAX_WORLD_ENTITIES = 32768

SCENE_ABS_ORIGIN = 200
BONE_ARRAY_IN_MODEL_STATE = 0x80
BONE_STRIDE = 0x20
HEAD_BONE = 6
HEAD_HEIGHT_FALLBACK = 72.0

ENTITY_CHUNK_SHIFT = 9
ENTITY_CHUNK_SIZE = 512
ENTITY_CHUNK_BASE = 0x10
ENTITY_STRIDE_DEFAULT = 0x70
ENTITY_STRIDE_CANDIDATES = (0x70, 0x78)

SPINE_BONES = (6, 5, 3, 1)
LEG_BONES = ((1, 17), (17, 18), (18, 19), (1, 20), (20, 21), (21, 22))
BONE_SANITY = 130.0

UNIT_TO_METERS = 0.01905

C4_ITEM_DEF_INDEX = 49
BOMB_COLOR = (1.0, 0.62, 0.10)
# CNetworkUtlVectorBase<CHandle<C_BasePlayerWeapon>>: count, ptr, ...
WEAPONS_COUNT_OFFSET = 0
WEAPONS_DATA_OFFSET = 8

AVATAR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "avatars")
AVATAR_XML = "https://steamcommunity.com/profiles/{}?xml=1"
AVATAR_TIMEOUT = 8.0

CST_URL = "https://cstracker.gg/players/{}"
CST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cstracker_cache")
CST_TTL = 6 * 3600
CST_RETRY = 10 * 60
CST_TIMEOUT = 20.0
CST_IMPERSONATE = "edge101"

# m_iItemDefinitionIndex -> читаемое название оружия
WEAPON_NAMES = {
    0: "",
    1: "Desert Eagle", 2: "Dual Berettas", 3: "Five-SeveN", 4: "Glock-18",
    7: "AK-47", 8: "AUG", 9: "AWP", 10: "FAMAS", 11: "G3SG1",
    13: "Galil AR", 14: "M249", 16: "M4A4", 17: "MAC-10", 19: "P90",
    23: "MP5-SD", 24: "UMP-45", 25: "XM1014", 26: "PP-Bizon", 27: "MAG-7",
    28: "Negev", 29: "Sawed-Off", 30: "Tec-9", 31: "Zeus x27",
    32: "P2000", 33: "MP7", 34: "MP9", 35: "Nova", 36: "P250",
    38: "SCAR-20", 39: "SG 553", 40: "SSG 08", 42: "Нож (T)",
    43: "Flashbang", 44: "HE Grenade", 45: "Smoke", 46: "Molotov",
    47: "Decoy", 48: "Incendiary", 49: "C4", 59: "Нож (CT)",
    60: "M4A1-S", 61: "USP-S", 63: "CZ75-Auto", 64: "R8 Revolver",
    500: "Bayonet", 503: "Classic Knife", 505: "Flip Knife", 506: "Gut Knife",
    507: "Karambit", 508: "M9 Bayonet", 509: "Huntsman", 512: "Falchion",
    514: "Bowie", 515: "Butterfly", 516: "Shadow Daggers", 519: "Ursus",
    520: "Navaja", 521: "Stiletto", 522: "Talon", 523: "Classic Knife",
    525: "Skeleton Knife", 526: "Nomad Knife", 527: "Paracord",
    528: "Survival Knife",
}

# ---------------------------------------------------------------------- offsets


def _field(classes: dict, class_name: str, field: str) -> int:
    try:
        return classes[class_name]["fields"][field]
    except KeyError:
        raise SystemExit(
            f"dumper no longer exposes {class_name}.{field} - the schema changed, "
            "update the field names in esp.py"
        )


def _field_opt(classes: dict, class_name: str, field: str) -> int:
    """Поле, которого может не быть в дампе: 0 вместо падения."""
    try:
        return int(classes[class_name]["fields"][field])
    except (KeyError, TypeError, ValueError):
        return 0


class Offsets:
    def __init__(self, data: dict) -> None:
        client = data["offsets"]["client.dll"]
        classes = data["client"]["client.dll"]["classes"]
        base = "C_BaseEntity"

        self.entity_list = client["dwEntityList"]
        self.local_player_pawn = client["dwLocalPlayerPawn"]
        self.view_matrix = client["dwViewMatrix"]
        self.planted_c4 = client.get("dwPlantedC4", 0)

        self.team = _field(classes, base, "m_iTeamNum")
        self.health = _field(classes, base, "m_iHealth")
        self.life_state = _field(classes, base, "m_lifeState")
        self.game_scene = _field(classes, base, "m_pGameSceneNode")

        self.model_state = _field(classes, "CSkeletonInstance", "m_modelState")
        self.player_pawn_handle = _field(classes, "CCSPlayerController", "m_hPlayerPawn")

        # --- имя / стим / броня ---
        self.player_name = _field_opt(classes, "CBasePlayerController", "m_iszPlayerName")
        self.sanitized_name = _field_opt(classes, "CCSPlayerController", "m_sSanitizedPlayerName")
        self.steam_id = _field_opt(classes, "CBasePlayerController", "m_steamID")
        self.armor_value = _field_opt(classes, "C_CSPlayerPawn", "m_ArmorValue")
        self.controller_armor = _field_opt(classes, "CCSPlayerController", "m_iPawnArmor")
        self.controller_helmet = _field_opt(classes, "CCSPlayerController", "m_bPawnHasHelmet")
        self.owner_entity = _field_opt(classes, "C_BaseEntity", "m_hOwnerEntity") or 0x520

        # --- оружие ---
        self.clipping_weapon = (_field_opt(classes, "C_CSPlayerPawn", "m_pClippingWeapon")
                                or _field_opt(classes, "C_CSPlayerPawnBase", "m_pClippingWeapon"))
        self.weapon_services = _field_opt(classes, "C_BasePlayerPawn", "m_pWeaponServices")
        self.my_weapons = _field_opt(classes, "CPlayer_WeaponServices", "m_hMyWeapons")
        self.active_weapon = _field_opt(classes, "CPlayer_WeaponServices", "m_hActiveWeapon")
        self.item_services = _field_opt(classes, "C_BasePlayerPawn", "m_pItemServices")
        self.item_has_helmet = _field_opt(classes, "CCSPlayer_ItemServices", "m_bHasHelmet")
        self.econ_attribute_manager = _field_opt(classes, "C_EconEntity", "m_AttributeManager")
        self.econ_item = _field_opt(classes, "C_AttributeContainer", "m_Item")
        self.item_def_index = _field_opt(classes, "C_EconItemView", "m_iItemDefinitionIndex")


def _download(name: str) -> dict:
    with urllib.request.urlopen(DUMPER_URL + name, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def load_offsets() -> Offsets:
    try:
        data = {"offsets": _download("offsets.json"), "client": _download("client_dll.json")}
        with open(CACHE_FILE, "w", encoding="utf-8") as cache:
            json.dump(data, cache)
        return Offsets(data)
    except Exception as exc:
        if os.path.exists(CACHE_FILE):
            print(f"dumper unreachable ({exc}); using cached offsets from {CACHE_FILE}")
            with open(CACHE_FILE, "r", encoding="utf-8") as cache:
                return Offsets(json.load(cache))
        raise SystemExit(f"cannot load offsets: {exc}")


# --------------------------------------------------------------------- memory io


class Reader:
    def __init__(self, pm: pymem.Pymem) -> None:
        self._pm = pm

    def u8(self, address: int) -> int:
        return self._pm.read_bytes(address, 1)[0]

    def u32(self, address: int) -> int:
        return struct.unpack("<I", self._pm.read_bytes(address, 4))[0]

    def i32(self, address: int) -> int:
        return struct.unpack("<i", self._pm.read_bytes(address, 4))[0]

    def u64(self, address: int) -> int:
        return struct.unpack("<Q", self._pm.read_bytes(address, 8))[0]

    def read(self, address: int, size: int) -> bytes:
        return self._pm.read_bytes(address, size)

    def cstring(self, address: int, max_len: int = 128) -> str:
        try:
            data = self._pm.read_bytes(address, max_len)
        except Exception:
            return ""
        end = data.find(b"\x00")
        if end >= 0:
            data = data[:end]
        return data.decode("utf-8", "ignore").strip()

    def f32x3(self, address: int) -> tuple[float, float, float]:
        return struct.unpack("<3f", self._pm.read_bytes(address, 12))

    def f32x16(self, address: int) -> tuple[float, ...]:
        return struct.unpack("<16f", self._pm.read_bytes(address, 64))


def chunk_address(base: int, index: int) -> int:
    return base + ENTITY_CHUNK_BASE + 8 * ((index & 0x7FFF) >> ENTITY_CHUNK_SHIFT)


# ------------------------------------------------------------------------- esp


class Esp:
    def __init__(self, reader: Reader, client_base: int, client_size: int, offsets: Offsets) -> None:
        self.reader = reader
        self.client = client_base
        self.client_size = client_size
        self.off = offsets
        self.stride = self._detect_stride()

    def _detect_stride(self) -> int:
        try:
            entity_list = self.reader.u64(self.client + self.off.entity_list)
            if not entity_list:
                return ENTITY_STRIDE_DEFAULT
            chunk = self.reader.u64(chunk_address(entity_list, 0))
            if not chunk:
                return ENTITY_STRIDE_DEFAULT
        except Exception:
            return ENTITY_STRIDE_DEFAULT

        best_stride, best_score = ENTITY_STRIDE_DEFAULT, -1
        for stride in ENTITY_STRIDE_CANDIDATES:
            score = 0
            for slot in range(1, 12):
                try:
                    instance = self.reader.u64(chunk + stride * slot)
                    if not instance:
                        continue
                    vtable = self.reader.u64(instance)
                    if self.client <= vtable < self.client + self.client_size:
                        score += 1
                except Exception:
                    continue
            if score > best_score:
                best_stride, best_score = stride, score
        return best_stride

    def view_matrix(self) -> tuple[float, ...] | None:
        try:
            matrix = self.reader.f32x16(self.client + self.off.view_matrix)
        except Exception:
            return None
        return matrix if any(matrix) else None

    def local_pawn(self) -> int:
        try:
            return self.reader.u64(self.client + self.off.local_player_pawn)
        except Exception:
            return 0

    def local_team(self) -> int | None:
        pawn = self.local_pawn()
        if not pawn:
            return None
        try:
            return self.reader.i32(pawn + self.off.team)
        except Exception:
            return None

    def local_origin(self) -> tuple[float, float, float] | None:
        pawn = self.local_pawn()
        if not pawn:
            return None
        try:
            scene = self.reader.u64(pawn + self.off.game_scene)
            if not scene:
                return None
            origin = self.reader.f32x3(scene + SCENE_ABS_ORIGIN)
        except Exception:
            return None
        if not all(math.isfinite(v) and abs(v) < 1e6 for v in origin):
            return None
        return origin

    def players(self) -> list[dict]:
        try:
            entity_list = self.reader.u64(self.client + self.off.entity_list)
            local_pawn = self.reader.u64(self.client + self.off.local_player_pawn)
        except Exception:
            return []
        if not entity_list:
            return []

        found = []
        for index in range(MAX_CONTROLLERS):
            player = self._player(index, entity_list, local_pawn)
            if player is not None:
                found.append(player)
        return found

    def _player(self, index: int, entity_list: int, local_pawn: int) -> dict | None:
        try:
            chunk = self.reader.u64(chunk_address(entity_list, index))
            if not chunk:
                return None
            controller = self.reader.u64(chunk + self.stride * (index & (ENTITY_CHUNK_SIZE - 1)))
            if not controller:
                return None

            handle = self.reader.u32(controller + self.off.player_pawn_handle)
            if not handle:
                return None

            pawn_chunk = self.reader.u64(chunk_address(entity_list, handle & 0x7FFF))
            if not pawn_chunk:
                return None
            pawn = self.reader.u64(pawn_chunk + self.stride * (handle & (ENTITY_CHUNK_SIZE - 1)))
            if not pawn or pawn == local_pawn:
                return None

            health = self.reader.i32(pawn + self.off.health)
            if health <= 0:
                return None
            if self.reader.u8(pawn + self.off.life_state) != 0:
                return None

            team = self.reader.i32(pawn + self.off.team)
            scene = self.reader.u64(pawn + self.off.game_scene)
            if not scene:
                return None

            origin = self.reader.f32x3(scene + SCENE_ABS_ORIGIN)
            if not all(math.isfinite(v) and abs(v) < 1e6 for v in origin):
                return None

            bones = 0
            try:
                bones = self.reader.u64(scene + self.off.model_state + BONE_ARRAY_IN_MODEL_STATE)
            except Exception:
                bones = 0

            weapon_entity = self._active_weapon_entity(pawn, entity_list)
            armor, helmet = self._armor_state(controller, pawn)
            steam_id = 0
            if self.off.steam_id:
                try:
                    steam_id = self.reader.u64(controller + self.off.steam_id)
                except Exception:
                    steam_id = 0

            return {
                "team": team,
                "health": health,
                "origin": origin,
                "head": self._head(bones, origin),
                "bones": bones,
                "name": self._player_name(controller),
                "steam_id": steam_id,
                "armor": armor,
                "helmet": helmet,
                "weapon": self._weapon_name(weapon_entity),
                "has_bomb": self._has_bomb(pawn, entity_list),
            }
        except Exception:
            return None

    def _entity_by_handle(self, entity_list: int, handle: int) -> int:
        if not handle or not entity_list:
            return 0
        index = handle & 0x7FFF
        try:
            chunk = self.reader.u64(chunk_address(entity_list, index))
            if not chunk:
                return 0
            return self.reader.u64(chunk + self.stride * (index & (ENTITY_CHUNK_SIZE - 1)))
        except Exception:
            return 0

    def _active_weapon_entity(self, pawn: int, entity_list: int) -> int:
        # В новых дампах есть прямая ссылка на оружие в руках.
        if self.off.clipping_weapon:
            try:
                weapon = self.reader.u64(pawn + self.off.clipping_weapon)
            except Exception:
                weapon = 0
            if weapon:
                return weapon
        # Старый путь: pawn -> m_pWeaponServices -> m_hActiveWeapon -> entity.
        if self.off.weapon_services and self.off.active_weapon:
            try:
                services = self.reader.u64(pawn + self.off.weapon_services)
                if services:
                    handle = self.reader.u32(services + self.off.active_weapon)
                    return self._entity_by_handle(entity_list, handle)
            except Exception:
                pass
        return 0

    def _weapon_name(self, weapon: int) -> str:
        index = self._weapon_def_index(weapon)
        if index <= 0:
            return ""
        return WEAPON_NAMES.get(index, f"Weapon #{index}")

    def _weapon_def_index(self, weapon: int) -> int:
        if not weapon or not self.off.item_def_index:
            return 0
        address = weapon + self.off.econ_attribute_manager + self.off.econ_item
        try:
            return self.reader.i32(address + self.off.item_def_index) & 0xFFFF
        except Exception:
            return 0

    def _has_bomb(self, pawn: int, entity_list: int) -> bool:
        """C4 лежит в инвентаре игрока (m_hMyWeapons, item def index 49)."""
        if not (self.off.weapon_services and self.off.my_weapons and self.off.item_def_index):
            return False
        try:
            services = self.reader.u64(pawn + self.off.weapon_services)
            if not services:
                return False
            count = self.reader.u32(services + self.off.my_weapons + WEAPONS_COUNT_OFFSET)
            array = self.reader.u64(services + self.off.my_weapons + WEAPONS_DATA_OFFSET)
            if not array or count <= 0 or count > 128:
                return False
            for slot in range(count):
                handle = self.reader.u32(array + slot * 4)
                weapon = self._entity_by_handle(entity_list, handle)
                if weapon and self._weapon_def_index(weapon) == C4_ITEM_DEF_INDEX:
                    return True
        except Exception:
            return False
        return False

    def _player_name(self, controller: int) -> str:
        name = ""
        if self.off.player_name:
            name = self.reader.cstring(controller + self.off.player_name)
        if not name and self.off.sanitized_name:
            name = self.reader.cstring(controller + self.off.sanitized_name)
        return name

    def _armor_state(self, controller: int, pawn: int) -> tuple[int, bool]:
        armor = 0
        if self.off.armor_value:
            try:
                armor = self.reader.i32(pawn + self.off.armor_value)
            except Exception:
                armor = 0
        if armor <= 0 and self.off.controller_armor:
            try:
                armor = self.reader.i32(controller + self.off.controller_armor)
            except Exception:
                armor = 0
        helmet = False
        if self.off.controller_helmet:
            try:
                helmet = bool(self.reader.u8(controller + self.off.controller_helmet))
            except Exception:
                helmet = False
        if not helmet and self.off.item_services and self.off.item_has_helmet:
            try:
                services = self.reader.u64(pawn + self.off.item_services)
                if services:
                    helmet = bool(self.reader.u8(services + self.off.item_has_helmet))
            except Exception:
                pass
        return max(0, armor), helmet

    def _head(self, bones: int, origin: tuple[float, float, float]) -> tuple[float, float, float]:
        fallback = (origin[0], origin[1], origin[2] + HEAD_HEIGHT_FALLBACK)
        if not bones:
            return fallback
        try:
            head = self.reader.f32x3(bones + HEAD_BONE * BONE_STRIDE)
        except Exception:
            return fallback

        if not all(math.isfinite(v) and abs(v) < 1e6 for v in head):
            return fallback
        if abs(head[2] - origin[2] - HEAD_HEIGHT_FALLBACK) > 30.0:
            return fallback
        if abs(head[0] - origin[0]) > 40.0 or abs(head[1] - origin[1]) > 40.0:
            return fallback
        return (head[0], head[1], head[2] + 7.0)

    def bone_position(self, bones: int, index: int) -> tuple[float, float, float] | None:
        if not bones:
            return None
        try:
            return self.reader.f32x3(bones + index * BONE_STRIDE)
        except Exception:
            return None


# --------------------------------------------------------------------- settings


DEFAULTS = {
    "esp_enabled": True,
    "boxes": True,
    "health_bar": True,
    "health_text": True,
    "distance_text": True,
    "head_dot": True,
    "skeleton": False,
    "snaplines": False,
    "arrows": True,
    "show_teammates": False,
    "player_name": True,
    "weapon_text": True,
    "armor_text": True,
    "bomb_indicator": True,
    "bomb_esp": True,
    "tracker_stats": True,
    "avatars": True,
    "avatar_size": 24.0,
    "max_distance": 0.0,
    "box_thickness": 1.5,
    "enemy_color": (0.95, 0.25, 0.25),
    "teammate_color": (0.20, 0.90, 0.35),
    "radar": True,
    "radar_size": 200.0,
    "radar_range": 2500.0,
    "radar_rotate": True,
}


class Settings:
    def __init__(self) -> None:
        self.reset()
        self.menu_open = False
        self.menu_placed = False
        self.console_log = ["System initialized...", "Waiting for CS2 process..."]

    def reset(self) -> None:
        for key, value in DEFAULTS.items():
            setattr(self, key, value)

    def log(self, msg: str):
        self.console_log.append(f"[{time.strftime('%H:%M:%S')}] {msg}")
        if len(self.console_log) > 50:
            self.console_log.pop(0)


# ------------------------------------------------------------------ avatar cache


class AvatarCache:
    """Аватарки Steam: качаем и декодируем в фоне, GL-текстуры — в главном потоке."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._textures: dict[int, int] = {}
        self._pending: set[int] = set()
        self._ready: dict[int, tuple[int, int, bytes] | None] = {}
        self._queue: queue.Queue = queue.Queue()
        try:
            os.makedirs(AVATAR_DIR, exist_ok=True)
        except Exception:
            pass
        threading.Thread(target=self._worker, name="esp-avatars", daemon=True).start()

    def texture(self, steam_id: int) -> int | None:
        if not steam_id:
            return None
        with self._lock:
            if steam_id in self._textures:
                return self._textures[steam_id] or None
            if steam_id in self._pending:
                return None
            self._pending.add(steam_id)
        self._queue.put(steam_id)
        return None

    def upload_ready(self) -> None:
        with self._lock:
            ready = list(self._ready.items())
            self._ready.clear()
        for steam_id, payload in ready:
            texture = self._upload(*payload) if payload is not None else 0
            with self._lock:
                self._textures[steam_id] = texture
                self._pending.discard(steam_id)

    @staticmethod
    def _upload(width: int, height: int, data: bytes) -> int:
        try:
            texture = gl.glGenTextures(1)
            gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)
            gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA, width, height, 0,
                            gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, data)
            gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
            return int(texture)
        except Exception:
            return 0

    def _worker(self) -> None:
        while True:
            steam_id = self._queue.get()
            payload = None
            try:
                payload = self._load(steam_id)
            except Exception:
                payload = None
            with self._lock:
                self._ready[steam_id] = payload

    def _load(self, steam_id: int) -> tuple[int, int, bytes] | None:
        if Image is None:
            return None
        path = os.path.join(AVATAR_DIR, f"{steam_id}.png")
        image = None
        if os.path.isfile(path):
            try:
                image = Image.open(path).convert("RGBA")
            except Exception:
                image = None
        if image is None:
            url = self._avatar_url(steam_id)
            if not url:
                return None
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=AVATAR_TIMEOUT) as response:
                raw = response.read()
            image = Image.open(io.BytesIO(raw)).convert("RGBA")
            try:
                image.save(path)
            except Exception:
                pass
        image = image.resize((64, 64), Image.LANCZOS)
        return image.size[0], image.size[1], image.tobytes("raw", "RGBA")

    @staticmethod
    def _avatar_url(steam_id: int) -> str | None:
        request = urllib.request.Request(AVATAR_XML.format(steam_id),
                                        headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(request, timeout=AVATAR_TIMEOUT) as response:
                xml = response.read().decode("utf-8", "ignore")
        except Exception:
            return None
        for tag in ("avatarFull", "avatarMedium", "avatar"):
            marker = f"<{tag}>"
            start = xml.find(marker)
            if start < 0:
                continue
            start += len(marker)
            end = xml.find(f"</{tag}>", start)
            if end < 0:
                continue
            value = xml[start:end].replace("<![CDATA[", "").replace("]]>", "").strip()
            if value:
                return value
        return None


# --------------------------------------------------------------- cstracker.gg


def parse_tracker(html: str) -> dict:
    """Вытаскивает статистику из HTML-страницы cstracker.gg/players/<steamid>."""
    data: dict = {}

    def find(pattern: str, flags: int = re.S):
        match = re.search(pattern, html, flags)
        return unescape(match.group(1)).strip() if match else None

    data["name"] = find(r'<meta property="og:title" content="([^"]+?)\s+–')
    description = find(r'<meta name="description" content="([^"]*)"')
    if description:
        match = re.search(r"(\d+) tracked match", description)
        if match:
            data["matches"] = int(match.group(1))
        match = re.search(r"K/D ([\d.]+)", description)
        if match:
            data["kd"] = float(match.group(1))
        match = re.search(r"([\d.]+)% win rate", description)
        if match:
            data["win_rate"] = float(match.group(1))
        match = re.search(r"ADR ([\d.]+)", description)
        if match:
            data["adr"] = float(match.group(1))

    card_start = html.find('id="player-trust-rating-card"')
    if card_start >= 0:
        card_end = html.find("data-histogram-config", card_start)
        card = html[card_start:card_end if card_end > card_start else card_start + 30000]
        match = re.search(r'text-5xl[^"]*"[^>]*>([\d.]+)<', card)
        if match:
            data["trust"] = float(match.group(1))
        reasons = re.findall(
            r'([+-][\d.]+%)</span>\s*<span class="min-w-0 mono text-xs '
            r'leading-snug text-slate-400">([^<]+)</span>',
            card,
        )
        data["trust_reasons"] = [[delta, unescape(label).strip()] for delta, label in reasons[:3]]

    match = re.search(r"FACEIT level (\d+) · (\d+) ELO", html)
    if match:
        data["faceit_level"] = int(match.group(1))
        data["faceit_elo"] = int(match.group(2))

    match = re.search(r'Matchmaking rank ([^"]+)"', html)
    if match:
        data["premier"] = match.group(1)

    match = re.search(r"All (\d+) matches: (\d+) wins, (\d+) losses", html)
    if match:
        data["matches_total"] = int(match.group(1))
        data["wins"] = int(match.group(2))
        data["losses"] = int(match.group(3))

    card_re = re.compile(
        r'truncate underline decoration-slate-600[^"]*">([^<]+)</div>[\s\S]*?'
        r'text-xl font-semibold tabular-nums text-white">([^<]+)</div>'
    )
    cards = {unescape(label).strip().lower(): unescape(value).strip()
             for label, value in card_re.findall(html)}

    def number(value: str | None):
        if not value:
            return None
        cleaned = value.replace("%", "").replace("ms", "").replace("°", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return None

    for key, label in (("ttd", "ttd"), ("preaim", "preaim"), ("aim", "aim offset"),
                       ("hltv", "hltv rating"), ("kast", "kast"), ("acc", "accuracy"),
                       ("adr", "adr"), ("kd", "k/d ratio")):
        if label in cards:
            parsed = number(cards[label])
            if parsed is not None:
                data[key] = parsed

    if not (data.get("trust") is not None or data.get("kd") is not None
            or data.get("faceit_level") or data.get("premier")):
        return {}
    return data


class CstrackerCache:
    """Фоновое скачивание статистики cstracker.gg с кэшем на диск."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stats: dict[int, dict | None] = {}
        self._pending: set[int] = set()
        self._retry: dict[int, float] = {}
        self._queue: queue.Queue = queue.Queue()
        self._session = None
        try:
            os.makedirs(CST_DIR, exist_ok=True)
        except Exception:
            pass
        threading.Thread(target=self._worker, name="esp-cstracker", daemon=True).start()

    def stats(self, steam_id: int) -> dict | None:
        if not steam_id:
            return None
        with self._lock:
            if steam_id in self._stats:
                return self._stats[steam_id]
            if steam_id in self._pending:
                return None
            retry_at = self._retry.get(steam_id)
            if retry_at is not None:
                if time.time() < retry_at:
                    return None
                self._retry.pop(steam_id, None)
            self._pending.add(steam_id)

        cached, fresh = self._read_disk(steam_id)
        with self._lock:
            if cached is not None:
                self._stats[steam_id] = cached
            if fresh:
                self._pending.discard(steam_id)
                return cached
        self._queue.put(steam_id)
        return cached

    def _worker(self) -> None:
        while True:
            steam_id = self._queue.get()
            try:
                html = self._fetch(steam_id)
                data = parse_tracker(html)
                if data:
                    self._write_disk(steam_id, data)
                with self._lock:
                    self._stats[steam_id] = data or None
            except Exception:
                # Сетевые сбои не кэшируем навсегда — пробуем снова позже.
                with self._lock:
                    if steam_id not in self._stats:
                        self._retry[steam_id] = time.time() + CST_RETRY
            finally:
                with self._lock:
                    self._pending.discard(steam_id)
            time.sleep(1.0)

    def _fetch(self, steam_id: int) -> str:
        url = CST_URL.format(steam_id)
        if curl_requests is not None:
            if self._session is None:
                self._session = curl_requests.Session(impersonate=CST_IMPERSONATE)
            response = self._session.get(url, timeout=CST_TIMEOUT)
            text = response.text
            if response.status_code == 200 and len(text) < 5000:
                # Cloudflare/cookie bounce: повторяем с уже выставленными cookies.
                response = self._session.get(url, timeout=CST_TIMEOUT)
                text = response.text
            if response.status_code not in (200, 404):
                raise RuntimeError(f"cstracker HTTP {response.status_code}")
            return text

        request = urllib.request.Request(url, headers={
            "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                           "AppleWebKit/537.36 (KHTML, like Gecko) "
                           "Chrome/124.0.0.0 Safari/537.36"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        })
        with urllib.request.urlopen(request, timeout=CST_TIMEOUT) as response:
            return response.read().decode("utf-8", "ignore")

    @staticmethod
    def _read_disk(steam_id: int) -> tuple[dict | None, bool]:
        path = os.path.join(CST_DIR, f"{steam_id}.json")
        try:
            with open(path, "r", encoding="utf-8") as handle:
                payload = json.load(handle)
            data = payload.get("data") or None
            fetched_at = float(payload.get("fetched_at") or 0)
            return data, (time.time() - fetched_at) < CST_TTL
        except Exception:
            return None, False

    @staticmethod
    def _write_disk(steam_id: int, data: dict) -> None:
        path = os.path.join(CST_DIR, f"{steam_id}.json")
        try:
            os.makedirs(CST_DIR, exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"fetched_at": time.time(), "data": data}, handle,
                          ensure_ascii=False)
        except Exception:
            pass


# ------------------------------------------------------------------ bomb scanner


class BombScanner:
    """Фоновый поиск C4 в мире: сущности с item def index 49 без владельца."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._positions: list[tuple[float, float, float]] = []
        self._thread: threading.Thread | None = None

    def start(self, esp: "Esp", interval: float = 1.0) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, args=(esp, interval),
                                        name="esp-bombs", daemon=True)
        self._thread.start()

    def positions(self) -> list[tuple[float, float, float]]:
        with self._lock:
            return list(self._positions)

    def _run(self, esp: "Esp", interval: float) -> None:
        while True:
            try:
                positions = self._scan(esp)
                with self._lock:
                    self._positions = positions
            except Exception:
                pass
            time.sleep(interval)

    @staticmethod
    def _scan(esp: "Esp") -> list[tuple[float, float, float]]:
        reader = esp.reader
        offsets = esp.off
        try:
            entity_list = reader.u64(esp.client + offsets.entity_list)
        except Exception:
            return []
        if not entity_list:
            return []

        found: list[tuple[float, float, float]] = []
        seen: set[int] = set()
        unique: set[tuple[int, int, int]] = set()

        def add_origin(origin: tuple[float, float, float]) -> None:
            if not all(math.isfinite(v) and abs(v) < 1e6 for v in origin):
                return
            key = (round(origin[0]), round(origin[1]), round(origin[2]))
            if key in unique:
                return
            unique.add(key)
            found.append(origin)

        for chunk_index in range(MAX_WORLD_ENTITIES // ENTITY_CHUNK_SIZE):
            try:
                chunk = reader.u64(chunk_address(entity_list, chunk_index * ENTITY_CHUNK_SIZE))
            except Exception:
                continue
            if not chunk:
                continue
            try:
                raw = reader.read(chunk, ENTITY_CHUNK_SIZE * esp.stride)
            except Exception:
                continue

            for slot in range(ENTITY_CHUNK_SIZE):
                try:
                    entity = struct.unpack_from("<Q", raw, slot * esp.stride)[0]
                except Exception:
                    continue
                if not entity or entity in seen:
                    continue
                seen.add(entity)
                try:
                    if esp._weapon_def_index(entity) != C4_ITEM_DEF_INDEX:
                        continue
                    owner = reader.u32(entity + offsets.owner_entity)
                    if owner not in (0, 0xFFFFFFFF):
                        continue  # C4 в руках игрока — его показывает обычный ESP
                    scene = reader.u64(entity + offsets.game_scene)
                    if not scene:
                        continue
                    add_origin(reader.f32x3(scene + SCENE_ABS_ORIGIN))
                except Exception:
                    continue

        # Заложенная бомба: отдельная сущность C_PlantedC4.
        if offsets.planted_c4:
            try:
                planted = reader.u64(esp.client + offsets.planted_c4)
                if planted:
                    scene = reader.u64(planted + offsets.game_scene)
                    if scene:
                        add_origin(reader.f32x3(scene + SCENE_ABS_ORIGIN))
            except Exception:
                pass
        return found


# -------------------------------------------------------------------- rendering


def world_to_screen(matrix, point, width: float, height: float):
    x, y, z = point
    w = matrix[12] * x + matrix[13] * y + matrix[14] * z + matrix[15]
    if w <= 0.001:
        return None
    sx = matrix[0] * x + matrix[1] * y + matrix[2] * z + matrix[3]
    sy = matrix[4] * x + matrix[5] * y + matrix[6] * z + matrix[7]
    return (width * 0.5 + width * 0.5 * sx / w, height * 0.5 - height * 0.5 * sy / w)


def camera_direction(matrix, point) -> tuple[float, float] | None:
    x, y, z = point
    sx = matrix[0] * x + matrix[1] * y + matrix[2] * z + matrix[3]
    sy = matrix[4] * x + matrix[5] * y + matrix[6] * z + matrix[7]
    w = matrix[12] * x + matrix[13] * y + matrix[14] * z + matrix[15]
    if w < 0.0:
        sx, sy = -sx, -sy
    dx, dy = sx, -sy
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return None
    return dx / length, dy / length


def edge_point(cx, cy, dx, dy, half_w, half_h):
    ax, ay = abs(dx), abs(dy)
    tx = half_w / ax if ax > 1e-6 else float("inf")
    ty = half_h / ay if ay > 1e-6 else float("inf")
    t = min(tx, ty)
    return cx + dx * t, cy + dy * t


def rgba(color) -> int:
    return imgui.get_color_u32_rgba(color[0], color[1], color[2], 1.0)


def draw_label(draw_list, x, y, color, text) -> None:
    draw_list.add_text(x + 1, y + 1, imgui.get_color_u32_rgba(0.06, 0.06, 0.06, 1.0), text)
    draw_list.add_text(x, y, rgba(color), text)


def armor_label(armor: int, helmet: bool) -> str:
    if armor <= 0:
        return "Без брони"
    if helmet:
        return f"Броня {armor} + шлем"
    return f"Броня {armor} (тело)"


def trust_color(value: float) -> tuple[float, float, float]:
    if value >= 80.0:
        return (0.36, 0.95, 0.48)
    if value >= 60.0:
        return (1.0, 0.80, 0.25)
    return (1.0, 0.42, 0.42)


def matches_label(value: int) -> str:
    if value % 10 == 1 and value % 100 != 11:
        return f"{value} матч"
    if value % 10 in (2, 3, 4) and value % 100 not in (12, 13, 14):
        return f"{value} матча"
    return f"{value} матчей"


def players_label(value: int) -> str:
    if value % 10 == 1 and value % 100 != 11:
        return f"{value} игрок"
    if value % 10 in (2, 3, 4) and value % 100 not in (12, 13, 14):
        return f"{value} игрока"
    return f"{value} игроков"


def draw_segments(draw_list, x, y, segments, gap: float = 7.0) -> None:
    for text, color in segments:
        draw_label(draw_list, x, y, color, text)
        x += imgui.calc_text_size(text)[0] + gap


def draw_tracker_stats(draw_list, player, center_x: float, top_y: float,
                       width: float, height: float, settings: Settings,
                       tracker: "CstrackerCache | None") -> None:
    if tracker is None or not settings.tracker_stats:
        return
    stats = tracker.stats(int(player.get("steam_id") or 0))
    if not stats:
        return

    label_color = (0.63, 0.69, 0.80)
    value_color = (0.95, 0.96, 1.00)
    accent_color = (0.55, 0.76, 1.00)

    lines: list[list[tuple[str, tuple[float, float, float]]]] = []

    trust = stats.get("trust")
    faceit_level = stats.get("faceit_level")
    faceit_elo = stats.get("faceit_elo")
    premier = stats.get("premier")
    header: list[tuple[str, tuple[float, float, float]]] = []
    if trust is not None:
        header += [("TRUST", label_color), (f"{float(trust):.1f}%", trust_color(float(trust)))]
    if faceit_level:
        text = f"{int(faceit_level)} · {int(faceit_elo)}" if faceit_elo else str(int(faceit_level))
        header += [("FACEIT", label_color), (text, accent_color)]
    elif premier:
        header += [("PREMIER", label_color), (str(premier), accent_color)]
    if header:
        lines.append(header)

    body: list[tuple[str, tuple[float, float, float]]] = []
    kd = stats.get("kd")
    win_rate = stats.get("win_rate")
    adr = stats.get("adr")
    matches = stats.get("matches_total") or stats.get("matches")
    if kd is not None:
        body += [("K/D", label_color), (f"{float(kd):.2f}", value_color)]
    if win_rate is not None:
        body += [("WR", label_color), (f"{float(win_rate):g}%", value_color)]
    if adr is not None:
        body += [("ADR", label_color), (f"{float(adr):g}", value_color)]
    if matches:
        body.append((matches_label(int(matches)), (0.72, 0.77, 0.86)))
    if body:
        lines.append(body)

    reasons = stats.get("trust_reasons") or []
    if trust is not None and float(trust) < 100.0 and reasons:
        text = "   ".join(f"{delta} {label}" for delta, label in reasons[:2])
        lines.append([(text, (1.0, 0.72, 0.30))])

    if not lines:
        return

    line_h = imgui.calc_text_size("Ag")[1] + 1.0
    y = top_y
    for line in lines:
        if y + line_h > height:
            break
        total = sum(imgui.calc_text_size(text)[0] for text, _ in line)
        total += 7.0 * (len(line) - 1)
        x = max(2.0, min(center_x - total * 0.5, width - total - 2.0))
        draw_segments(draw_list, x, y, line)
        y += line_h


def draw_skeleton(draw_list, esp: Esp, player, matrix, width, height, color) -> None:
    bones = player["bones"]
    origin = player["origin"]
    points = {}
    for index in set(SPINE_BONES) | {b for pair in LEG_BONES for b in pair}:
        position = esp.bone_position(bones, index)
        if position is None:
            return
        if abs(position[2] - origin[2]) > BONE_SANITY:
            return
        screen = world_to_screen(matrix, position, width, height)
        if screen is None:
            return
        points[index] = screen

    for start, end in zip(SPINE_BONES, SPINE_BONES[1:]):
        draw_list.add_line(*points[start], *points[end], color, 1.4)
    for start, end in LEG_BONES:
        draw_list.add_line(*points[start], *points[end], color, 1.2)


def draw_bombs(draw_list, matrix, bombs, local_origin, width: float, height: float,
               settings: Settings) -> None:
    if not settings.bomb_esp:
        return

    for origin in bombs:
        distance = None
        if local_origin is not None:
            distance = math.dist(origin, local_origin) * UNIT_TO_METERS

        screen = world_to_screen(matrix, origin, width, height)
        if screen is None:
            if settings.arrows:
                direction = camera_direction(matrix, origin)
                if direction is not None:
                    px, py = edge_point(width * 0.5, height * 0.5, direction[0], direction[1],
                                        width * 0.5 - 40.0, height * 0.5 - 40.0)
                    dx, dy = direction
                    tip = (px + dx * 12.0, py + dy * 12.0)
                    base_x, base_y = px - dx * 4.0, py - dy * 4.0
                    draw_list.add_triangle_filled(
                        tip[0], tip[1],
                        base_x - dy * 6.0, base_y + dx * 6.0,
                        base_x + dy * 6.0, base_y - dx * 6.0,
                        rgba(BOMB_COLOR),
                    )
            continue

        x, y = screen
        if x < -20.0 or x > width + 20.0 or y < -20.0 or y > height + 20.0:
            continue

        radius = 6.0
        color = rgba(BOMB_COLOR)
        draw_list.add_triangle_filled(x, y - radius, x + radius, y, x, y + radius, color)
        draw_list.add_triangle_filled(x, y - radius, x, y + radius, x - radius, y, color)

        label = "C4"
        label_w, label_h = imgui.calc_text_size(label)
        draw_label(draw_list, x - label_w * 0.5, y - radius - label_h - 1.0, BOMB_COLOR, label)
        if distance is not None:
            text = f"{distance:.0f} m"
            text_w, _ = imgui.calc_text_size(text)
            draw_label(draw_list, x - text_w * 0.5, y + radius + 1.0, BOMB_COLOR, text)


def draw_players(draw_list, esp: Esp, matrix, players, local_team, local_origin,
                 width: float, height: float, settings: Settings,
                 avatars: "AvatarCache | None" = None,
                 tracker: "CstrackerCache | None" = None) -> None:
    for player in players:
        if not settings.show_teammates and player["team"] == local_team:
            continue

        distance = None
        if local_origin is not None:
            distance = math.dist(player["origin"], local_origin) * UNIT_TO_METERS
            if settings.max_distance > 0.0 and distance > settings.max_distance:
                continue

        head = world_to_screen(matrix, player["head"], width, height)
        feet = world_to_screen(matrix, player["origin"], width, height)
        color_tuple = settings.teammate_color if player["team"] == local_team else settings.enemy_color
        color = rgba(color_tuple)

        if head is None or feet is None:
            if settings.arrows:
                direction = camera_direction(matrix, player["head"])
                if direction is not None:
                    px, py = edge_point(width * 0.5, height * 0.5, direction[0], direction[1],
                                        width * 0.5 - 40.0, height * 0.5 - 40.0)
                    dx, dy = direction
                    tip = (px + dx * 12.0, py + dy * 12.0)
                    base_x, base_y = px - dx * 4.0, py - dy * 4.0
                    draw_list.add_triangle_filled(
                        tip[0], tip[1],
                        base_x - dy * 6.0, base_y + dx * 6.0,
                        base_x + dy * 6.0, base_y - dx * 6.0,
                        color,
                    )
            continue

        box_height = feet[1] - head[1]
        if box_height < 3.0 or box_height > height * 2.0:
            continue
        box_width = box_height * 0.45
        left = head[0] - box_width * 0.5
        right = head[0] + box_width * 0.5
        if right < 0.0 or left > width or feet[1] < 0.0 or head[1] > height:
            continue

        if settings.boxes:
            draw_list.add_rect(left, head[1], right, feet[1], color, settings.box_thickness)

        if settings.bomb_indicator and player.get("has_bomb"):
            # Оранжевая полоса по верху бокса — видно, у кого C4.
            draw_list.add_rect_filled(left, head[1], right, head[1] + 3.0, rgba(BOMB_COLOR))

        if settings.head_dot:
            draw_list.add_circle_filled(head[0], head[1], 2.5, color)

        if settings.snaplines:
            draw_list.add_line(width * 0.5, height - 1.0, head[0], head[1], color, 1.0)

        if settings.skeleton:
            draw_skeleton(draw_list, esp, player, matrix, width, height, color)

        if settings.health_bar:
            fraction = max(0.0, min(1.0, player["health"] / 100.0))
            bar_left = left - 7.0
            bar_right = bar_left + 3.0
            draw_list.add_rect_filled(bar_left, head[1], bar_right, feet[1],
                                      imgui.get_color_u32_rgba(0.05, 0.05, 0.05, 1.0))
            draw_list.add_rect_filled(bar_left, feet[1] - box_height * fraction, bar_right, feet[1],
                                      imgui.get_color_u32_rgba(1.0 - fraction, fraction, 0.0, 1.0))

        if settings.health_text:
            text = str(player["health"])
            text_w, text_h = imgui.calc_text_size(text)
            draw_label(draw_list, head[0] - text_w * 0.5, head[1] - text_h - 4.0,
                       color_tuple, text)

        if settings.distance_text and distance is not None:
            text = f"{distance:.0f} m"
            text_w, _ = imgui.calc_text_size(text)
            draw_label(draw_list, head[0] - text_w * 0.5, feet[1] + 3.0, color_tuple, text)

        stats_y = feet[1] + 3.0
        if settings.tracker_stats and settings.distance_text and distance is not None:
            stats_y += imgui.calc_text_size("0")[1] + 1.0
        draw_tracker_stats(draw_list, player, head[0], stats_y, width, height,
                           settings, tracker)

        if (settings.player_name or settings.weapon_text or settings.armor_text
                or settings.avatars or settings.bomb_indicator):
            lines: list[tuple[str, tuple[float, float, float]]] = []
            if settings.bomb_indicator and player.get("has_bomb"):
                lines.append(("C4 (бомба)", BOMB_COLOR))
            if settings.player_name and player.get("name"):
                lines.append((player["name"], color_tuple))
            if settings.weapon_text and player.get("weapon"):
                lines.append((player["weapon"], (0.92, 0.92, 0.97)))
            if settings.armor_text:
                lines.append((armor_label(int(player.get("armor") or 0), bool(player.get("helmet"))),
                              (0.70, 0.80, 1.0)))

            texture = 0
            if settings.avatars and avatars is not None:
                texture = avatars.texture(int(player.get("steam_id") or 0)) or 0

            if lines or texture:
                line_h = imgui.calc_text_size("Ag")[1] + 2.0
                text_width = max((imgui.calc_text_size(text)[0] for text, _ in lines), default=0.0)
                avatar_size = max(12.0, min(64.0, float(settings.avatar_size))) if texture else 0.0
                gap = 5.0 if texture else 0.0
                block_w = text_width + (avatar_size + gap if texture else 0.0)
                block_h = max(line_h * len(lines), avatar_size)

                health_offset = (imgui.calc_text_size("0")[1] + 4.0) if settings.health_text else 0.0
                info_x = head[0] - block_w * 0.5
                info_y = head[1] - block_h - 4.0 - health_offset
                info_x = max(2.0, min(info_x, width - block_w - 2.0))
                info_y = max(2.0, info_y)

                if texture:
                    top = info_y + (block_h - avatar_size) * 0.5
                    draw_list.add_image(
                        texture,
                        (info_x, top),
                        (info_x + avatar_size, top + avatar_size),
                        (0.0, 0.0),
                        (1.0, 1.0),
                        imgui.get_color_u32_rgba(1.0, 1.0, 1.0, 1.0),
                    )

                text_x = info_x + (avatar_size + gap if texture else 0.0)
                text_y = info_y + (block_h - line_h * len(lines)) * 0.5
                for offset, (text, text_color) in enumerate(lines):
                    draw_label(draw_list, text_x, text_y + offset * line_h, text_color, text)


def draw_radar(draw_list, origin_x: float, origin_y: float, size: float, players,
               local_origin, local_team, matrix, settings: Settings) -> None:
    center_x = origin_x + size * 0.5
    center_y = origin_y + size * 0.5
    radius = size * 0.5 - 2.0
    draw_list.add_circle_filled(center_x, center_y, radius, imgui.get_color_u32_rgba(0.04, 0.05, 0.08, 1.0))
    draw_list.add_circle(center_x, center_y, radius, imgui.get_color_u32_rgba(0.55, 0.60, 0.75, 1.0), 0, 1.2)
    draw_list.add_line(center_x - radius, center_y, center_x + radius, center_y,
                       imgui.get_color_u32_rgba(0.16, 0.18, 0.24, 1.0), 1.0)
    draw_list.add_line(center_x, center_y - radius, center_x, center_y + radius,
                       imgui.get_color_u32_rgba(0.16, 0.18, 0.24, 1.0), 1.0)

    if local_origin is None:
        return

    if settings.radar_rotate:
        fx, fy = matrix[12], matrix[13]
        norm = math.hypot(fx, fy)
        if norm < 1e-6:
            fx, fy = 1.0, 0.0
        else:
            fx, fy = fx / norm, fy / norm
    else:
        fx, fy = 1.0, 0.0

    scale = (radius - 6.0) / max(settings.radar_range, 1.0)

    for player in players:
        is_bomb = settings.bomb_indicator and player.get("has_bomb")
        if not settings.show_teammates and player["team"] == local_team and not is_bomb:
            continue
        dx = player["origin"][0] - local_origin[0]
        dy = player["origin"][1] - local_origin[1]
        forward = dx * fx + dy * fy
        right = dx * fy - dy * fx
        if math.hypot(forward, right) > settings.radar_range:
            continue
        color_tuple = BOMB_COLOR if is_bomb else (
            settings.teammate_color if player["team"] == local_team else settings.enemy_color)
        draw_list.add_circle_filled(center_x + right * scale, center_y - forward * scale,
                                    4.0 if is_bomb else 3.0, rgba(color_tuple))

    draw_list.add_triangle_filled(
        center_x, center_y - 7.0,
        center_x - 5.0, center_y + 5.0,
        center_x + 5.0, center_y + 5.0,
        imgui.get_color_u32_rgba(0.95, 0.95, 0.95, 1.0),
    )


# ------------------------------------------------------------------------- tkinter GUI


class PlayerBoard:
    """Потокобезопасный снимок игроков матча для вкладки в настройках."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._players: list[dict] = []
        self._local_team: int | None = None
        self._updated_at = 0.0

    def update(self, players, local_team, local_origin) -> None:
        snapshot = []
        for player in players:
            origin = player.get("origin")
            distance = None
            if origin and local_origin:
                distance = math.dist(origin, local_origin) * UNIT_TO_METERS
            snapshot.append({
                "name": player.get("name") or "unknown",
                "steam_id": int(player.get("steam_id") or 0),
                "team": player.get("team"),
                "health": int(player.get("health") or 0),
                "armor": int(player.get("armor") or 0),
                "helmet": bool(player.get("helmet")),
                "weapon": player.get("weapon") or "",
                "has_bomb": bool(player.get("has_bomb")),
                "distance": distance,
            })
        snapshot.sort(key=lambda item: (item["team"] == local_team, item["name"].lower()))
        with self._lock:
            self._players = snapshot
            self._local_team = local_team
            self._updated_at = time.time()

    def snapshot(self) -> tuple[list[dict], int | None]:
        with self._lock:
            return list(self._players), self._local_team


def team_label(team) -> str:
    return {2: "T", 3: "CT"}.get(team, "—")


class TkinterGUI:
    def __init__(self, settings: Settings, board: "PlayerBoard | None" = None,
                 tracker: "CstrackerCache | None" = None):
        self.settings = settings
        self.board = board
        self.tracker = tracker
        self.root = None
        self.thread = None
        self.running = False
        self.notebook = None
        self.players_tree = None
        self.players_status = None
        self.details_tab = None
        self.details_text = None
        self.details_title = None
        self._details_sid = 0
        self._details_text_cache = None
        self._row_ids: list[str] = []

    def start(self):
        if self.root is not None:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
            return

        self.thread = threading.Thread(target=self._create_window, daemon=True)
        self.thread.start()

    def stop(self):
        if self.root is not None:
            self.root.withdraw()

    def _create_window(self):
        self.root = tk.Tk()
        self.root.title("CS2 ESP Console")
        self.root.geometry("580x700")
        self.root.configure(bg="#1a1a2e")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Style
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#1a1a2e")
        style.configure("TLabel", background="#1a1a2e", foreground="#e0e0e0", font=("Segoe UI", 10))
        style.configure("TButton", background="#2d2d44", foreground="#e0e0e0", font=("Segoe UI", 10))
        style.configure("TCheckbutton", background="#1a1a2e", foreground="#e0e0e0", font=("Segoe UI", 10))
        style.map("TButton", background=[("active", "#3d3d5c")])
        style.configure("Treeview", background="#12121f", fieldbackground="#12121f",
                        foreground="#e0e0e0", rowheight=22, borderwidth=0)
        style.configure("Treeview.Heading", background="#2d2d44", foreground="#e0e0e0",
                        font=("Segoe UI", 9, "bold"))
        style.map("Treeview", background=[("selected", "#3d3d5c")],
                  foreground=[("selected", "#ffffff")])
        style.map("Treeview.Heading", background=[("active", "#3d3d5c")])

        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Header
        header = ttk.Label(main_frame, text="COMMAND CONSOLE // ESP", font=("Segoe UI", 14, "bold"))
        header.pack(pady=(0, 10))

        # Notebook for tabs
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill=tk.BOTH, expand=True)
        self.notebook = notebook

        # Visuals tab
        visuals_tab = ttk.Frame(notebook)
        notebook.add(visuals_tab, text="Visuals")

        ttk.Checkbutton(visuals_tab, text="ESP Enabled", variable=tk.BooleanVar(value=self.settings.esp_enabled),
                       command=lambda: setattr(self.settings, 'esp_enabled', not self.settings.esp_enabled)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Boxes", variable=tk.BooleanVar(value=self.settings.boxes),
                       command=lambda: setattr(self.settings, 'boxes', not self.settings.boxes)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Health Bar", variable=tk.BooleanVar(value=self.settings.health_bar),
                       command=lambda: setattr(self.settings, 'health_bar', not self.settings.health_bar)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Health Text", variable=tk.BooleanVar(value=self.settings.health_text),
                       command=lambda: setattr(self.settings, 'health_text', not self.settings.health_text)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Distance", variable=tk.BooleanVar(value=self.settings.distance_text),
                       command=lambda: setattr(self.settings, 'distance_text', not self.settings.distance_text)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Head Dot", variable=tk.BooleanVar(value=self.settings.head_dot),
                       command=lambda: setattr(self.settings, 'head_dot', not self.settings.head_dot)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Skeleton", variable=tk.BooleanVar(value=self.settings.skeleton),
                       command=lambda: setattr(self.settings, 'skeleton', not self.settings.skeleton)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Snaplines", variable=tk.BooleanVar(value=self.settings.snaplines),
                       command=lambda: setattr(self.settings, 'snaplines', not self.settings.snaplines)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Arrows", variable=tk.BooleanVar(value=self.settings.arrows),
                       command=lambda: setattr(self.settings, 'arrows', not self.settings.arrows)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Show Teammates", variable=tk.BooleanVar(value=self.settings.show_teammates),
                       command=lambda: setattr(self.settings, 'show_teammates', not self.settings.show_teammates)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Player Name", variable=tk.BooleanVar(value=self.settings.player_name),
                       command=lambda: setattr(self.settings, 'player_name', not self.settings.player_name)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Weapon", variable=tk.BooleanVar(value=self.settings.weapon_text),
                       command=lambda: setattr(self.settings, 'weapon_text', not self.settings.weapon_text)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Armor", variable=tk.BooleanVar(value=self.settings.armor_text),
                       command=lambda: setattr(self.settings, 'armor_text', not self.settings.armor_text)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Bomb Carrier (C4)", variable=tk.BooleanVar(value=self.settings.bomb_indicator),
                       command=lambda: setattr(self.settings, 'bomb_indicator', not self.settings.bomb_indicator)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Bomb ESP (C4 Drop)", variable=tk.BooleanVar(value=self.settings.bomb_esp),
                       command=lambda: setattr(self.settings, 'bomb_esp', not self.settings.bomb_esp)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Steam Avatars", variable=tk.BooleanVar(value=self.settings.avatars),
                       command=lambda: setattr(self.settings, 'avatars', not self.settings.avatars)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visuals_tab, text="Cstracker Stats", variable=tk.BooleanVar(value=self.settings.tracker_stats),
                       command=lambda: setattr(self.settings, 'tracker_stats', not self.settings.tracker_stats)).pack(anchor=tk.W, pady=2)

        # Players tab
        players_tab = ttk.Frame(notebook, padding=6)
        notebook.add(players_tab, text="Игроки")

        players_top = ttk.Frame(players_tab)
        players_top.pack(fill=tk.X)
        ttk.Label(players_top, text="Игроки текущего матча",
                  font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT)
        self.players_status = ttk.Label(players_top, text="", foreground="#94a3b8")
        self.players_status.pack(side=tk.RIGHT)

        tree_frame = ttk.Frame(players_tab)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 6))

        columns = ("name", "team", "hp", "kd", "trust", "rank")
        tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse")
        headings = {
            "name": ("Ник", 170, tk.W),
            "team": ("Ком.", 46, tk.CENTER),
            "hp": ("HP", 46, tk.CENTER),
            "kd": ("K/D", 52, tk.CENTER),
            "trust": ("Trust", 60, tk.CENTER),
            "rank": ("Ранг", 100, tk.W),
        }
        for key, (title, width, anchor) in headings.items():
            tree.heading(key, text=title)
            tree.column(key, width=width, anchor=anchor, stretch=key in ("name", "rank"))
        tree.tag_configure("good", foreground="#6cf08a")
        tree.tag_configure("warn", foreground="#ffcc55")
        tree.tag_configure("bad", foreground="#ff6b6b")
        tree.tag_configure("none", foreground="#94a3b8")

        tree_scroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=tree_scroll.set)
        tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tree.bind("<Double-1>", lambda _event: self._show_details())
        tree.bind("<Return>", lambda _event: self._show_details())
        self.players_tree = tree

        ttk.Button(players_tab, text="Подробнее о выбранном игроке",
                   command=self._show_details).pack(fill=tk.X)
        ttk.Label(players_tab, text="Двойной клик по игроку тоже открывает подробности",
                  foreground="#7c86a0").pack(anchor=tk.W, pady=(4, 0))

        # Details tab
        details_tab = ttk.Frame(notebook, padding=6)
        notebook.add(details_tab, text="Подробнее")
        self.details_tab = details_tab

        self.details_title = ttk.Label(details_tab, text="Выбери игрока во вкладке «Игроки»",
                                       font=("Segoe UI", 11, "bold"))
        self.details_title.pack(anchor=tk.W, pady=(0, 6))

        text_frame = ttk.Frame(details_tab)
        text_frame.pack(fill=tk.BOTH, expand=True)
        details_text = tk.Text(text_frame, bg="#12121f", fg="#e0e0e0", bd=0,
                               relief=tk.FLAT, wrap=tk.WORD, font=("Segoe UI", 10),
                               padx=8, pady=8, insertbackground="#e0e0e0",
                               selectbackground="#3d3d5c", cursor="arrow")
        details_scroll = ttk.Scrollbar(text_frame, orient=tk.VERTICAL,
                                       command=details_text.yview)
        details_text.configure(yscrollcommand=details_scroll.set)
        details_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        details_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        details_text.insert("1.0", "Выбери игрока во вкладке «Игроки» и нажми «Подробнее».")
        details_text.configure(state=tk.DISABLED)
        self.details_text = details_text

        ttk.Button(details_tab, text="Открыть профиль на cstracker.gg",
                   command=self._open_profile).pack(fill=tk.X, pady=(6, 0))

        # Colors tab
        colors_tab = ttk.Frame(notebook)
        notebook.add(colors_tab, text="Colors")

        ttk.Button(colors_tab, text="Enemy Color",
                  command=lambda: self._pick_color("enemy_color")).pack(fill=tk.X, pady=5)
        ttk.Button(colors_tab, text="Teammate Color",
                  command=lambda: self._pick_color("teammate_color")).pack(fill=tk.X, pady=5)

        # Radar tab
        radar_tab = ttk.Frame(notebook)
        notebook.add(radar_tab, text="Radar")

        ttk.Checkbutton(radar_tab, text="Radar Enabled", variable=tk.BooleanVar(value=self.settings.radar),
                       command=lambda: setattr(self.settings, 'radar', not self.settings.radar)).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(radar_tab, text="Rotate with View", variable=tk.BooleanVar(value=self.settings.radar_rotate),
                       command=lambda: setattr(self.settings, 'radar_rotate', not self.settings.radar_rotate)).pack(anchor=tk.W, pady=2)

        # Buttons
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=10)

        ttk.Button(btn_frame, text="Reset Defaults", command=self._reset).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        ttk.Button(btn_frame, text="Close", command=self._on_close).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)

        self.root.after(300, self._refresh_players)
        self.running = True
        self.root.mainloop()

    # ------------------------------------------------------------- players tab

    def _selected_sid(self) -> int:
        if self.players_tree is None:
            return 0
        selection = self.players_tree.selection()
        if not selection:
            return 0
        try:
            return int(selection[0])
        except ValueError:
            return 0

    def _show_details(self) -> None:
        sid = self._selected_sid()
        if not sid:
            return
        self._details_sid = sid
        self._details_text_cache = None
        if self.notebook is not None and self.details_tab is not None:
            self.notebook.select(self.details_tab)
        self._render_details(sid)

    def _open_profile(self) -> None:
        if self._details_sid:
            webbrowser.open(CST_URL.format(self._details_sid))

    def _refresh_players(self) -> None:
        if self.root is None:
            return
        try:
            self._update_players_tab()
            if self._details_sid:
                self._render_details(self._details_sid)
        except Exception:
            pass
        finally:
            if self.root is not None:
                try:
                    self.root.after(1000, self._refresh_players)
                except Exception:
                    pass

    def _update_players_tab(self) -> None:
        if self.players_tree is None or self.board is None:
            return

        players, _local_team = self.board.snapshot()
        selected = self._selected_sid()
        rows: list[tuple[str, tuple, str]] = []
        ids: list[str] = []

        for index, player in enumerate(players):
            sid = int(player.get("steam_id") or 0)
            iid = str(sid) if sid else f"unknown-{index}"
            ids.append(iid)

            stats = self.tracker.stats(sid) if self.tracker is not None and sid else None
            kd = f"{float(stats['kd']):.2f}" if stats and stats.get("kd") is not None else "—"
            trust = "—"
            tag = "none"
            if stats and stats.get("trust") is not None:
                value = float(stats["trust"])
                trust = f"{value:.1f}%"
                tag = "good" if value >= 80.0 else ("warn" if value >= 60.0 else "bad")

            rank = "—"
            if stats:
                if stats.get("faceit_level"):
                    rank = f"FACEIT {int(stats['faceit_level'])}"
                elif stats.get("premier"):
                    rank = str(stats["premier"])

            values = (player.get("name") or "unknown", team_label(player.get("team")),
                      str(player.get("health", 0)), kd, trust, rank)
            rows.append((iid, values, tag))

        if ids != self._row_ids:
            for iid in self.players_tree.get_children():
                self.players_tree.delete(iid)
            for iid, values, tag in rows:
                self.players_tree.insert("", tk.END, iid=iid, values=values, tags=(tag,))
            self._row_ids = ids
            if selected and str(selected) in ids:
                self.players_tree.selection_set(str(selected))
        else:
            for iid, values, tag in rows:
                self.players_tree.item(iid, values=values, tags=(tag,))

        if self.players_status is not None:
            if players:
                self.players_status.configure(
                    text=f"{players_label(len(players))} · {time.strftime('%H:%M:%S')}")
            else:
                self.players_status.configure(text="ожидание матча")

    def _render_details(self, sid: int) -> None:
        if self.details_text is None:
            return

        player = None
        if self.board is not None:
            players, _local_team = self.board.snapshot()
            player = next((item for item in players if item.get("steam_id") == sid), None)
        stats = self.tracker.stats(sid) if self.tracker is not None else None

        name = ((player or {}).get("name") or (stats or {}).get("name") or "unknown")
        parts = [f"Игрок: {name}", f"SteamID64: {sid}"]
        if player:
            parts.append(f"Команда: {team_label(player.get('team'))}")
            parts.append(f"Состояние: {player.get('health', 0)} HP · "
                         f"{armor_label(int(player.get('armor') or 0), bool(player.get('helmet')))}")
            if player.get("weapon"):
                parts.append(f"Оружие: {player['weapon']}")
            if player.get("has_bomb"):
                parts.append("C4: несёт бомбу")
            if player.get("distance") is not None:
                parts.append(f"Дистанция: {player['distance']:.0f} м")

        parts.append("")
        parts.append("── cstracker.gg ──")
        if not stats:
            parts.append("Статистика ещё не загружена.")
            parts.append("Профиль мог не обновиться — загляни позже или открой сайт.")
        else:
            if stats.get("trust") is not None:
                parts.append(f"Trust rating: {float(stats['trust']):.1f}%")
            for reason in (stats.get("trust_reasons") or []):
                if isinstance(reason, (list, tuple)) and len(reason) >= 2:
                    parts.append(f"  {reason[0]} — {reason[1]}")
            if stats.get("faceit_level"):
                elo = f" · {int(stats['faceit_elo'])} ELO" if stats.get("faceit_elo") else ""
                parts.append(f"FACEIT: level {int(stats['faceit_level'])}{elo}")
            if stats.get("premier"):
                parts.append(f"Premier: {stats['premier']}")

            total = stats.get("matches_total") or stats.get("matches")
            if total:
                line = f"Матчи: {total}"
                if stats.get("wins") is not None and stats.get("losses") is not None:
                    line += f" ({int(stats['wins'])}W / {int(stats['losses'])}L)"
                parts.append(line)

            fields = (
                ("K/D", "kd", "{:.2f}"),
                ("Win rate", "win_rate", "{:g}%"),
                ("ADR", "adr", "{:g}"),
                ("HLTV rating", "hltv", "{:.2f}"),
                ("KAST", "kast", "{:g}%"),
                ("Accuracy", "acc", "{:g}%"),
                ("TTD", "ttd", "{:g} ms"),
                ("Preaim", "preaim", "{:g}°"),
                ("Aim offset", "aim", "{:g}°"),
            )
            rendered = []
            for label, key, pattern in fields:
                value = stats.get(key)
                if value is None:
                    continue
                try:
                    rendered.append(f"{label}: {pattern.format(float(value))}")
                except (TypeError, ValueError):
                    continue
            if rendered:
                parts.append("")
                parts.append("Статистика:")
                parts.extend(f"  {line}" for line in rendered)

        parts.append("")
        parts.append(f"Профиль: https://cstracker.gg/players/{sid}")
        text = "\n".join(parts)
        if text == self._details_text_cache:
            return
        self._details_text_cache = text

        position = self.details_text.yview()[0]
        self.details_text.configure(state=tk.NORMAL)
        self.details_text.delete("1.0", tk.END)
        self.details_text.insert("1.0", text)
        self.details_text.configure(state=tk.DISABLED)
        self.details_text.yview_moveto(position)
        if self.details_title is not None:
            self.details_title.configure(text=f"Подробнее: {name}")

    def _pick_color(self, attr):
        color = colorchooser.askcolor(title=f"Choose {attr}")
        if color[0]:
            r, g, b = color[0]
            setattr(self.settings, attr, (r / 255.0, g / 255.0, b / 255.0))

    def _reset(self):
        self.settings.reset()

    def _on_close(self):
        if self.root:
            self.root.withdraw()


# ------------------------------------------------------------------ win32 glue


def game_window_rect() -> tuple[int, int, int, int] | None:
    hwnd = win32gui.FindWindow(GAME_WINDOW_CLASS, GAME_WINDOW_TITLE)
    if not hwnd:
        hwnd = win32gui.FindWindow(None, GAME_WINDOW_TITLE)
    if not hwnd:
        return None
    left, top, right, bottom = win32gui.GetClientRect(hwnd)
    origin_x, origin_y = win32gui.ClientToScreen(hwnd, (0, 0))
    width, height = right - left, bottom - top
    if width <= 0 or height <= 0:
        return None
    return origin_x, origin_y, width, height


def primary_screen_rect() -> tuple[int, int, int, int]:
    user32 = ctypes.windll.user32
    return 0, 0, user32.GetSystemMetrics(win32con.SM_CXSCREEN), user32.GetSystemMetrics(win32con.SM_CYSCREEN)


class KeyEdge:
    def __init__(self) -> None:
        self._down: set[int] = set()

    def pressed(self, vk: int) -> bool:
        down = bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)
        was_down = vk in self._down
        if down:
            self._down.add(vk)
        else:
            self._down.discard(vk)
        return down and not was_down


def set_interactive(hwnd: int, interactive: bool) -> None:
    style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
    if interactive:
        style &= ~(win32con.WS_EX_TRANSPARENT | win32con.WS_EX_NOACTIVATE)
    else:
        style |= win32con.WS_EX_TRANSPARENT | win32con.WS_EX_NOACTIVATE
    win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, style)
    win32gui.SetWindowPos(hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0,
                          win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE)


# ------------------------------------------------------------------------- main


def main() -> int:
    try:
        pm = pymem.Pymem("cs2.exe")
    except Exception as exc:
        print(f"cannot attach to cs2.exe: {exc}")
        print("start the game first and run this script as administrator")
        return 1

    try:
        client_module = pymem.process.module_from_name(pm.process_handle, "client.dll")
    except Exception as exc:
        print(f"cannot locate client.dll: {exc}")
        return 1

    offsets = load_offsets()
    esp = Esp(Reader(pm), client_module.lpBaseOfDll, client_module.SizeOfImage, offsets)
    print(f"\033[91mattached: client.dll @ {client_module.lpBaseOfDll:#x}, entity stride {esp.stride:#x}\033[0m", flush=True)

    settings = Settings()
    settings.log("Attached to CS2 successfully.")
    avatars = AvatarCache()
    tracker = CstrackerCache()
    board = PlayerBoard()
    bombs = BombScanner()
    bombs.start(esp)

    gui = TkinterGUI(settings, board, tracker)

    if not glfw.init():
        print("could not initialise GLFW")
        return 1

    glfw.window_hint(glfw.TRANSPARENT_FRAMEBUFFER, glfw.TRUE)
    glfw.window_hint(glfw.DECORATED, glfw.FALSE)
    glfw.window_hint(glfw.FLOATING, glfw.TRUE)
    glfw.window_hint(glfw.FOCUS_ON_SHOW, glfw.FALSE)
    glfw.window_hint(glfw.VISIBLE, glfw.FALSE)

    x, y, width, height = game_window_rect() or primary_screen_rect()
    window = glfw.create_window(width, height, "overlay", None, None)
    if not window:
        glfw.terminate()
        print("could not create the overlay window")
        return 1

    hwnd = glfw.get_win32_window(window)
    
    ex_style = (
        win32con.WS_EX_LAYERED
        | win32con.WS_EX_TRANSPARENT
        | win32con.WS_EX_NOACTIVATE
        | win32con.WS_EX_TOOLWINDOW
    )
    win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, ex_style)
    win32gui.SetLayeredWindowAttributes(hwnd, 0x000000, 0, win32con.LWA_COLORKEY)

    glfw.set_window_pos(window, x, y)
    glfw.show_window(window)
    win32gui.SetWindowPos(hwnd, win32con.HWND_TOPMOST, x, y, width, height,
                          win32con.SWP_NOACTIVATE | win32con.SWP_SHOWWINDOW)

    glfw.make_context_current(window)
    glfw.swap_interval(0)

    imgui.create_context()
    io = imgui.get_io()
    io.ini_file_name = ""
    try:
        io.fonts.add_font_from_file_ttf(FONT_FILE, FONT_SIZE,
                                        glyph_ranges=io.fonts.get_glyph_ranges_cyrillic())
    except Exception:
        pass
    renderer = GlfwRenderer(window)

    keys = KeyEdge()
    status = ""
    last_frame = time.perf_counter()
    fps = 0.0
    last_board = 0.0

    try:
        while not glfw.window_should_close(window):
            now = time.perf_counter()
            frame_time = now - last_frame
            last_frame = now
            if frame_time > 0.0:
                fps = 0.9 * fps + 0.1 * (1.0 / frame_time)

            glfw.poll_events()
            avatars.upload_ready()
            
            if keys.pressed(EXIT_VK):
                break
                
            if keys.pressed(MENU_VK):
                settings.menu_open = not settings.menu_open
                settings.log(f"Menu {'Opened' if settings.menu_open else 'Closed'}")
                
                if settings.menu_open:
                    gui.start()
                else:
                    gui.stop()

            current = game_window_rect()
            if current and (current[2], current[3]) != (width, height):
                x, y, width, height = current
                glfw.set_window_size(window, width, height)
                glfw.set_window_pos(window, x, y)
                win32gui.SetWindowPos(hwnd, win32con.HWND_TOPMOST, x, y, width, height,
                                      win32con.SWP_NOACTIVATE | win32con.SWP_SHOWWINDOW)
            elif current:
                x, y = current[0], current[1]

            matrix = esp.view_matrix()
            local_team = esp.local_team() if matrix else None
            local_origin = esp.local_origin() if matrix else None
            players = esp.players() if local_team is not None else []

            if now - last_board >= 0.5:
                board.update(players, local_team, local_origin)
                last_board = now

            if matrix is None or local_team is None:
                message = "waiting for a match (no local player)"
            else:
                message = f"in game: {len(players)} players"
            if message != status:
                if "waiting" not in status or "in game" not in message:
                     settings.log(message)
                status = message

            renderer.process_inputs()
            imgui.new_frame()

            imgui.set_next_window_position(0, 0)
            imgui.set_next_window_size(width, height)
            imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0.0, 0.0))
            with imgui.begin(
                "##overlay",
                flags=imgui.WINDOW_NO_TITLE_BAR
                | imgui.WINDOW_NO_RESIZE
                | imgui.WINDOW_NO_SCROLLBAR
                | imgui.WINDOW_NO_COLLAPSE
                | imgui.WINDOW_NO_BACKGROUND
                | imgui.WINDOW_NO_MOVE
                | imgui.WINDOW_NO_SAVED_SETTINGS,
            ):
                draw_list = imgui.get_window_draw_list()
                if settings.esp_enabled and matrix is not None and local_team is not None:
                    draw_players(draw_list, esp, matrix, players, local_team,
                                 local_origin, width, height, settings, avatars, tracker)
                if settings.esp_enabled and matrix is not None:
                    draw_bombs(draw_list, matrix, bombs.positions(), local_origin,
                               width, height, settings)
                if settings.radar and matrix is not None and local_team is not None:
                    size = settings.radar_size
                    draw_radar(draw_list, width - size - 24.0, height * 0.5 - size * 0.5, size,
                               players, local_origin, local_team, matrix, settings)
            imgui.pop_style_var()

            imgui.end_frame()
            imgui.render()

            gl.glViewport(0, 0, width, height)
            gl.glClearColor(0.0, 0.0, 0.0, 1.0)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT)
            renderer.render(imgui.get_draw_data())
            glfw.swap_buffers(window)
    finally:
        renderer.shutdown()
        glfw.terminate()

    return 0


if __name__ == "__main__":
    print_red_logo()
    sys.exit(main())