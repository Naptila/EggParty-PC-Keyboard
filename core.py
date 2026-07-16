from __future__ import annotations

import os
import re
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import msgpack
import zstandard

ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"
KEYMAP_FIELD = b"keyboard_key_overrides"
STORED_KEY_OFFSET = 1000

@dataclass(frozen=True)
class Action:
    action_id: int
    name: str
    label: str
    aliases: tuple[str, ...] = ()

ACTIONS = (
    Action(223, "forward", "前进", ("move_forward",)),
    Action(224, "backward", "后退", ("back", "move_backward")),
    Action(225, "move_left", "左移", ("left_move",)),
    Action(226, "move_right", "右移", ("right_move",)),
    Action(200, "roll", "滚动"),
    Action(201, "ultimate", "决战技", ("ultimate_skill",)),
    Action(203, "jump", "跳跃"),
    Action(204, "pickup", "举起/道具", ("item", "pick_up", "举起", "道具")),
    Action(206, "dive", "前扑", ("lunge",)),
    Action(202, "cancel_skill", "取消技能", ("cancel",)),
    Action(220, "teleport", "传送"),
    Action(210, "emote", "表情", ("emoji",)),
    Action(105, "reset_position", "重置位置", ("reset",)),
    Action(50, "exit", "退出", ("quit",)),
    Action(15, "chat", "聊天"),
)

ACTIONS_BY_ID = {action.action_id: action for action in ACTIONS}

DEFAULT_KEY_NAMES = {
    223: "W",
    224: "S",
    225: "A",
    226: "D",
    200: "SHIFT",
    201: "Q",
    203: "SPACE",
    204: "MOUSE1",
    206: "E",
    202: "MOUSE2",
    220: "C",
    210: "G",
    105: "Z",
    50: "ESC",
    15: "ENTER",
}

def normalize_action_name(value: str) -> str:
    return value.strip().lower().replace("-", "_").replace(" ", "_")

ACTIONS_BY_NAME: dict[str, Action] = {}
for _action in ACTIONS:
    for _name in (_action.name, _action.label, *_action.aliases):
        ACTIONS_BY_NAME[normalize_action_name(_name)] = _action

SPECIAL_VK_CODES = {
    "MOUSE1": 0x01,
    "MOUSE2": 0x02,
    "MOUSE3": 0x04,
    "MOUSE4": 0x05,
    "MOUSE5": 0x06,
    "BACKSPACE": 0x08,
    "TAB": 0x09,
    "CLEAR": 0x0C,
    "ENTER": 0x0D,
    "SHIFT": 0x10,
    "CTRL": 0x11,
    "ALT": 0x12,
    "PAUSE": 0x13,
    "CAPSLOCK": 0x14,
    "ESC": 0x1B,
    "SPACE": 0x20,
    "PAGEUP": 0x21,
    "PAGEDOWN": 0x22,
    "END": 0x23,
    "HOME": 0x24,
    "LEFT": 0x25,
    "UP": 0x26,
    "RIGHT": 0x27,
    "DOWN": 0x28,
    "PRINTSCREEN": 0x2C,
    "INSERT": 0x2D,
    "DELETE": 0x2E,
    "WIN": 0x5B,
    "MENU": 0x5D,
    "MULTIPLY": 0x6A,
    "ADD": 0x6B,
    "SUBTRACT": 0x6D,
    "DECIMAL": 0x6E,
    "DIVIDE": 0x6F,
    "NUMLOCK": 0x90,
    "SCROLLLOCK": 0x91,
    "LSHIFT": 0xA0,
    "RSHIFT": 0xA1,
    "LCTRL": 0xA2,
    "RCTRL": 0xA3,
    "LALT": 0xA4,
    "RALT": 0xA5,
    "SEMICOLON": 0xBA,
    "EQUALS": 0xBB,
    "COMMA": 0xBC,
    "MINUS": 0xBD,
    "PERIOD": 0xBE,
    "SLASH": 0xBF,
    "BACKTICK": 0xC0,
    "LBRACKET": 0xDB,
    "BACKSLASH": 0xDC,
    "RBRACKET": 0xDD,
    "QUOTE": 0xDE,
}

KEY_ALIASES = {
    "LBUTTON": "MOUSE1",
    "LMB": "MOUSE1",
    "LEFTMOUSE": "MOUSE1",
    "鼠标左键": "MOUSE1",
    "左键": "MOUSE1",
    "RBUTTON": "MOUSE2",
    "RMB": "MOUSE2",
    "RIGHTMOUSE": "MOUSE2",
    "鼠标右键": "MOUSE2",
    "右键": "MOUSE2",
    "MBUTTON": "MOUSE3",
    "MMB": "MOUSE3",
    "MIDDLEMOUSE": "MOUSE3",
    "鼠标中键": "MOUSE3",
    "中键": "MOUSE3",
    "XBUTTON1": "MOUSE4",
    "鼠标侧键1": "MOUSE4",
    "侧键1": "MOUSE4",
    "XBUTTON2": "MOUSE5",
    "鼠标侧键2": "MOUSE5",
    "侧键2": "MOUSE5",
    "RETURN": "ENTER",
    "CONTROL": "CTRL",
    "ESCAPE": "ESC",
    "CAPS": "CAPSLOCK",
    "PGUP": "PAGEUP",
    "PGDN": "PAGEDOWN",
    "DEL": "DELETE",
    "INS": "INSERT",
}

