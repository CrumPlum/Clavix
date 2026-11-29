import string

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QLineEdit, QVBoxLayout

_NAMES = {
    "Key_Escape": "esc",
    "Key_Tab": "tab",
    "Key_Backspace": "backspace",
    "Key_Return": "enter",
    "Key_Enter": "enter",
    "Key_Space": "space",
    "Key_Control": "leftcontrol",
    "Key_Shift": "leftshift",
    "Key_Alt": "leftalt",
    "Key_AltGr": "rightalt",
    "Key_Meta": "leftmeta",
    "Key_CapsLock": "capslock",
    "Key_NumLock": "numlock",
    "Key_ScrollLock": "scrolllock",
    "Key_Home": "home",
    "Key_End": "end",
    "Key_PageUp": "pageup",
    "Key_PageDown": "pagedown",
    "Key_Insert": "insert",
    "Key_Delete": "delete",
    "Key_Up": "up",
    "Key_Down": "down",
    "Key_Left": "left",
    "Key_Right": "right",
    "Key_Minus": "minus",
    "Key_Equal": "equal",
    "Key_BracketLeft": "leftbrace",
    "Key_BraceLeft": "leftbrace",
    "Key_BracketRight": "rightbrace",
    "Key_BraceRight": "rightbrace",
    "Key_Semicolon": "semicolon",
    "Key_Apostrophe": "apostrophe",
    "Key_Grave": "grave",
    "Key_Backslash": "backslash",
    "Key_Comma": "comma",
    "Key_Period": "dot",
    "Key_Slash": "slash",
    "Key_Exclam": "1",
    "Key_At": "2",
    "Key_NumberSign": "3",
    "Key_Dollar": "4",
    "Key_Percent": "5",
    "Key_AsciiCircum": "6",
    "Key_Ampersand": "7",
    "Key_Asterisk": "8",
    "Key_ParenLeft": "9",
    "Key_ParenRight": "0",
    "Key_Underscore": "minus",
    "Key_Plus": "equal",
    "Key_Colon": "semicolon",
    "Key_QuoteDbl": "apostrophe",
    "Key_AsciiTilde": "grave",
    "Key_Bar": "backslash",
    "Key_Less": "comma",
    "Key_Greater": "dot",
    "Key_Question": "slash",
    "Key_VolumeUp": "volumeup",
    "Key_VolumeDown": "volumedown",
    "Key_VolumeMute": "mute",
    "Key_BrightnessUp": "brightnessup",
    "Key_BrightnessDown": "brightnessdown",
    "Key_Power": "power",
    "Key_MediaPlay": "play",
    "Key_MediaStop": "stop",
    "Key_MediaNext": "next",
    "Key_MediaPrevious": "prev",
    "Key_KP_Add": "kpplus",
    "Key_KP_Subtract": "kpminus",
    "Key_KP_Multiply": "kpasterisk",
    "Key_KP_Divide": "kpslash",
    "Key_KP_Decimal": "kpdot",
    "Key_KP_Enter": "kpenter",
    "Key_KP_Equal": "kpequal",
}

_MODIFIERS = (
    (Qt.KeyboardModifier.ControlModifier, "C"),
    (Qt.KeyboardModifier.ShiftModifier, "S"),
    (Qt.KeyboardModifier.AltModifier, "A"),
    (Qt.KeyboardModifier.MetaModifier, "M"),
)

BASE_MAP = {}
for _attribute, _name in _NAMES.items():
    _key = getattr(Qt.Key, _attribute, None)
    if _key is not None:
        BASE_MAP[int(_key)] = _name
for _letter in string.ascii_lowercase:
    BASE_MAP[int(getattr(Qt.Key, "Key_" + _letter.upper()))] = _letter
for _digit in string.digits:
    BASE_MAP[int(getattr(Qt.Key, "Key_" + _digit))] = _digit
for _number in range(1, 25):
    _function_key = getattr(Qt.Key, f"Key_F{_number}", None)
    if _function_key is not None:
        BASE_MAP[int(_function_key)] = f"f{_number}"
for _digit in string.digits:
    _keypad_key = getattr(Qt.Key, f"Key_KP_{_digit}", None)
    if _keypad_key is not None:
        BASE_MAP[int(_keypad_key)] = f"kp{_digit}"

_MODIFIER_NAMES = {"leftcontrol", "rightcontrol", "leftshift", "rightshift", "leftalt", "rightalt", "leftmeta", "rightmeta"}


def event_to_keyd(event):
    base = BASE_MAP.get(int(event.key()))
    if base is None:
        return None
    prefixes = [name for flag, name in _MODIFIERS if event.modifiers() & flag]
    if base in _MODIFIER_NAMES:
        return base if not prefixes else None
    return "-".join(prefixes + [base])


class KeyCaptureDialog(QDialog):
    def __init__(self, parent=None, initial=""):
        super().__init__(parent)
        self.setWindowTitle("Clavix — захоплення клавіші")
        self.setModal(True)
        self._value = initial
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Натисніть клавішу або комбінацію. Escape — скасувати."))
        self.field = QLineEdit(initial)
        self.field.setReadOnly(True)
        self.field.setPlaceholderText("клавіша keyd")
        layout.addWidget(self.field)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def keyPressEvent(self, event):
        if isinstance(event, QKeyEvent) and event.key() == int(Qt.Key.Key_Escape):
            self.reject()
            return
        if isinstance(event, QKeyEvent) and event.key() in (int(Qt.Key.Key_Return), int(Qt.Key.Key_Enter)):
            if self._value:
                self.accept()
            return
        value = event_to_keyd(event)
        if value:
            self._value = value
            self.field.setText(value)

    def value(self):
        return self._value

    @classmethod
    def capture(cls, parent=None, initial=""):
        dialog = cls(parent, initial)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.value()
        return None
