"""Plugin System page."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.components import Badge, make_button
from ui.pages.base import Page


class PluginsPage(Page):
    key = "plugins"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Plugin System", "Local plugins from the /plugins folder, sandboxed API")
        self.header.add_action(make_button("Rescan", "Primary", self._scan))
        self.header.add_action(make_button("Create sample plugin", "Ghost", self._create_sample))
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self._show_info)
        self.add_content(self.list)
        self.log_label = QLabel("")
        self.log_label.setStyleSheet("color:#9A9DA6;")
        self._root.addWidget(self.log_label)
        self.refresh()

    def _scan(self) -> None:
        n = self.ctx.plugins.scan()
        self.ctx.plugins.load_enabled()
        if n:
            self.ctx.notify("success", "Scan complete", f"{n} new plugin(s)")
        self.refresh()

    def _create_sample(self) -> None:
        from core import paths

        sample = paths.plugins_dir() / "hello_plugin.py"
        if not sample.exists():
            sample.write_text(
                'PLUGIN_NAME = "hello_plugin"\n'
                'PLUGIN_VERSION = "1.0.0"\n'
                'PLUGIN_DESCRIPTION = "Greets the user on load (sample)."\n'
                'PLUGIN_MIN_VERSION = "0.0.1"\n\n\n'
                "def on_load(api):\n"
                '    api.notify("success", "Hello plugin", "Sample plugin loaded")\n'
                '    api.log_activity("system", "hello_plugin loaded")\n',
                encoding="utf-8",
            )
        self._scan()

    def _toggle(self, pid: int) -> None:
        for p in self.ctx.plugins.list():
            if p.id == pid:
                self.ctx.plugins.set_enabled(pid, not p.enabled)
        self.refresh()

    def _delete(self, pid: int) -> None:
        if QMessageBox.question(self, "Delete plugin", "Remove plugin file and registration?") == QMessageBox.StandardButton.Yes:
            self.ctx.plugins.delete(pid)
            self.refresh()

    def _show_info(self, item) -> None:
        pid = item.data(Qt.ItemDataRole.UserRole)
        for p in self.ctx.plugins.list():
            if p.id == pid:
                QMessageBox.information(
                    self, p.name,
                    f"Version: {p.version}\nCompatible: {p.compatible}\nPath: {p.module_path}\n"
                    f"Enabled: {p.enabled}\nLast error: {p.last_error or '—'}\n\n{p.description}",
                )

    def refresh(self) -> None:
        self.list.clear()
        errors = []
        for p in self.ctx.plugins.list():
            if p.last_error:
                errors.append(f"{p.name}: {p.last_error[:80]}")
            item = QListWidgetItem()
            w = QWidget()
            lay = QHBoxLayout(w)
            lay.setContentsMargins(6, 4, 10, 4)
            left = QVBoxLayout()
            left.setSpacing(1)
            name = QLabel(f"{p.name}  v{p.version}")
            name.setStyleSheet("font-weight:600;")
            desc = QLabel(p.description or "—")
            desc.setStyleSheet("color:#9A9DA6; font-size:11px;")
            left.addWidget(name)
            left.addWidget(desc)
            lay.addLayout(left, 1)
            toggle = QPushButton("Disable" if p.enabled else "Enable")
            toggle.clicked.connect(lambda _=False, i=p.id: self._toggle(i))
            lay.addWidget(toggle)
            lay.addWidget(Badge("OK" if p.compatible and not p.last_error else "Error"))
            self.list.addItem(item)
            self.list.setItemWidget(item, w)
            item.setData(Qt.ItemDataRole.UserRole, p.id)
        self.log_label.setText("Errors: " + ("; ".join(errors) if errors else "none"))
