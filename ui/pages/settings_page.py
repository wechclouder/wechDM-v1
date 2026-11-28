"""Settings page: central hub — API credentials, all modules, background."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core import config
from core import security
from ui.components import Card, make_button
from ui.pages.base import Page


class SettingsPage(Page):
    key = "settings"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Settings", "Основные параметры приложения")

        # ------------------------------------------------ modules grid
        modules_card = Card()
        mv = QVBoxLayout(modules_card)
        mv.setContentsMargins(12, 10, 12, 10)
        mv.addWidget(QLabel("Модули"))
        grid_holder = QWidget()
        grid = QGridLayout(grid_holder)
        grid.setSpacing(8)
        secondary = [(k, l) for k, l in config.ALL_SECTIONS
                     if k not in ("dashboard", "accounts", "chats", "contacts", "campaigns", "settings")]
        cols = 4
        for i, (key, label) in enumerate(secondary):
            btn = make_button(label, "Ghost", lambda _=False, k=key: self.ctx.bus.emit("navigate", k))
            btn.setMinimumHeight(30)
            grid.addWidget(btn, i // cols, i % cols)
        mv.addWidget(grid_holder)
        self.add_content(modules_card, 0)

        # ------------------------------------------------ background shortcut
        bg_card = Card()
        bv = QHBoxLayout(bg_card)
        bv.setContentsMargins(16, 14, 16, 14)
        left = QVBoxLayout()
        title = QLabel("Оформление")
        title.setObjectName("CardTitle")
        sub = QLabel("Своё фото или видео, затемнение, размытие, прозрачность панелей и темы")
        sub.setStyleSheet("color:#8B909A; font-size:12px;")
        left.addWidget(title)
        left.addWidget(sub)
        bv.addLayout(left, 1)
        bv.addWidget(make_button("Настроить фон", "Primary", lambda: self.ctx.bus.emit("navigate", "themes")))
        self.add_content(bg_card, 0)

        # ------------------------------------------------ API card
        api_card = Card()
        api_form = QFormLayout(api_card)
        api_form.setContentsMargins(16, 14, 16, 16)
        api_title = QLabel("Telegram API")
        api_title.setObjectName("CardTitle")
        api_form.addWidget(api_title)
        api_help = QLabel("Получите API ID и API Hash на my.telegram.org → API development tools")
        api_help.setWordWrap(True)
        api_help.setObjectName("PageSubtitle")
        api_form.addWidget(api_help)
        self.api_id_edit = QLineEdit(str(self.ctx.settings.get("telegram.api_id", 0) or ""))
        self.api_id_edit.setPlaceholderText("например, 1234567")
        self.api_id_edit.setObjectName("TelegramApiId")
        api_hash_enc = self.ctx.settings.get("telegram.api_hash_enc", "")
        try:
            api_hash = security.decrypt_str(api_hash_enc) if api_hash_enc else ""
        except Exception:
            api_hash = ""
        self.api_hash_edit = QLineEdit(api_hash)
        self.api_hash_edit.setObjectName("TelegramApiHash")
        self.api_hash_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_hash_edit.setPlaceholderText("вставьте App api_hash")
        api_form.addRow("API ID", self.api_id_edit)
        api_form.addRow("API hash", self.api_hash_edit)
        save_api = make_button("Сохранить Telegram API", "Primary", self._save_api)
        save_api.setObjectName("SaveTelegramApi")
        api_form.addRow(save_api)
        note = QLabel("API Hash хранится зашифрованным на этом компьютере.")
        note.setObjectName("MutedCaption")
        api_form.addRow(note)
        self.add_content(api_card, 0)
        # API is the primary setup task: keep it directly beneath the page
        # heading, before the module directory and other settings.
        self._root.removeWidget(api_card)
        self._root.insertWidget(1, api_card, 0)

        # ------------------------------------------------ about
        about_card = Card()
        av = QVBoxLayout(about_card)
        av.setContentsMargins(16, 14, 16, 14)
        av.addWidget(QLabel(f"{config.APP_NAME} v{config.APP_VERSION}"))
        about = QLabel(
            "Telegram Desktop Management Toolkit\n"
            "Python + PySide6 + Telethon + SQLAlchemy\n"
            "Consent-safe campaigns, encrypted secrets, local-first storage."
        )
        about.setStyleSheet("color:#8B909A;")
        av.addWidget(about)
        self.add_content(about_card, 0)
        self._root.addStretch(1)

    def _save_api(self) -> None:
        try:
            api_id = int(self.api_id_edit.text() or 0)
        except ValueError:
            QMessageBox.warning(self, "wech DM", "API ID must be a number.")
            return
        self.ctx.settings.set("telegram.api_id", api_id)
        api_hash = self.api_hash_edit.text().strip()
        if not api_hash:
            QMessageBox.warning(self, "Telegram API", "Введите API Hash из my.telegram.org.")
            return
        self.ctx.settings.set("telegram.api_hash_enc", security.encrypt_str(api_hash))
        self.ctx.log_activity("settings", "Telegram API credentials updated")
        self.ctx.notify("success", "Telegram API сохранён", "API Hash зашифрован и сохранён")
