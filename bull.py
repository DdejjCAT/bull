from __future__ import annotations

import ctypes
import json
import math
import os
import struct
import subprocess
import sys
import time
import urllib.request

import glfw
import imgui
import pymem
import pymem.process
import win32con
import win32gui
from imgui.integrations.glfw import GlfwRenderer
import OpenGL.GL as gl

def debug_print(*args, debug: bool = False, prefix: str = "[DEBUG]") -> None:
    """
    Выводит сообщение в консоль только если debug=True.
    Принимает те же аргументы, что и обычный print().
    """
    if debug:
        # Преобразуем все аргументы в строки и объединяем их
        message = " ".join(str(arg) for arg in args)
        print(f"{prefix} {message}")

# ---------------------------------------------------------------- configuration

DUMPER_URL = "https://raw.githubusercontent.com/a2x/cs2-dumper/main/output/"
CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cs2_offsets_cache.json")
FONT_FILE = r"C:\Windows\Fonts\segoeui.ttf"
FONT_SIZE = 16.0

GAME_WINDOW_CLASS = "SDL_app"
GAME_WINDOW_TITLE = "Counter-Strike 2"

MENU_VK = win32con.VK_INSERT
EXIT_VK = win32con.VK_END
BHOP_VK = win32con.VK_F5
AIM_VK = win32con.VK_F6
RCS_VK = win32con.VK_F7
TRIGGER_VK = win32con.VK_F8

MAX_CONTROLLERS = 64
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

FL_ONGROUND = 1
IN_JUMP = 1 << 25

# ---------------------------------------------------------------------- offsets

def _field(classes: dict, class_name: str, field: str) -> int:
    try:
        return classes[class_name]["fields"][field]
    except KeyError:
        raise SystemExit(f"field not found: {class_name}.{field}")

def _field_safe(classes: dict, class_name: str, field: str, fallback: int = 0) -> int:
    try:
        return classes[class_name]["fields"][field]
    except KeyError:
        return fallback

class Offsets:
    def __init__(self, data: dict) -> None:
        client = data["offsets"]["client.dll"]
        classes = data["client"]["client.dll"]["classes"]
        base = "C_BaseEntity"

        self.entity_list = client["dwEntityList"]
        self.local_player_pawn = client["dwLocalPlayerPawn"]
        self.view_matrix = client["dwViewMatrix"]

        self.team = _field(classes, base, "m_iTeamNum")
        self.health = _field(classes, base, "m_iHealth")
        self.life_state = _field(classes, base, "m_lifeState")
        self.game_scene = _field(classes, base, "m_pGameSceneNode")
        self.model_state = _field(classes, "CSkeletonInstance", "m_modelState")
        self.player_pawn_handle = _field(classes, "CCSPlayerController", "m_hPlayerPawn")

        self.flags = _field_safe(classes, base, "m_fFlags", 0x3F4)
        self.movement_services = _field_safe(classes, "C_BasePlayerPawn", "m_pMovementServices", 0)
        self.movement_buttons = _field_safe(classes, "CPlayer_MovementServices", "m_nButtons", 0)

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

    def f32(self, address: int) -> float:
        return struct.unpack("<f", self._pm.read_bytes(address, 4))[0]

    def f32x2(self, address: int) -> tuple[float, float]:
        return struct.unpack("<2f", self._pm.read_bytes(address, 8))

    def f32x3(self, address: int) -> tuple[float, float, float]:
        return struct.unpack("<3f", self._pm.read_bytes(address, 12))

    def f32x16(self, address: int) -> tuple[float, ...]:
        return struct.unpack("<16f", self._pm.read_bytes(address, 64))

    def write_u64(self, address: int, value: int) -> None:
        self._pm.write_bytes(address, struct.pack("<Q", value & 0xFFFFFFFFFFFFFFFF), 8)

def chunk_address(base: int, index: int) -> int:
    return base + ENTITY_CHUNK_BASE + 8 * ((index & 0x7FFF) >> ENTITY_CHUNK_SHIFT)

# ------------------------------------------------------------------------- mouse

_ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong

class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long),
                ("mouseData", ctypes.c_ulong), ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong), ("dwExtraInfo", _ULONG_PTR)]

class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT)]

class _INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("u", _INPUTUNION)]

_user32 = ctypes.windll.user32
_user32.SendInput.argtypes = (ctypes.c_uint, ctypes.POINTER(_INPUT), ctypes.c_int)
_user32.SendInput.restype = ctypes.c_uint

class MouseMover:
    @staticmethod
    def move(dx: int, dy: int) -> None:
        if dx == 0 and dy == 0:
            return
        mi = _MOUSEINPUT(dx=dx, dy=dy, mouseData=0, dwFlags=0x0001, time=0, dwExtraInfo=0)
        inp = _INPUT(type=0, u=_INPUTUNION(mi=mi))
        _user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))

# ----------------------------------------------------------------- notifications