@dataclass
class SettingsFile:
    prefix: bytes
    values: dict[Any, Any]

def load_settings(path: Path) -> SettingsFile:
    raw = path.read_bytes()
    if len(raw) < 8 or raw[4:8] != ZSTD_MAGIC:
        raise ValueError(f"{path}: expected a four-byte header followed by Zstandard data")

    try:
        unpacked = zstandard.ZstdDecompressor().decompress(raw[4:])
        values = msgpack.unpackb(unpacked, raw=False, strict_map_key=False)
    except (zstandard.ZstdError, msgpack.UnpackException) as exc:
        raise ValueError(f"{path}: invalid compressed MessagePack data: {exc}") from exc

    if not isinstance(values, dict):
        raise ValueError(f"{path}: top-level MessagePack value is not a map")
    overrides = values.get(KEYMAP_FIELD, {})
    if not isinstance(overrides, dict):
        raise ValueError(f"{path}: {KEYMAP_FIELD.decode()} is not a map")
    if not all(isinstance(key, int) and isinstance(value, int) for key, value in overrides.items()):
        raise ValueError(f"{path}: keyboard override entries are not integer pairs")
    return SettingsFile(prefix=raw[:4], values=values)

def save_settings(source: Path, output: Path, settings: SettingsFile, force: bool) -> None:
    if source.resolve() == output.resolve():
        raise ValueError("input and output must differ; save to a new file")
    if output.exists() and not force:
        raise ValueError(f"{output}: already exists")
    if not output.parent.exists():
        raise ValueError(f"{output.parent}: output directory does not exist")

    packed = msgpack.packb(settings.values, use_bin_type=True)
    frame = zstandard.ZstdCompressor(
        level=3,
        write_checksum=False,
        write_content_size=True,
        write_dict_id=False,
    ).compress(packed)
    encoded = settings.prefix + frame

    descriptor, temp_name = tempfile.mkstemp(prefix=f".{output.name}.", dir=output.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp_name, stat.S_IMODE(source.stat().st_mode))
        os.replace(temp_name, output)
    except BaseException:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise

    verified = load_settings(output)
    if verified.prefix != settings.prefix or verified.values != settings.values:
        raise RuntimeError(f"{output}: verification failed after writing")

def parse_action(value: str) -> int:
    stripped = value.strip()
    if stripped.isdecimal():
        action_id = int(stripped)
        if 0 <= action_id <= 0xFFFF:
            return action_id
        raise ValueError(f"action ID out of range: {value!r}")
    action = ACTIONS_BY_NAME.get(normalize_action_name(stripped))
    if action is None:
        raise ValueError(f"unknown action {value!r}")
    return action.action_id

def parse_key(value: str) -> int:
    key = value.strip().upper().replace("-", "").replace("_", "")
    if key.startswith("STORED:"):
        stored = int(key.partition(":")[2], 0)
        if STORED_KEY_OFFSET <= stored <= STORED_KEY_OFFSET + 0xFF:
            return stored
        raise ValueError(f"stored key code out of range: {value!r}")
    if key.startswith("VK:"):
        vk = int(key.partition(":")[2], 0)
    elif re.fullmatch(r"F(?:[1-9]|1[0-9]|2[0-4])", key):
        vk = 0x70 + int(key[1:]) - 1
    elif re.fullmatch(r"NUMPAD[0-9]", key):
        vk = 0x60 + int(key[-1])
    elif len(key) == 1 and key in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
        vk = ord(key)
    else:
        key = KEY_ALIASES.get(key, key)
        if key not in SPECIAL_VK_CODES:
            raise ValueError(f"unsupported key {value!r}")
        vk = SPECIAL_VK_CODES[key]

    if not 0 <= vk <= 0xFF:
        raise ValueError(f"virtual-key code out of range: {vk}")
    return STORED_KEY_OFFSET + vk

def key_name(stored: int) -> str:
    vk = stored - STORED_KEY_OFFSET
    if ord("A") <= vk <= ord("Z") or ord("0") <= vk <= ord("9"):
        return chr(vk)
    if 0x70 <= vk <= 0x87:
        return f"F{vk - 0x70 + 1}"
    if 0x60 <= vk <= 0x69:
        return f"NUMPAD{vk - 0x60}"
    for name, code in SPECIAL_VK_CODES.items():
        if code == vk:
            return name
    return f"VK:{vk}" if 0 <= vk <= 0xFF else f"STORED:{stored}"

def get_overrides(settings: SettingsFile) -> dict[int, int]:
    return settings.values.setdefault(KEYMAP_FIELD, {})

def default_output_path(input_path: Path) -> Path:
    if input_path.name == "game_setting_file_new.db":
        return input_path.with_name("game_setting_file_custom.db")
    return input_path.with_name(f"{input_path.stem}_custom{input_path.suffix}")
