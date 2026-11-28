"""Dashboard page: live metrics, activity feed, system status."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ui.components import AvatarLabel, Badge, Card, MetricCard
from ui.pages.base import Page


class Sparkline(QFrame):
    """Minimal bar chart (no decorative animation)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(96)
        self._values: list[tuple[str, int]] = []
        self._accent = "#8B83FF"

    def set_data(self, values: list[tuple[str, int]], accent: str = "#4C8DFF") -> None:
        self._values = values
        self._accent = accent
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if self._values:
            maxv = max(1, max(v for _, v in self._values))
            n = len(self._values)
            bar_w = max(2.0, (w - 8) / max(1, n) * 0.6)
            for i, (_, v) in enumerate(self._values):
                x = 4 + i * ((w - 8) / max(1, n)) + ((w - 8) / max(1, n) - bar_w) / 2
                bh = (h - 16) * (v / maxv)
                color = QColor(self._accent)
                color.setAlpha(160)
                p.setBrush(color)
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRoundedRect(int(x), int(h - 8 - bh), int(bar_w), int(max(2, bh)), 2, 2)
        p.end()


class DashboardPage(Page):
    key = "dashboard"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Dashboard", "Состояние аккаунтов и задач")

        grid = QGridLayout()
        grid.setSpacing(6)
        self.cards: dict[str, MetricCard] = {}
        items = [
            ("accounts_total", "Аккаунты", "#7094FF", ""),
            ("accounts_connected", "В сети", "#42B883", ""),
            ("chats_total", "Чаты", "#7094FF", ""),
            ("contacts_total", "Контакты", "#7094FF", ""),
            ("contacts_optin", "Есть согласие", "#42B883", ""),
            ("templates_total", "Шаблоны", "#D8AC59", ""),
            ("campaigns_active", "Кампании", "#D8AC59", ""),
            ("tasks_completed", "Задачи выполнены", "#42B883", ""),
        ]
        for i, (key, label, accent, icon) in enumerate(items):
            card = MetricCard(label, "0", accent, icon)
            self.cards[key] = card
            grid.addWidget(card, i // 4, i % 4)
        holder = QWidget()
        holder.setLayout(grid)
        self.add_content(holder, 0)

        # charts row
        charts_row = QHBoxLayout()
        charts_row.setSpacing(6)
        self.task_chart = Sparkline()
        chart_card = Card()
        cv = QVBoxLayout(chart_card)
        cv.setContentsMargins(14, 10, 14, 10)
        cv.addWidget(QLabel("Task activity (14 days)"))
        cv.addWidget(self.task_chart)
        self.campaign_chart = Sparkline()
        chart2 = Card()
        c2v = QVBoxLayout(chart2)
        c2v.setContentsMargins(14, 10, 14, 10)
        c2v.addWidget(QLabel("Messages sent vs failed"))
        c2v.addWidget(self.campaign_chart)
        charts_row.addWidget(chart_card, 3)
        charts_row.addWidget(chart2, 2)
        holder2 = QWidget()
        holder2.setLayout(charts_row)
        self.add_content(holder2, 0)

        # status + events row
        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        sys_card = Card()
        sv = QVBoxLayout(sys_card)
        sv.setContentsMargins(14, 12, 14, 12)
        sv.addWidget(self._heading("System state"))
        self.db_label = QLabel("Database: —")
        self.version_label = QLabel(f"Version: {self.ctx.version}")
        self.demo_label = QLabel("Mode: Live")
        for w in (self.db_label, self.version_label, self.demo_label):
            w.setStyleSheet("color: #9A9DA6;")
            sv.addWidget(w)
        self.conn_label = QLabel("Connections: —")
        sv.addWidget(self.conn_label)

        events_card = Card()
        ev = QVBoxLayout(events_card)
        ev.setContentsMargins(14, 12, 14, 12)
        ev.addWidget(self._heading("Recent events"))
        self.events_label = QLabel("—")
        self.events_label.setWordWrap(True)
        self.events_label.setStyleSheet("color: #C8CBD2;")
        ev.addWidget(self.events_label)
        ev.addStretch(1)

        bottom.addWidget(sys_card, 1)
        bottom.addWidget(events_card, 2)
        bottom_widget = QWidget()
        bottom_widget.setLayout(bottom)
        self.add_content(bottom_widget, 1)
        self.refresh()

    @staticmethod
    def _heading(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("CardTitle")
        return lbl

    def refresh(self) -> None:
        ov = self.ctx.analytics.overview()
        self.cards["accounts_total"].set_value(ov["accounts_total"])
        self.cards["accounts_connected"].set_value(ov["accounts_connected"])
        self.cards["contacts_total"].set_value(ov["contacts_total"])
        self.cards["contacts_optin"].set_value(ov["contacts_optin"])
        self.cards["templates_total"].set_value(ov["templates_total"])
        self.cards["campaigns_active"].set_value(ov["campaigns_active"])
        self.cards["tasks_completed"].set_value(ov["tasks_completed"])
        chats_total = self.ctx.chats.count()
        self.cards["chats_total"].set_value(chats_total)

        hist = self.ctx.analytics.task_history(days=14)
        self.task_chart.set_data([(d, v["total"]) for d, v in hist.items()], "#4C8DFF")
        cs = self.ctx.analytics.campaign_stats()
        self.campaign_chart.set_data([("sent", cs["sent_total"]), ("failed", cs["failed_total"])], "#4CC38A")

        from services import database
        try:
            db_rows = sum(database.counts_by_table().values())
            self.db_label.setText(f"Database: OK ({db_rows} rows)")
        except Exception:
            self.db_label.setText("Database: error")
        online = self.ctx.telegram.online_ids() if self.ctx.telegram else []
        self.conn_label.setText(f"Connections: {len(online)} online")
        self.demo_label.setText("Mode: Demo" if self.ctx.demo_mode else "Mode: Live")

        events = self.ctx.activity.query(limit=8)
        text = "\n".join(f"[{e.created_at.strftime('%m-%d %H:%M') if e.created_at else ''}] {e.category}: {e.message[:90]}" for e in events) or "No events yet"
        self.events_label.setText(text)