class Notification:
    def __init__(self, text: str, color: tuple[float, float, float], duration: float = 2.5):
        self.text = text
        self.color = color
        self.duration = duration
        self.fade_in = 0.3
        self.hold = duration - 0.6
        self.fade_out = 0.3
        self.created_at = time.perf_counter()
        self.scale = 0.0
        self.alpha = 0.0
    
    def update(self) -> bool:
        elapsed = time.perf_counter() - self.created_at
        if elapsed > self.duration:
            return False
        
        if elapsed < self.fade_in:
            t = elapsed / self.fade_in
            t = 1 - (1 - t) ** 3
            self.alpha = t
            self.scale = 0.8 + 0.2 * t
        elif elapsed < self.fade_in + self.hold:
            self.alpha = 1.0
            self.scale = 1.0
        else:
            t = (elapsed - self.fade_in - self.hold) / self.fade_out
            t = t ** 3
            self.alpha = 1.0 - t
            self.scale = 1.0 - 0.1 * t
        
        return True
    
    def draw(self, draw_list, screen_w: float, screen_h: float, index: int):
        if self.alpha <= 0.01:
            return
        
        base_y = screen_h * 0.8  
        y_offset = base_y + index * 70
        
        text_size = imgui.calc_text_size(self.text)
        padding_x = 30.0
        padding_y = 15.0
        box_w = (text_size.x + padding_x * 2) * self.scale
        box_h = (text_size.y + padding_y * 2) * self.scale
        
        box_x = (screen_w - box_w) * 0.5
        box_y = y_offset - box_h * 0.5
        
        r, g, b = self.color
        a = self.alpha
        
        shadow_offset = 4.0
        draw_list.add_rect_filled(
            box_x + shadow_offset, box_y + shadow_offset,
            box_x + box_w + shadow_offset, box_y + box_h + shadow_offset,
            imgui.get_color_u32_rgba(0.0, 0.0, 0.0, 0.5 * a), 10.0
        )
        
        bg_r = r * 0.15
        bg_g = g * 0.15
        bg_b = b * 0.15
        draw_list.add_rect_filled(
            box_x, box_y, box_x + box_w, box_y + box_h,
            imgui.get_color_u32_rgba(bg_r, bg_g, bg_b, 0.85 * a), 10.0
        )
        
        draw_list.add_rect(
            box_x, box_y, box_x + box_w, box_y + box_h,
            imgui.get_color_u32_rgba(r, g, b, a), 10.0, 0, 2.0
        )
        
        text_x = box_x + (box_w - text_size.x * self.scale) * 0.5
        text_y = box_y + (box_h - text_size.y * self.scale) * 0.5
        
        draw_list.add_text(
            text_x + 1, text_y + 1,
            imgui.get_color_u32_rgba(0.0, 0.0, 0.0, 0.8 * a),
            self.text
        )
        draw_list.add_text(
            text_x, text_y,
            imgui.get_color_u32_rgba(r, g, b, a),
            self.text
        )


class NotificationManager:
    COLORS = {
        'aimbot': (0.65, 0.35, 0.95),
        'rcs': (0.95, 0.35, 0.35),
        'bhop': (0.35, 0.95, 0.50),
        'menu': (0.95, 0.75, 0.25),
        'info': (0.50, 0.75, 0.95),
        'error': (0.95, 0.20, 0.20),
        'success': (0.20, 0.95, 0.40),
        'warning': (1.00, 0.60, 0.10),
        'trigger': (0.95, 0.50, 0.15),
        'esp': (0.35, 0.75, 0.95),
    }
    
    CONSOLE_COLORS = {
        'aimbot': "\033[95m", 'rcs': "\033[91m", 'bhop': "\033[92m",
        'menu': "\033[93m", 'info': "\033[94m", 'error': "\033[91m",
        'success': "\033[92m", 'warning': "\033[93m", 'trigger': "\033[33m",
        'esp': "\033[96m",
    }
    
    def __init__(self):
        self.notifications: list[Notification] = []
    
    def show(self, text: str, category: str = 'info', duration: float = 2.5):
        color = self.COLORS.get(category, self.COLORS['info'])
        self.notifications.append(Notification(text, color, duration))
    
    def notify(self, text: str, category: str = 'info', duration: float = 2.5):
        color_code = self.CONSOLE_COLORS.get(category, "\033[0m")
        reset = "\033[0m"
        timestamp = time.strftime('%H:%M:%S')
        icons = {
            'aimbot': '🎯', 'rcs': '🔫', 'bhop': '🐰', 'menu': '📋',
            'info': 'ℹ️', 'error': '❌', 'success': '✅',
            'warning': '⚠️', 'trigger': '⚡', 'esp': '👁',
        }
        icon = icons.get(category, '•')
        print(f"{color_code}[{timestamp}] {icon} {text}{reset}", flush=True)
        self.show(text, category, duration)
    
    def update_and_draw(self, draw_list, screen_w: float, screen_h: float):
        self.notifications = [n for n in self.notifications if n.update()]
        for i, notif in enumerate(self.notifications):
            notif.draw(draw_list, screen_w, screen_h, i)

