"""Main window: sidebar + stacked pages + background layer + palette + toasts."""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core import config
from core.logging import get_logger
from ui.components.background import BackgroundLayer
from ui.components.header import AppHeader
from ui.components.sidebar import Sidebar
from ui.palette import CommandPalette
from ui.pages.activity import ActivityPage
from ui.pages.accounts import AccountsPage
from ui.pages.analytics import AnalyticsPage
from ui.pages.base import Page
from ui.pages.campaigns import CampaignsPage
from ui.pages.chats import ChatsPage
from ui.pages.contacts import ContactsPage
from ui.pages.core import CorePage
from ui.pages.dashboard import DashboardPage
from ui.pages.ghost import GhostPage
from ui.pages.invitations import InvitationsPage
from ui.pages.notifications import NotificationsPage, ToastHost
from ui.pages.plugins import PluginsPage
from ui.pages.privacy import PrivacyPage
from ui.pages.settings_page import SettingsPage
from ui.pages.studio import StudioPage
from ui.pages.tasks import TasksPage
from ui.pages.themes import ThemesPage
from ui.pages.vault import VaultPage
from ui.styles import build_qss

log = get_logger("main_window")


class MainWindow(QMainWindow):
    def __init__(self, ctx) -> None:
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(config.APP_NAME)
        self.resize(1080, 680)
        self.setMinimumSize(820, 540)

        central = QWidget()
        central.setObjectName("Root")
        self.setCentralWidget(central)

        # background lives under everything (StackAll keeps both visible)
        from PySide6.QtWidgets import QStackedLayout

        self.background = BackgroundLayer()
        body = QWidget()
        self._body = body
        body.setObjectName("AppShell")
        body.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        body.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        body.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        body_lay = QVBoxLayout(body)
        body_lay.setContentsMargins(0, 0, 0, 0)
        body_lay.setSpacing(0)

        central_lay = QStackedLayout(central)
        central_lay.setStackingMode(QStackedLayout.StackingMode.StackAll)
        central_lay.setContentsMargins(0, 0, 0, 0)
        central_lay.addWidget(self.background)   # bottom layer
        central_lay.addWidget(body)              # UI layer
        # In StackAll the current widget is raised above the others. The
        # background was inserted first, so explicitly raise the UI layer;
        # otherwise the photo covers every control and the window looks like
        # nothing but the selected image.
        central_lay.setCurrentWidget(body)
        self.background.lower()
        body.raise_()

        self.header = AppHeader(ctx)
        self.header.palette_requested.connect(self._open_palette)
        self.header.navigation_requested.connect(self.navigate)
        body_lay.addWidget(self.header, 0)

        content_row = QWidget()
        content_row.setObjectName("ContentShell")
        content_row.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        content_row.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        content_row.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        row_lay = QHBoxLayout(content_row)
        row_lay.setContentsMargins(0, 0, 0, 0)
        row_lay.setSpacing(0)

        self.sidebar = Sidebar()
        self.sidebar.navigated.connect(self.navigate)
        row_lay.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        self.stack.setObjectName("PageStack")
        self.stack.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.stack.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        row_lay.addWidget(self.stack, 1)
        body_lay.addWidget(content_row, 1)

        # pages
        self.pages: dict[str, Page] = {}
        page_classes = [
            DashboardPage, AccountsPage, ChatsPage, ContactsPage, StudioPage,
            CampaignsPage, ContactsPage, InvitationsPage, TasksPage, AnalyticsPage,
            ActivityPage, NotificationsPage, GhostPage, ThemesPage, CorePage,
            PrivacyPage, VaultPage, PluginsPage, SettingsPage,
        ]
        # audience manager reuses contacts view
        self._page_keys = [k for k, _l in config.ALL_SECTIONS]
        constructed: list[Page] = []
        audience_page = None
        for key in self._page_keys:
            if key == "audience":
                from ui.pages.audience import AudiencePage

                page = AudiencePage(ctx)
                audience_page = page
            else:
                cls = {
                    "dashboard": DashboardPage, "accounts": AccountsPage, "chats": ChatsPage,
                    "contacts": ContactsPage, "studio": StudioPage, "campaigns": CampaignsPage,
                    "invitations": InvitationsPage, "tasks": TasksPage, "analytics": AnalyticsPage,
                    "activity": ActivityPage, "notifications": NotificationsPage,
                    "ghost": GhostPage, "themes": ThemesPage, "core": CorePage,
                    "privacy": PrivacyPage, "vault": VaultPage, "plugins": PluginsPage,
                    "settings": SettingsPage,
                }[key]
                page = cls(ctx)
            self.pages[key] = page
            self.stack.addWidget(page)
            constructed.append(page)

        # palette & shortcuts
        self.palette = CommandPalette(ctx, self)
        self.palette.navigated.connect(self._palette_navigate)
        QShortcut(QKeySequence("Ctrl+K"), self, self._open_palette)
        for i in range(1, 10):
            QShortcut(QKeySequence(f"Ctrl+{i}"), self,
                      lambda idx=i: self.navigate(self._page_keys[idx - 1]))
        QShortcut(QKeySequence("Ctrl+L"), self, self._lock)

        # toasts
        self.toast_host = ToastHost(self)

        # theme plumbing
        self.ctx.bus.subscribe("theme.preview", self._preview_theme)
        self.ctx.bus.subscribe("theme.applied", self._apply_theme)
        self.ctx.bus.subscribe("theme.changed", self._reload_theme)
        self.ctx.bus.subscribe("ghost.changed", self._on_ghost)
        self.ctx.bus.subscribe("navigate", self.navigate)
        self.ctx.bus.subscribe("privacy.mask_changed", lambda *_: self.refresh_page())

        self._apply_theme_from_settings()
        self._ensure_ui_above_background()
        self._refresh_sidebar_account()

        # idle refresh timer
        self._timer = QTimer(self)
        self._timer.setInterval(30000)
        self._timer.timeout.connect(self._refresh_if_active)
        # Do not periodically rebuild list widgets while the app is in the
        # background; refresh when returning to the foreground instead.
        self._timer.setSingleShot(True)
        self._timer.start()

        self._lock_timer = QTimer(self)
        self._lock_timer.setInterval(30000)
        self._lock_timer.timeout.connect(self._check_auto_lock)
        self._lock_timer.start()
        self._last_activity = 0
        self.installEventFilter(self)

        # start page
        start = self.ctx.settings.get("ui.section", "dashboard")
        self.navigate(start if start in self.pages else "dashboard", save=False)
        self.ctx.plugins.load_enabled()

    # ------------------------------------------------------------- theming
    def _apply_theme_from_settings(self) -> None:
        _theme, data = self.ctx.themes.active()
        self._set_qss(data)
        self.background.set_config(data)
        self._ensure_ui_above_background()

    def _ensure_ui_above_background(self) -> None:
        """Keep the transparent app shell above the visual-only wallpaper."""
        if hasattr(self, "_body"):
            self.background.lower()
            self._body.raise_()

    def _set_qss(self, data: dict) -> None:
        app = QApplication.instance()
        app.setStyleSheet(build_qss(data))

    def _preview_theme(self, draft: dict) -> None:
        self._set_qss(draft)
        self.background.set_config(draft)
        self._ensure_ui_above_background()

    def _apply_theme(self, draft: dict) -> None:
        self._set_qss(draft)
        self.background.set_config(draft)
        self._ensure_ui_above_background()
        self.refresh_page()

    def _reload_theme(self) -> None:
        self._apply_theme_from_settings()
        self.refresh_page()

    # ------------------------------------------------------------- nav
    def navigate(self, key: str, save: bool = True) -> None:
        if hasattr(self, "_timer"):
            self._timer.stop()
        self._timer.stop()
        if key.endswith(":add") or key.endswith(":new") or ":" in key:
            base = key.split(":")[0]
            action = key.split(":", 1)[1] if ":" in key else ""
        else:
            base, action = key, ""
        if base not in self.pages:
            return
        self.stack.setCurrentWidget(self.pages[base])
        self.sidebar.set_active(base)
        self.header.set_section(base)
        if save:
            self.ctx.settings.set("ui.section", base)
        if action:
            self._palette_action(base, action)
        else:
            self.pages[base].refresh()
        if hasattr(self, "_timer"):
            self._timer.start()
        self._timer.start()

    def _palette_action(self, page_key: str, action: str) -> None:
        page = self.pages.get(page_key)
        if page is None:
            return
        if action == "add" and hasattr(page, "_add_account"):
            page._add_account()
        elif action == "new" and hasattr(page, "_new"):
            page._new()
        elif action == "backup" and page_key == "core":
            page._backup()
        elif action == "toggle" and page_key == "ghost":
            page._apply()
        elif action.startswith("focus:"):
            page.refresh()

    def _palette_navigate(self, key: str) -> None:
        self.navigate(key)

    def _open_palette(self) -> None:
        self.palette._rebuild()
        self.palette.show()
        self.palette.search.setFocus()

    def refresh_page(self) -> None:
        self._refresh_sidebar_account()
        page = self.stack.currentWidget()
        if page is not None and hasattr(page, "refresh"):
            try:
                page.refresh()
            except Exception:
                log.exception("page refresh failed")

    def _refresh_if_active(self) -> None:
        if self.isVisible() and self.isActiveWindow():
            self.refresh_page()
        self._timer.start()

    def _refresh_sidebar_account(self) -> None:
        accounts = self.ctx.accounts.list()
        connected = next((a for a in accounts if a.status == "Online"), None)
        if connected is None:
            self.sidebar.set_account("Аккаунт не подключён")
        else:
            self.sidebar.set_account(connected.name or connected.phone)

    # ------------------------------------------------------------- ghost
    def _on_ghost(self, compact: bool, hide_secondary: bool) -> None:
        self.sidebar.set_compact(compact)

    # ------------------------------------------------------------- lock
    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if event.type() in (QEvent.Type.MouseMove, QEvent.Type.KeyPress):
            import time

            self._last_activity = time.monotonic()
        return super().eventFilter(obj, event)

    def _check_auto_lock(self) -> None:
        minutes = int(self.ctx.settings.get("privacy.auto_lock_minutes", 0) or 0)
        if minutes <= 0 or not self.ctx.settings.get("privacy.password_hash"):
            return
        import time

        if time.monotonic() - self._last_activity > minutes * 60:
            self._lock()

    def _lock(self) -> None:
        stored = self.ctx.settings.get("privacy.password_hash", "")
        if not stored:
            return
        from ui.pages.privacy import UnlockDialog
        from core import security

        dlg = UnlockDialog(self)
        while dlg.exec() != self.result() and not security.verify_password(dlg.pw.text(), stored):
            from PySide6.QtWidgets import QMessageBox

            QMessageBox.warning(self, "wech DM", "Wrong password")

    # ------------------------------------------------------------- close
    def closeEvent(self, event) -> None:  # noqa: N802
        try:
            self.ctx.log_activity("system", "Application closed")
        except Exception:
            log.exception("close cleanup failed")
        super().closeEvent(event)
