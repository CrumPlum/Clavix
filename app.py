import os
import subprocess
import sys

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QToolBar,
    QVBoxLayout,
)

import core
import keyd_keys

APPLY_BIN = "/usr/local/libexec/clavix-apply"
ACTION_TYPES = ["key", "macro", "command", "insert-text", "layer", "system"]


class WelcomeDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Clavix — перший запуск")
        self.setMinimumWidth(460)
        self.choice = "editor"
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Clavix керує розкладкою клавіш keyd. Оберіть стартові налаштування."))
        defaults = QPushButton("Почати з дефолтів")
        editor = QPushButton("Відкрити редактор")
        links = QPushButton("Посилання")
        self.repeat = QCheckBox("Не показувати це вікно знову")
        defaults.clicked.connect(lambda: self._finish("defaults"))
        editor.clicked.connect(lambda: self._finish("editor"))
        links.clicked.connect(lambda: self._finish("links"))
        layout.addWidget(defaults)
        layout.addWidget(editor)
        layout.addWidget(links)
        layout.addWidget(self.repeat)

    def _finish(self, choice):
        self.choice = choice
        self.accept()


class BindingDialog(QDialog):
    def __init__(self, parent=None, binding=None, layers=None):
        super().__init__(parent)
        self.setWindowTitle("Clavix — правила")
        source = binding or {"key": "", "type": "key", "args": "", "description": ""}
        self.key = QLineEdit(source["key"])
        capture = QPushButton("Натисніть...")
        capture.clicked.connect(self._capture)
        key_row = QHBoxLayout()
        key_row.addWidget(self.key)
        key_row.addWidget(capture)
        self.kind = QComboBox()
        self.kind.addItems(ACTION_TYPES)
        self.kind.setCurrentText(source["type"])
        self.kind.currentTextChanged.connect(self._sync_args)
        self._layers = list(layers or [])
        self.args = QComboBox()
        self.args.setEditable(True)
        self.args.setCurrentText(source["args"])
        self.description = QLineEdit(source["description"])
        self._sync_args()
        form = QFormLayout(self)
        form.addRow("Клавіша", key_row)
        form.addRow("Тип дії", self.kind)
        form.addRow("Значення", self.args)
        form.addRow("Опис", self.description)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _capture(self):
        value = keyd_keys.KeyCaptureDialog.capture(self, self.key.text())
        if value is not None:
            self.key.setText(value)

    def _sync_args(self):
        kind = self.kind.currentText()
        current = self.args.currentText()
        self.args.clear()
        if kind == "layer":
            self.args.addItems(list(self._layers or []))
        elif kind == "system":
            self.args.addItems(sorted(core.SYSTEM_ACTIONS))
        self.args.setCurrentText(current)

    def result_binding(self):
        return {
            "key": self.key.text().strip(),
            "type": self.kind.currentText(),
            "args": self.args.currentText().strip(),
            "description": self.description.text().strip(),
        }


class TextDialog(QDialog):
    def __init__(self, parent=None, title="", text="", read_only=False):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(720, 460)
        layout = QVBoxLayout(self)
        self.field = QTextEdit(text)
        self.field.setReadOnly(read_only)
        layout.addWidget(self.field)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def text(self):
        return self.field.toPlainText()