# ------------------------------------------------------------------------- bhop

class SimpleBHop:
    def __init__(self, reader: Reader, offsets: Offsets):
        self.reader = reader
        self.off = offsets
        self.enabled = False
        self.jump_triggered = False
        self.method = "unknown"
        
        if offsets.movement_services and offsets.movement_buttons:
            self.method = "movement_services"
        else:
            self.method = "keybd_event"

    def toggle(self) -> bool:
        self.enabled = not self.enabled
        self.jump_triggered = False
        return self.enabled

    def tick(self, local_pawn: int):
        if not self.enabled or not local_pawn:
            return

        try:
            flags = self.reader.u32(local_pawn + self.off.flags)
            on_ground = bool(flags & FL_ONGROUND)
            space = bool(ctypes.windll.user32.GetAsyncKeyState(0x20) & 0x8000)

            if space and on_ground and not self.jump_triggered:
                if self.method == "movement_services":
                    self._jump_via_movement(local_pawn)
                else:
                    self._jump_via_keybd()
                self.jump_triggered = True
            elif not space:
                self.jump_triggered = False
        except Exception:
            pass

    def _jump_via_movement(self, pawn: int):
        try:
            mov_svc = self.reader.u64(pawn + self.off.movement_services)
            if not mov_svc or mov_svc < 0x10000:
                self._jump_via_keybd()
                return
            buttons = self.reader.u64(mov_svc + self.off.movement_buttons)
            self.reader.write_u64(mov_svc + self.off.movement_buttons, buttons | IN_JUMP)
        except Exception:
            self._jump_via_keybd()

    def _jump_via_keybd(self):
        ctypes.windll.user32.keybd_event(0x20, 0, 0, 0)
        ctypes.windll.user32.keybd_event(0x20, 0, 0x0002, 0)

# ------------------------------------------------------------------------- esp reader (для aimbot/triggerbot)

def world_to_screen(matrix, point, width: float, height: float):
    x, y, z = point
    m0, m1, m2, m3 = matrix[0], matrix[1], matrix[2], matrix[3]
    m4, m5, m6, m7 = matrix[4], matrix[5], matrix[6], matrix[7]
    m12, m13, m14, m15 = matrix[12], matrix[13], matrix[14], matrix[15]
    
    w = m12 * x + m13 * y + m14 * z + m15
    if w <= 0.001:
        return None
        
    sx = m0 * x + m1 * y + m2 * z + m3
    sy = m4 * x + m5 * y + m6 * z + m7
    
    hw = width * 0.5
    hh = height * 0.5
    
    return (hw + hw * sx / w, hh - hh * sy / w)


class EspReader:
    """Читает данные из памяти для aimbot/triggerbot. ESP рисует отдельный esp.py."""
    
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

    def view_matrix(self):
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

    def local_team(self):
        pawn = self.local_pawn()
        if not pawn:
            return None
        try:
            return self.reader.i32(pawn + self.off.team)
        except Exception:
            return None

    def local_origin(self):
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

    def _player(self, index: int, entity_list: int, local_pawn: int):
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

            return {
                "team": team, "health": health, "origin": origin,
                "head": self._head(bones, origin),
                "head_bone": self._head_bone(bones, origin),
                "bones": bones,
            }
        except Exception:
            return None

    def _head(self, bones: int, origin):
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

    def _head_bone(self, bones: int, origin):
        if not bones:
            return None
        try:
            head = self.reader.f32x3(bones + HEAD_BONE * BONE_STRIDE)
        except Exception:
            return None
        if not all(math.isfinite(v) and abs(v) < 1e6 for v in head):
            return None
        return (head[0], head[1], head[2])

# ----------------------------------------------------------------------- aimbot

class Aimbot:
    def __init__(self, reader: Reader, offsets: Offsets, esp_reader: EspReader):
        self.reader = reader
        self.off = offsets
        self.esp = esp_reader
        self.enabled = False
        
        self.fov = 200.0
        self.strength = 3.0
        self.target_team = False
        
        self._user32 = ctypes.windll.user32
        self._low_strength_warned = False

    def toggle(self) -> bool:
        self.enabled = not self.enabled
        return self.enabled

    def set_strength(self, value: float) -> None:
        self.strength = value
        if value < 3.0 and not self._low_strength_warned:
            self._low_strength_warned = True
            return True
        if value >= 3.0:
            self._low_strength_warned = False
        return False

    def tick(self, players: list[dict], matrix, width: int, height: int, local_team: int):
        if not self.enabled or matrix is None or local_team is None:
            return

        try:
            if not (self._user32.GetAsyncKeyState(0x01) & 0x8000):
                return

            cx = width * 0.5
            cy = height * 0.5

            best_target = None
            best_dist = float("inf")

            for player in players:
                if not self.target_team and player["team"] == local_team:
                    continue
                if player["health"] <= 0:
                    continue

                head_bone = player.get("head_bone")
                if head_bone is None:
                    continue

                screen = world_to_screen(matrix, head_bone, width, height)
                if screen is None:
                    continue

                sx, sy = screen
                if sx < 0 or sx > width or sy < 0 or sy > height:
                    continue

                dist = math.hypot(sx - cx, sy - cy)
                if dist > self.fov:
                    continue

                if dist < best_dist:
                    best_dist = dist
                    best_target = (sx, sy)

            if not best_target:
                return

            target_x, target_y = best_target

            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
            
            cursor = POINT()
            self._user32.GetCursorPos(ctypes.byref(cursor))

            dx = target_x - cursor.x
            dx = int(dx / self.strength)

            if abs(dx) < 1:
                return

            MouseMover.move(dx, 0)

        except Exception:
            pass

