import difflib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

APP_NAME = "clavix"
CONFIG_DIR = Path.home() / ".config" / APP_NAME
PROFILE_PATH = CONFIG_DIR / "profile.json"
STAGED_PATH = CONFIG_DIR / "staged.conf"
KEYD_CONFIG = Path("/etc/keyd/default.conf")
BUNDLED_PROFILE = Path(__file__).resolve().parent / "default_profile.json"
INSERT_HELPER = "/usr/local/bin/keyd-insert-text"
SYSTEM_ACTIONS = {
    "mute",
    "micmute",
    "volumeup",
    "volumedown",
    "brightnessup",
    "brightnessdown",
    "kbdillumup",
    "kbdillumdown",
    "f13",
    "f14",
    "f15",
}
MODIFIER_PREFIXES = {"C", "S", "M", "A"}
EMAIL_DESCRIPTION = "Вставляє email: sviraka@gmail.com"
DATE_DESCRIPTION = "Вставляє дату/час: YYYY.MM.DD HH:MM"


def describe_insert(args):
    value = str(args).strip()
    if value == "email":
        return EMAIL_DESCRIPTION
    if value == "date":
        return DATE_DESCRIPTION
    try:
        text = "".join(chr(int(part, 16)) for part in value.split())
    except (ValueError, OverflowError):
        return f"Вставляє: {value}"
    return f"Вставляє «{text}»"


def refresh_descriptions(profile):
    for bindings in profile.get("layers", {}).values():
        for binding in bindings:
            if binding.get("type") == "insert-text":
                binding["description"] = describe_insert(binding.get("args", ""))
    return profile


def load_profile(path=None):
    target = Path(path) if path else PROFILE_PATH
    if target.exists():
        with target.open(encoding="utf-8") as handle:
            return json.load(handle)
    if KEYD_CONFIG.exists():
        try:
            return import_config(KEYD_CONFIG.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    if BUNDLED_PROFILE.exists():
        with BUNDLED_PROFILE.open(encoding="utf-8") as handle:
            return json.load(handle)
    return {"version": 1, "show_welcome": True, "ids": ["*"], "layers": {"main": []}, "links": []}


def save_profile(profile, path=None):
    target = Path(path) if path else PROFILE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        json.dump(profile, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def import_config(text):
    profile = {"version": 1, "show_welcome": True, "ids": [], "layers": {}, "links": []}
    section = None
    pending = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            pending.append(line.lstrip("#").strip())
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            if section == "ids":
                continue
            profile["layers"].setdefault(section, [])
            pending = []
            continue
        if section == "ids":
            profile["ids"].append(line)
            pending = []
            continue
        if section and "=" in line:
            key, value = (part.strip() for part in line.split("=", 1))
            kind, args = classify_action(value)
            profile["layers"].setdefault(section, []).append(
                {
                    "key": key,
                    "type": kind,
                    "args": args,
                    "description": " ".join(pending),
                }
            )
            pending = []
    return refresh_descriptions(profile)


def classify_action(value):
    value = value.strip()
    for kind in ("layer", "macro", "command"):
        if value.startswith(kind + "(") and value.endswith(")"):
            inner = value[len(kind) + 1 : -1]
            if kind == "command" and inner.startswith(INSERT_HELPER + " "):
                return "insert-text", inner[len(INSERT_HELPER) + 1 :]
            return kind, inner
    if value in SYSTEM_ACTIONS:
        return "system", value
    return "key", value


def binding_value(binding):
    kind = binding.get("type", "key")
    args = str(binding.get("args", "")).strip()
    if kind in ("layer", "macro", "command"):
        return f"{kind}({args})"
    if kind == "insert-text":
        return f"command({INSERT_HELPER} {args})".rstrip()
    return args


def render_config(profile):
    lines = ["[ids]"]
    lines.extend(profile.get("ids", []))
    for layer, bindings in profile.get("layers", {}).items():
        lines.append("")
        lines.append(f"[{layer}]")
        for binding in bindings:
            lines.append(f"{binding['key']} = {binding_value(binding)}")
    return "\n".join(lines) + "\n"


def write_staged(profile, path=None):
    target = Path(path) if path else STAGED_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_config(profile), encoding="utf-8")
    return target


def keyd_keys():
    try:
        result = subprocess.run(["keyd", "list-keys"], capture_output=True, text=True, check=True)
        return {line.strip() for line in result.stdout.splitlines() if line.strip()}
    except (OSError, subprocess.CalledProcessError):
        return set()


def run_keyd_check(path):
    try:
        result = subprocess.run(["keyd", "check", str(path)], capture_output=True, text=True)
    except OSError as error:
        return [f"keyd check не запустився: {error}"]
    if result.returncode != 0:
        return [(result.stderr or result.stdout).strip() or "keyd check повернув помилку"]
    return []


def validate_profile(profile, check_path=None):
    errors = []
    names = keyd_keys()
    seen_layers = set(profile.get("layers", {}))
    for layer, bindings in profile.get("layers", {}).items():
        used = set()
        for binding in bindings:
            key = str(binding.get("key", "")).strip()
            args = str(binding.get("args", "")).strip()
            kind = binding.get("type", "key")
            if not key:
                errors.append(f"[{layer}] порожня клавіша")
                continue
            if not args:
                errors.append(f"[{layer}] {key}: порожня дія")
            if key.lower() in ("esc", "escape"):
                errors.append(f"[{layer}] {key}: Escape залишено зарезервованим")
            if key in used:
                errors.append(f"[{layer}] дубль клавіші: {key}")
            used.add(key)
            parts = key.split("-")
            if len(parts) > 1 and all(part in MODIFIER_PREFIXES for part in parts[:-1]):
                base = parts[-1]
            else:
                base = key
            if names and base not in names:
                errors.append(f"[{layer}] невідома назва клавіші: {key}")
            if kind == "layer" and args not in seen_layers:
                errors.append(f"[{layer}] {key}: шар {args} не існує")
            if kind == "command":
                binary = args.split()[0] if args else ""
                if binary and not (os.path.exists(binary) or shutil.which(binary)):
                    errors.append(f"[{layer}] {key}: немає виконувача {binary}")
            if kind == "insert-text" and not (os.path.exists(INSERT_HELPER) or shutil.which(INSERT_HELPER)):
                errors.append(f"[{layer}] {key}: немає виконувача {INSERT_HELPER}")
    entered = set()
    for bindings in profile.get("layers", {}).values():
        for binding in bindings:
            if binding.get("type") == "layer":
                entered.add(binding.get("args"))
    for layer, bindings in profile.get("layers", {}).items():
        parts = layer.split("+")
        implicit = all(part in ("control", "shift", "alt", "meta") for part in parts)
        if not implicit and layer != "main" and bindings and layer not in entered:
            errors.append(f"[{layer}] є біндинги, але немає ключа входу layer({layer})")
    for entry in profile.get("ids", []):
        if entry and not entry.startswith(("*", "-", "0x")) and not re.fullmatch(r"[0-9a-fA-F:]+", entry):
            errors.append(f"[ids] підозрілий запис: {entry}")
    if check_path is not None:
        errors.extend(run_keyd_check(check_path))
    return errors


def current_config_text():
    try:
        return KEYD_CONFIG.read_text(encoding="utf-8")
    except OSError:
        return ""


def unified_diff(before, after):
    return "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True),
            after.splitlines(keepends=True),
            fromfile=str(KEYD_CONFIG),
            tofile="Clavix (staged)",
        )
    )