class LinksDialog(QDialog):
    def __init__(self, parent=None, links=None):
        super().__init__(parent)
        self.setWindowTitle("Clavix — посилання")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Посилання задаються в профілі: links у ~/.config/clavix/profile.json"))
        for entry in links or []:
            title = entry.get("title", entry.get("url", ""))
            button = QPushButton(title)
            button.clicked.connect(lambda checked=False, url=entry.get("url", ""): self._open(url))
            layout.addWidget(button)
        if not links:
            layout.addWidget(QLabel("Поки порожньо — додайте URL пізніше, код змінювати не знадобиться."))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _open(self, url):
        target = QUrl(url)
        if not target.isValid() or target.scheme() not in ("http", "https"):
            QMessageBox.warning(self, "Clavix", "Некоректне посилання")
            return
        QDesktopServices.openUrl(target)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Clavix")
        self.resize(980, 640)
        self.profile = core.load_profile()
        self.tabs = QTabWidget()
        self.tables = {}
        self._build_toolbar()
        self.setCentralWidget(self.tabs)
        self.statusBar().showMessage("keyd: " + self._daemon_state())
        self._rebuild()
        if self.profile.get("show_welcome", True):
            self._welcome()

    def _build_toolbar(self):
        edit_bar = QToolBar("Редагування", self)
        self.addToolBar(edit_bar)
        edit_actions = [
            ("Додати", self._add_binding),
            ("Редагувати", self._edit_binding),
            ("Видалити", self._delete_binding),
            ("Дублювати", self._duplicate_binding),
            ("Новий шар", self._add_layer),
            ("Перейменувати шар", self._rename_layer),
            ("Видалити шар", self._delete_layer),
            ("IDs", self._edit_ids),
            ("Посилання", self._links),
        ]
        self._fill_toolbar(edit_bar, edit_actions)
        self.addToolBarBreak()
        actions_bar = QToolBar("Дії", self)
        self.addToolBar(actions_bar)
        actions = [
            ("Перевірити", self._check),
            ("Diff", self._diff),
            ("Застосувати", self._apply),
            ("Відкатити", self._rollback),
            ("Перезапуск keyd", self._restart_keyd),
            ("Оригінал", self._restore_original),
        ]
        self._fill_toolbar(actions_bar, actions)

    def _fill_toolbar(self, toolbar, actions):
        for title, callback in actions:
            action = toolbar.addAction(title)
            action.setToolTip(title)
            action.triggered.connect(lambda checked=False, cb=callback: cb())

    def _rebuild(self):
        current = self.tabs.tabText(self.tabs.currentIndex()) if self.tabs.count() else None
        self.tabs.clear()
        self.tables.clear()
        for layer, bindings in self.profile.get("layers", {}).items():
            table = QTableWidget(len(bindings), 4)
            table.setHorizontalHeaderLabels(["Клавіша", "Тип", "Значення", "Опис"])
            table.verticalHeader().setVisible(False)
            table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            table.doubleClicked.connect(lambda index: self._edit_binding())
            for row, binding in enumerate(bindings):
                self._fill_row(table, row, binding)
            table.horizontalHeader().setStretchLastSection(True)
            table.resizeColumnsToContents()
            self.tabs.addTab(table, layer)
            self.tables[layer] = table
        if current in self.tables:
            self.tabs.setCurrentWidget(self.tables[current])

    def _fill_row(self, table, row, binding):
        values = [
            binding.get("key", ""),
            binding.get("type", ""),
            core.binding_value(binding),
            binding.get("description", ""),
        ]
        for column, value in enumerate(values):
            table.setItem(row, column, QTableWidgetItem(value))

    def _layer(self):
        return self.tabs.tabText(self.tabs.currentIndex())

    def _row(self):
        table = self.tabs.currentWidget()
        if table is None:
            return -1
        rows = table.selectionModel().selectedRows()
        return rows[0].row() if rows else (table.currentRow() if table.currentRow() >= 0 else -1)

    def _binding_dialog(self, binding=None):
        dialog = BindingDialog(self, binding, list(self.profile.get("layers", {})))
        dialog._layers = list(self.profile.get("layers", {}))
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.result_binding()
        return None

    def _save(self):
        core.refresh_descriptions(self.profile)
        core.save_profile(self.profile)
        self.statusBar().showMessage("Збережено " + str(core.PROFILE_PATH), 4000)

    def _daemon_state(self):
        try:
            result = subprocess.run(["systemctl", "is-active", "keyd"], capture_output=True, text=True, timeout=5)
            return result.stdout.strip() or "невідомо"
        except (OSError, subprocess.TimeoutExpired):
            return "невідомо"

    def _add_binding(self):
        binding = self._binding_dialog()
        if binding:
            self.profile["layers"].setdefault(self._layer(), []).append(binding)
            self._save()
            self._rebuild()

    def _edit_binding(self):
        layer = self._layer()
        row = self._row()
        bindings = self.profile["layers"].get(layer, [])
        if row < 0 or row >= len(bindings):
            return
        binding = self._binding_dialog(bindings[row])
        if binding:
            bindings[row] = binding
            self._save()
            self._rebuild()

    def _delete_binding(self):
        layer = self._layer()
        row = self._row()
        bindings = self.profile["layers"].get(layer, [])
        if row < 0 or row >= len(bindings):
            return
        binding = bindings[row]
        if binding.get("type") == "layer":
            answer = QMessageBox.question(
                self,
                "Clavix",
                f"Це ключ входу в шар {binding.get('args')}. Видалити його?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        del bindings[row]
        self._save()
        self._rebuild()

    def _duplicate_binding(self):
        layer = self._layer()
        row = self._row()
        bindings = self.profile["layers"].get(layer, [])
        if row < 0 or row >= len(bindings):
            return
        bindings.insert(row + 1, dict(bindings[row]))
        self._save()
        self._rebuild()

    def _add_layer(self):
        name, ok = QInputDialog.getText(self, "Clavix", "Назва шара (наприклад, apps):")
        if ok and name.strip():
            name = name.strip()
            if name in self.profile["layers"]:
                QMessageBox.warning(self, "Clavix", "Такий шар уже є")
                return
            self.profile["layers"][name] = []
            self._save()
            self._rebuild()

    def _rename_layer(self):
        old = self._layer()
        name, ok = QInputDialog.getText(self, "Clavix", "Нова назва шара:", text=old)
        if not ok or not name.strip() or name.strip() == old:
            return
        new = name.strip()
        if new in self.profile["layers"]:
            QMessageBox.warning(self, "Clavix", "Такий шар уже є")
            return
        renamed = {}
        for layer, bindings in self.profile["layers"].items():
            renamed[new if layer == old else layer] = bindings
        for bindings in renamed.values():
            for binding in bindings:
                if binding.get("type") == "layer" and binding.get("args") == old:
                    binding["args"] = new
        self.profile["layers"] = renamed
        self._save()
        self._rebuild()

    def _delete_layer(self):
        layer = self._layer()
        if len(self.profile["layers"]) <= 1:
            QMessageBox.warning(self, "Clavix", "Останній шар видаляти не можна")
            return
        answer = QMessageBox.question(self, "Clavix", f"Видалити шар {layer}?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        del self.profile["layers"][layer]
        for bindings in self.profile["layers"].values():
            for binding in bindings:
                if binding.get("type") == "layer" and binding.get("args") == layer:
                    binding["type"] = "key"
                    binding["args"] = "noop"
        self._save()
        self._rebuild()

    def _edit_ids(self):
        dialog = TextDialog(self, "Clavix — IDs клавіатур", "\n".join(self.profile.get("ids", [])))
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.profile["ids"] = [line.strip() for line in dialog.text().splitlines() if line.strip()]
            self._save()

    def _stage(self):
        core.write_staged(self.profile)
        return core.STAGED_PATH

    def _check(self, quiet=False):
        errors = core.validate_profile(self.profile, self._stage())
        if errors:
            QMessageBox.warning(self, "Clavix — помилки", "\n".join(errors))
            return False
        if not quiet:
            self.statusBar().showMessage("Перевірка пройдена", 5000)
        return True

    def _diff(self):
        self._stage()
        text = core.unified_diff(core.current_config_text(), core.STAGED_PATH.read_text(encoding="utf-8"))
        TextDialog(self, "Clavix — зміни", text or "Змін немає", read_only=True).exec()

    def _privileged(self, argument=None):
        command = ["pkexec", APPLY_BIN]
        if argument:
            command.append(argument)
        command.append("--uid")
        command.append(str(os.getuid()))
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as error:
            QMessageBox.critical(self, "Clavix", f"Не вдалося запустити pkexec: {error}")
            return None
        message = (result.stdout + result.stderr).strip()
        if result.returncode != 0:
            QMessageBox.critical(self, "Clavix", message or f"Помилка, код {result.returncode}")
            return None
        return message

    def _apply(self):
        if not self._check(quiet=True):
            return
        message = self._privileged()
        if message is not None:
            QMessageBox.information(self, "Clavix", message or "Конфігурацію застосовано")
            self.statusBar().showMessage("keyd: " + self._daemon_state(), 5000)

    def _rollback(self):
        message = self._privileged("--rollback")
        if message is not None:
            QMessageBox.information(self, "Clavix", message or "Відкат виконано")
            self.statusBar().showMessage("keyd: " + self._daemon_state(), 5000)

    def _restart_keyd(self):
        message = self._privileged("--restart")
        if message is not None:
            QMessageBox.information(self, "Clavix", message or "keyd перезапущено")
            self.statusBar().showMessage("keyd: " + self._daemon_state(), 5000)

    def _restore_original(self):
        message = self._privileged("--restore-original")
        if message is not None:
            QMessageBox.information(self, "Clavix", message or "Оригінал відновлено")

    def _links(self):
        LinksDialog(self, self.profile.get("links", [])).exec()

    def _welcome(self):
        dialog = WelcomeDialog(self)
        dialog.exec()
        if dialog.repeat.isChecked():
            self.profile["show_welcome"] = False
            self._save()
        if dialog.choice == "defaults":
            self.profile = core.load_profile(str(core.BUNDLED_PROFILE))
            self.profile["show_welcome"] = not dialog.repeat.isChecked()
            self._save()
            self._rebuild()
        elif dialog.choice == "links":
            self._links()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Clavix")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