# --------------------------------------------------------------------------- rcs

class RCS:
    def __init__(self, reader: Reader, offsets: Offsets):
        self.reader = reader
        self.off = offsets
        self.enabled = False
        
        self.force_y = 2.5
        self.force_x = 0.0
        self.duration = 2.0
        
        self._user32 = ctypes.windll.user32
        self._shoot_start = None

    def toggle(self) -> bool:
        self.enabled = not self.enabled
        self._shoot_start = None
        return self.enabled

    def tick(self, local_pawn: int):
        if not self.enabled or not local_pawn:
            return

        try:
            lmb_pressed = bool(self._user32.GetAsyncKeyState(0x01) & 0x8000)
            
            if not lmb_pressed:
                self._shoot_start = None
                return
            
            if self._shoot_start is None:
                self._shoot_start = time.perf_counter()
            
            shoot_time = time.perf_counter() - self._shoot_start
            if shoot_time > self.duration:
                return
            
            dy = int(self.force_y)
            dx = int(self.force_x)
            
            if abs(dx) > 0 or abs(dy) > 0:
                MouseMover.move(dx, dy)
        except Exception:
            pass

# ------------------------------------------------------------------- triggerbot

class TriggerBot:
    def __init__(self, reader: Reader, offsets: Offsets, esp_reader: EspReader):
        self.reader = reader
        self.off = offsets
        self.esp = esp_reader
        self.enabled = False
        
        self.fov_angle = 3.0
        self.screen_radius = 40.0
        self.delay = 0.015
        self.shoot_duration = 0.010
        
        self._user32 = ctypes.windll.user32
        self._last_shot = 0.0

    def toggle(self) -> bool:
        self.enabled = not self.enabled
        return self.enabled

    def tick(self, local_pawn: int, players: list[dict], matrix, width: int, height: int, local_team: int):
        if not self.enabled or not local_pawn or matrix is None or local_team is None:
            return

        try:
            if not (self._user32.GetAsyncKeyState(0x12) & 0x8000):
                return

            now = time.perf_counter()
            if now - self._last_shot < self.delay:
                return

            local_scene = self.reader.u64(local_pawn + self.off.game_scene)
            if not local_scene:
                return
            local_origin = self.reader.f32x3(local_scene + SCENE_ABS_ORIGIN)

            forward_x = matrix[0]
            forward_y = matrix[4]
            forward_z = matrix[8]
            
            view_yaw = math.degrees(math.atan2(forward_y, forward_x))
            view_pitch = math.degrees(math.asin(max(-1.0, min(1.0, -forward_z))))

            cx = width * 0.5
            cy = height * 0.5

            for player in players:
                if player["team"] == local_team:
                    continue
                if player["health"] <= 0:
                    continue

                head = player.get("head_bone", player["head"])
                
                screen = world_to_screen(matrix, head, width, height)
                if screen is None:
                    continue

                sx, sy = screen
                if sx < 0 or sx > width or sy < 0 or sy > height:
                    continue

                screen_dist = math.hypot(sx - cx, sy - cy)
                if screen_dist > self.screen_radius:
                    continue

                dx = head[0] - local_origin[0]
                dy = head[1] - local_origin[1]
                dz = head[2] - local_origin[2]
                
                distance = math.sqrt(dx*dx + dy*dy + dz*dz)
                if distance < 10.0:
                    continue

                target_yaw = math.degrees(math.atan2(dy, dx))
                target_pitch = math.degrees(math.atan2(-dz, math.hypot(dx, dy)))

                yaw_diff = abs(target_yaw - view_yaw)
                while yaw_diff > 180:
                    yaw_diff -= 360
                while yaw_diff < -180:
                    yaw_diff += 360
                yaw_diff = abs(yaw_diff)
                
                pitch_diff = abs(target_pitch - view_pitch)

                angle_diff = math.hypot(yaw_diff, pitch_diff)
                if angle_diff > self.fov_angle:
                    continue

                self._shoot()
                self._last_shot = now
                return

        except Exception:
            pass

    def _shoot(self):
        self._user32.mouse_event(0x0002, 0, 0, 0, 0)
        time.sleep(self.shoot_duration)
        self._user32.mouse_event(0x0004, 0, 0, 0, 0)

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

