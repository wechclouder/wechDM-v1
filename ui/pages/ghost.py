"""Ghost Workspace: compact distraction-free mode settings."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.components import Card, make_button
from ui.pages.base import Page


class GhostPage(Page):
    key = "ghost"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Ghost Workspace", "Compact minimal mode — state is remembered")
        card = Card()
        form = QFormLayout(card)
        form.setContentsMargins(16, 16, 16, 16)
        self.compact_cb = QCheckBox("Compact sidebar (icon-only)")
        self.hide_secondary_cb = QCheckBox("Hide secondary panels")
        self.quick_label = QLabel("Quick jump:")
        quick_row = QWidget()
        qr = QHBoxLayout(quick_row)
        qr.setContentsMargins(0, 0, 0, 0)
        for key, label in (("dashboard", "Dashboard"), ("accounts", "Accounts"),
                           ("studio", "Studio"), ("tasks", "Tasks")):
            qr.addWidget(make_button(label, "Ghost", lambda _=False, k=key: self.ctx.bus.emit("navigate", k)))
        qr.addStretch(1)
        form.addRow(self.compact_cb)
        form.addRow(self.hide_secondary_cb)
        form.addRow(self.quick_label, quick_row)
        apply_btn = make_button("Apply", "Primary", self._apply)
        form.addRow(apply_btn)
        note = QLabel("Ghost mode keeps everything functional — it only reduces visual noise. No hidden monitoring.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#9A9DA6;")
        self.add_content(card, 0)
        self.add_content(note, 0)
        self.add_stretch_if_any()

    def add_stretch_if_any(self) -> None:
        self._root.addStretch(1)

    def _load_state(self) -> None:
        self.compact_cb.setChecked(bool(self.ctx.settings.get("ui.compact_mode", False)))
        self.hide_secondary_cb.setChecked(bool(self.ctx.settings.get("ghost.hide_secondary", True)))

    def _apply(self) -> None:
        self.ctx.settings.set("ui.compact_mode", self.compact_cb.isChecked())
        self.ctx.settings.set("ghost.hide_secondary", self.hide_secondary_cb.isChecked())
        self.ctx.settings.set("ghost.enabled", self.compact_cb.isChecked())
        self.ctx.bus.emit("ghost.changed", self.compact_cb.isChecked(), self.hide_secondary_cb.isChecked())
        self.ctx.notify("success", "Ghost mode updated", "Workspace layout saved")

    def refresh(self) -> None:
        self._load_state()