def set_overlay_interactive(hwnd: int, interactive: bool) -> None:
    style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
    if interactive:
        style &= ~(win32con.WS_EX_TRANSPARENT | win32con.WS_EX_NOACTIVATE)
    else:
        style |= win32con.WS_EX_TRANSPARENT | win32con.WS_EX_NOACTIVATE
    win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, style)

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

# --------------------------------------------------------------------- menu

def draw_menu(aimbot: Aimbot, rcs: RCS, bhop: SimpleBHop,
              triggerbot: TriggerBot, notify_mgr: NotificationManager,
              menu_open: bool, esp_process) -> None:
    if not menu_open:
        return
    
    io = imgui.get_io()
    display_w, display_h = io.display_size
    window_w, window_h = 420, 520
    pos_x = (display_w - window_w) * 0.5
    pos_y = (display_h - window_h) * 0.5
    
    imgui.set_next_window_position(pos_x, pos_y)
    imgui.set_next_window_size(window_w, window_h)
    
    imgui.push_style_color(imgui.COLOR_WINDOW_BACKGROUND, 0.10, 0.10, 0.18, 0.95)
    imgui.push_style_color(imgui.COLOR_TITLE_BACKGROUND, 0.48, 0.25, 0.89, 1.0)
    imgui.push_style_color(imgui.COLOR_BUTTON, 0.48, 0.25, 0.89, 1.0)
    imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, 0.61, 0.37, 0.89, 1.0)
    imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, 0.36, 0.18, 0.77, 1.0)
    imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND, 0.18, 0.18, 0.27, 1.0)
    imgui.push_style_color(imgui.COLOR_CHECK_MARK, 0.48, 0.25, 0.89, 1.0)
    imgui.push_style_color(imgui.COLOR_SLIDER_GRAB, 0.48, 0.25, 0.89, 1.0)
    imgui.push_style_color(imgui.COLOR_TAB, 0.18, 0.18, 0.27, 1.0)
    imgui.push_style_color(imgui.COLOR_TAB_HOVERED, 0.48, 0.25, 0.89, 1.0)
    imgui.push_style_color(imgui.COLOR_TAB_ACTIVE, 0.48, 0.25, 0.89, 1.0)
    
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (15.0, 15.0))
    imgui.push_style_var(imgui.STYLE_WINDOW_ROUNDING, 8.0)
    imgui.push_style_var(imgui.STYLE_FRAME_ROUNDING, 5.0)
    imgui.push_style_var(imgui.STYLE_GRAB_ROUNDING, 5.0)
    
    opened, visible = imgui.begin("BULL // CONTROL PANEL", True,
                                  imgui.WINDOW_NO_COLLAPSE | imgui.WINDOW_NO_RESIZE)
    
    if visible:
        # Статус ESP процесса
        esp_alive = esp_process is not None and esp_process.poll() is None
        status_color = (0.29, 0.85, 0.50) if esp_alive else (0.95, 0.20, 0.20)
        status_text = "● ESP: RUNNING" if esp_alive else "● ESP: STOPPED"
        imgui.text_colored(status_text, *status_color)
        imgui.separator()
        
        if imgui.begin_tab_bar("MainTabs"):
            if imgui.begin_tab_item("🎯 Aimbot")[0]:
                imgui.text("FOV (радиус поиска)")
                changed, value = imgui.slider_float("##fov", aimbot.fov, 50.0, 500.0)
                if changed:
                    aimbot.fov = value
                imgui.text(f"Current: {aimbot.fov:.0f}")
                
                imgui.separator()
                imgui.text("Strength (сила наведения)")
                changed, value = imgui.slider_float("##strength", aimbot.strength, 1.0, 20.0)
                if changed:
                    show_warn = aimbot.set_strength(value)
                    if show_warn:
                        notify_mgr.notify("⚠️ ЗНАЧЕНИЕ МЕНЬШЕ 3 МОЖЕТ ПРИВЕСТИ К БАНУ!", 'warning', 4.0)
                imgui.text(f"Current: {aimbot.strength:.1f}")
                
                if aimbot.strength < 3.0:
                    imgui.text_colored("⚠️ ЗНАЧЕНИЕ МЕНЬШЕ 3 МОЖЕТ ПРИВЕСТИ К БАНУ!", 1.0, 0.6, 0.1)
                else:
                    imgui.text_disabled("💡 3+ безопасно, 1 = телепорт")
                
                imgui.separator()
                if imgui.button("TOGGLE AIMBOT (F6)", width=380):
                    aimbot.toggle()
                
                status_text = "● ON" if aimbot.enabled else "○ OFF"
                status_color = (0.29, 0.85, 0.50) if aimbot.enabled else (0.40, 0.40, 0.40)
                imgui.text_colored(status_text, *status_color)
                
                imgui.end_tab_item()
            
            if imgui.begin_tab_item("🔫 RCS")[0]:
                imgui.text("Force Y (тяга вниз)")
                changed, value = imgui.slider_float("##fy", rcs.force_y, 0.0, 10.0)
                if changed:
                    rcs.force_y = value
                imgui.text(f"Current: {rcs.force_y:.1f}")
                
                imgui.separator()
                imgui.text("Duration (время работы, сек)")
                changed, value = imgui.slider_float("##duration", rcs.duration, 0.5, 5.0)
                if changed:
                    rcs.duration = value
                imgui.text(f"Current: {rcs.duration:.1f} sec")
                imgui.text_disabled("💡 RCS работает только первые N секунд стрельбы")
                
                imgui.separator()
                imgui.text("Force X (боковая)")
                changed, value = imgui.slider_float("##fx", rcs.force_x, -2.0, 2.0)
                if changed:
                    rcs.force_x = value
                imgui.text(f"Current: {rcs.force_x:.1f}")
                
                imgui.separator()
                if imgui.button("TOGGLE RCS (F7)", width=380):
                    rcs.toggle()
                
                status_text = "● ON" if rcs.enabled else "○ OFF"
                status_color = (0.29, 0.85, 0.50) if rcs.enabled else (0.40, 0.40, 0.40)
                imgui.text_colored(status_text, *status_color)
                
                imgui.end_tab_item()
            
            if imgui.begin_tab_item("⚡ Trigger")[0]:
                imgui.text("FOV Angle (градусы)")
                changed, value = imgui.slider_float("##trig_fov", triggerbot.fov_angle, 1.0, 10.0)
                if changed:
                    triggerbot.fov_angle = value
                imgui.text(f"Current: {triggerbot.fov_angle:.1f}°")
                
                imgui.separator()
                imgui.text("Screen Radius (пиксели)")
                changed, value = imgui.slider_float("##trig_radius", triggerbot.screen_radius, 10.0, 100.0)
                if changed:
                    triggerbot.screen_radius = value
                imgui.text(f"Current: {triggerbot.screen_radius:.0f}px")
                
                imgui.separator()
                imgui.text("Delay (задержка, сек)")
                changed, value = imgui.slider_float("##trig_delay", triggerbot.delay, 0.005, 0.050)
                if changed:
                    triggerbot.delay = value
                imgui.text(f"Current: {triggerbot.delay:.3f}s")
                
                imgui.separator()
                if imgui.button("TOGGLE TRIGGERBOT (F8)", width=380):
                    triggerbot.toggle()
                
                status_text = "● ON" if triggerbot.enabled else "○ OFF"
                status_color = (0.29, 0.85, 0.50) if triggerbot.enabled else (0.40, 0.40, 0.40)
                imgui.text_colored(status_text, *status_color)
                
                imgui.text_disabled("💡 Зажми ALT для активации стрельбы")
                imgui.text_disabled("💡 Не стреляет сквозь стены")
                
                imgui.end_tab_item()
            
            if imgui.begin_tab_item("🐰 BHop")[0]:
                imgui.text(f"Method: {bhop.method}")
                
                imgui.separator()
                if imgui.button("TOGGLE BHOP (F5)", width=380):
                    bhop.toggle()
                
                status_text = "● ON" if bhop.enabled else "○ OFF"
                status_color = (0.29, 0.85, 0.50) if bhop.enabled else (0.40, 0.40, 0.40)
                imgui.text_colored(status_text, *status_color)
                
                imgui.text_disabled("💡 Зажми SPACE для прыжков")
                
                imgui.end_tab_item()
            
            imgui.end_tab_bar()
        
        imgui.separator()
        imgui.text_disabled("INSERT — меню | END — выход")
        imgui.text_disabled("ESP настраивается в отдельном окне esp.py")
    
    imgui.end()
    
    imgui.pop_style_var(4)
    imgui.pop_style_color(11)

# ------------------------------------------------------------------------- main

def print_red_logo():
    RED, YELLOW, RESET = "\033[91m", "\033[93m", "\033[0m"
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
by @error_kill (TG/DS)
Good Luck! ;)
Subscribe to @error_kill_bio in Telegram!
This is a FREE OPENSOURCE CHEAT; if you were sold it, you’ve been scammed!
--------------------------------------------------------------------------
Best Undetect Legit Loader
Создан @error_kill (ТГ/ДС)
Удачи! ;)
Подписывайтесь на @error_kill_bio в Telegram!
Это БЕСПЛАТНЫЙ OPENSOURCE ЧИТ, если вам его продали - вас заскамили!

"""
    print(RED + logo + RESET)
    cpu = os.environ.get("PROCESSOR_IDENTIFIER", "").lower()
    if "authenticamd" in cpu or ("amd" in cpu and "intel" not in cpu):
        print(f"{YELLOW}[!] AMD CPU detected, GUI may not work correctly.{RESET}\n")


def launch_esp_module() -> subprocess.Popen | None:
    """Запускает esp.py как отдельный процесс и возвращает объект процесса."""
    esp_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "esp.py")
    
    if not os.path.exists(esp_path):
        print(f"\033[91m[!] esp.py not found at {esp_path}\033[0m")
        return None
    
    try:
        # Используем Popen для получения контроля над процессом
        # CREATE_NO_WINDOW скрывает консольное окно pythonw/python
        creation_flags = 0
        if sys.platform == 'win32':
            creation_flags = subprocess.CREATE_NO_WINDOW
            
        process = subprocess.Popen(
            [sys.executable, esp_path], # Используем тот же python, что и основной скрипт
            creationflags=creation_flags
        )
        
        # Даем пару секунд на инициализацию, чтобы проверить, не упал ли он сразу
        time.sleep(0.5)
        if process.poll() is not None:
            # Процесс уже завершился (ошибка в esp.py)
            print(f"\033[91m[!] ESP module crashed immediately with code {process.returncode}\033[0m")
            return None
            
        return process
        
    except Exception as exc:
        print(f"\033[91m[!] failed to launch esp.py: {exc}\033[0m")
        return None

def launch_music_module() -> subprocess.Popen | None:
    """Запускает music.py как отдельный процесс и возвращает объект процесса."""
    music_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.py")
    
    # ИСПРАВЛЕНО: проверка music_path вместо esp_path
    if not os.path.exists(music_path):
        print(f"\033[91m[!] music.py not found at {music_path}\033[0m")
        return None
    
    try:
        creation_flags = 0
        if sys.platform == 'win32':
            creation_flags = subprocess.CREATE_NO_WINDOW
            
        process = subprocess.Popen(
            [sys.executable, music_path],
            creationflags=creation_flags
        )
        
        time.sleep(0.5)
        if process.poll() is not None:
            # ИСПРАВЛЕНО: сообщение об ошибке теперь относится к Music
            print(f"\033[91m[!] Music module crashed immediately with code {process.returncode}\033[0m")
            return None
            
        return process
        
    except Exception as exc:
        print(f"\033[91m[!] failed to launch music.py: {exc}\033[0m")
        return None

def main() -> int:
    # 1. Запускаем оба модуля
    esp_process = launch_esp_module()
    music_process = launch_music_module()

    if esp_process is None:
        print("\033[93m[!] Continuing without ESP module...\033[0m")
    
    if music_process is None:
        print("\033[93m[!] Continuing without Music module...\033[0m")
    
    try:
        pm = pymem.Pymem("cs2.exe")
    except Exception as exc:
        print(f"cannot attach to cs2.exe: {exc}")
        if esp_process:
            esp_process.terminate()
        return 1

    try:
        client_module = pymem.process.module_from_name(pm.process_handle, "client.dll")
    except Exception as exc:
        print(f"cannot locate client.dll: {exc}")
        if esp_process:
            print("[*] Terminating ESP module...")
            esp_process.terminate()
            
        if music_process:
            print("[*] Terminating Music module...")
            music_process.terminate()
        return 1

    try:
        data = {"offsets": json.load(open(CACHE_FILE))["offsets"] if os.path.exists(CACHE_FILE) else None,
                "client": None}
        if data["offsets"] is None:
            with urllib.request.urlopen(DUMPER_URL + "offsets.json", timeout=20) as r:
                data["offsets"] = json.loads(r.read().decode("utf-8"))
            with urllib.request.urlopen(DUMPER_URL + "client_dll.json", timeout=20) as r:
                data["client"] = json.loads(r.read().decode("utf-8"))
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f)
        else:
            with urllib.request.urlopen(DUMPER_URL + "client_dll.json", timeout=20) as r:
                data["client"] = json.loads(r.read().decode("utf-8"))
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f)
        offsets = Offsets(data)
    except Exception as exc:
        print(f"cannot load offsets: {exc}")
        if esp_process:
            esp_process.terminate()
        return 1

    reader = Reader(pm)
    esp_reader = EspReader(reader, client_module.lpBaseOfDll, client_module.SizeOfImage, offsets)
    debug_print(f"\033[91mattached: client.dll @ {client_module.lpBaseOfDll:#x}, stride {esp_reader.stride:#x}\033[0m")

    notify_mgr = NotificationManager()
    
    bhop = SimpleBHop(reader, offsets)
    aimbot = Aimbot(reader, offsets, esp_reader)
    rcs = RCS(reader, offsets)
    triggerbot = TriggerBot(reader, offsets, esp_reader)

    if not glfw.init():
        if esp_process:
            esp_process.terminate()
        if music_process:
            music_process.terminate()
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
        if esp_process:
            esp_process.terminate()
        if music_process:
            music_process.terminate()
        return 1

    hwnd = glfw.get_win32_window(window)
    ex_style = (win32con.WS_EX_LAYERED | win32con.WS_EX_TRANSPARENT
                | win32con.WS_EX_NOACTIVATE | win32con.WS_EX_TOOLWINDOW)
    win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, ex_style)
    win32gui.SetLayeredWindowAttributes(hwnd, 0x000000, 0, win32con.LWA_COLORKEY)

    glfw.set_window_pos(window, x, y)
    glfw.show_window(window)
    win32gui.SetWindowPos(hwnd, win32con.HWND_TOPMOST, x, y, width, height,
                          win32con.SWP_NOACTIVATE | win32con.SWP_SHOWWINDOW)

    glfw.make_context_current(window)
    glfw.swap_interval(1)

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
    menu_open = False
    status = ""
    last_frame = time.perf_counter()
    fps = 0.0

    try:
        while not glfw.window_should_close(window):
            now = time.perf_counter()
            frame_time = now - last_frame
            last_frame = now
            if frame_time > 0.0:
                fps = 0.9 * fps + 0.1 * (1.0 / frame_time)

            glfw.poll_events()

            if keys.pressed(EXIT_VK):
                break

            if keys.pressed(MENU_VK):
                menu_open = not menu_open
                set_overlay_interactive(hwnd, menu_open)
                notify_mgr.notify(f"MENU {'ON' if menu_open else 'OFF'}", 'menu')

            if keys.pressed(BHOP_VK):
                bhop.toggle()
                notify_mgr.notify(f"BHOP {'ENABLED' if bhop.enabled else 'DISABLED'}", 'bhop')

            if keys.pressed(AIM_VK):
                aimbot.toggle()
                notify_mgr.notify(f"AIMBOT {'ENABLED' if aimbot.enabled else 'DISABLED'}", 'aimbot')

            if keys.pressed(RCS_VK):
                rcs.toggle()
                notify_mgr.notify(f"RCS {'ENABLED' if rcs.enabled else 'DISABLED'}", 'rcs')

            if keys.pressed(TRIGGER_VK):
                triggerbot.toggle()
                notify_mgr.notify(f"TRIGGERBOT {'ENABLED' if triggerbot.enabled else 'DISABLED'}", 'trigger')

            current = game_window_rect()
            if current and (current[2], current[3]) != (width, height):
                x, y, width, height = current
                glfw.set_window_size(window, width, height)
                glfw.set_window_pos(window, x, y)
                win32gui.SetWindowPos(hwnd, win32con.HWND_TOPMOST, x, y, width, height,
                                      win32con.SWP_NOACTIVATE | win32con.SWP_SHOWWINDOW)
            elif current:
                x, y = current[0], current[1]

            # Читаем память для aimbot/triggerbot (ESP рисуется в esp.py)
            matrix = esp_reader.view_matrix()
            local_team = esp_reader.local_team() if matrix else None
            local_origin = esp_reader.local_origin() if matrix else None
            players = esp_reader.players() if local_team is not None else []
            local_pawn_addr = esp_reader.local_pawn()

            if bhop.enabled:
                bhop.tick(local_pawn_addr)

            if aimbot.enabled and matrix is not None and local_team is not None:
                aimbot.tick(players, matrix, width, height, local_team)

            if rcs.enabled:
                rcs.tick(local_pawn_addr)

            if triggerbot.enabled and matrix is not None and local_team is not None:
                triggerbot.tick(local_pawn_addr, players, matrix, width, height, local_team)

            message = ("waiting for a match" if matrix is None or local_team is None
                       else f"in game: {len(players)} players")
            if message != status:
                status = message

            renderer.process_inputs()
            imgui.new_frame()
            
            # Overlay (только для меню и уведомлений, ESP рисуется в esp.py)
            imgui.set_next_window_position(0, 0)
            imgui.set_next_window_size(width, height)
            imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0.0, 0.0))
            with imgui.begin("##overlay",
                             flags=imgui.WINDOW_NO_TITLE_BAR | imgui.WINDOW_NO_RESIZE
                             | imgui.WINDOW_NO_SCROLLBAR | imgui.WINDOW_NO_COLLAPSE
                             | imgui.WINDOW_NO_BACKGROUND | imgui.WINDOW_NO_MOVE
                             | imgui.WINDOW_NO_SAVED_SETTINGS):
                pass  # ESP больше не рисуется здесь — это делает esp.py
            imgui.pop_style_var()
            
            # Меню
            draw_menu(aimbot, rcs, bhop, triggerbot, notify_mgr, menu_open, esp_process)
            
            # Уведомления
            if notify_mgr.notifications:
                imgui.set_next_window_position(0, 0)
                imgui.set_next_window_size(width, height)
                imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0.0, 0.0))
                with imgui.begin("##notifications",
                                 flags=imgui.WINDOW_NO_TITLE_BAR | imgui.WINDOW_NO_RESIZE
                                 | imgui.WINDOW_NO_SCROLLBAR | imgui.WINDOW_NO_COLLAPSE
                                 | imgui.WINDOW_NO_BACKGROUND | imgui.WINDOW_NO_MOVE
                                 | imgui.WINDOW_NO_SAVED_SETTINGS | imgui.WINDOW_NO_MOUSE_INPUTS):
                    dl = imgui.get_window_draw_list()
                    notify_mgr.update_and_draw(dl, width, height)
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
        if esp_process and esp_process.poll() is None:
            esp_process.terminate()
            try:
                esp_process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                esp_process.kill()

    return 0


if __name__ == "__main__":
    print_red_logo()
    sys.exit(main())