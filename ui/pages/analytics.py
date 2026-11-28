"""Analytics page with account/date filters and simple charts."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ui.components import Card, MetricCard
from ui.pages.base import Page
from ui.pages.dashboard import Sparkline


class AnalyticsPage(Page):
    key = "analytics"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Analytics", "Operational statistics with account and date filters")
        filters = QWidget()
        fl = QHBoxLayout(filters)
        fl.setContentsMargins(0, 0, 0, 0)
        self.account_box = QComboBox()
        self.account_box.addItem("All accounts", None)
        for a in ctx.accounts.list():
            self.account_box.addItem(a.name or a.phone, a.id)
        self.days_spin = QSpinBox()
        self.days_spin.setRange(1, 90)
        self.days_spin.setValue(14)
        self.days_spin.setSuffix(" days")
        self.account_box.currentIndexChanged.connect(lambda _: self.refresh())
        self.days_spin.valueChanged.connect(lambda _: self.refresh())
        fl.addWidget(QLabel("Account:"))
        fl.addWidget(self.account_box)
        fl.addWidget(QLabel("Period:"))
        fl.addWidget(self.days_spin)
        fl.addStretch(1)
        self.add_content(filters, 0)

        grid = QWidget()
        gl = QVBoxLayout(grid)
        gl.setSpacing(10)
        metrics_row = QWidget()
        ml = QHBoxLayout(metrics_row)
        ml.setSpacing(10)
        self.m_sent = MetricCard("Messages sent")
        self.m_failed = MetricCard("Failed")
        self.m_completed = MetricCard("Tasks completed")
        self.m_contacts = MetricCard("Contacts (opt-in)")
        self.m_dialogs = MetricCard("Cached dialogs")
        for c in (self.m_sent, self.m_failed, self.m_completed, self.m_contacts, self.m_dialogs):
            ml.addWidget(c)
        gl.addWidget(metrics_row)

        self.task_chart = Sparkline()
        c1 = Card()
        v1 = QVBoxLayout(c1)
        v1.setContentsMargins(14, 10, 14, 10)
        v1.addWidget(QLabel("Tasks over time"))
        v1.addWidget(self.task_chart)
        gl.addWidget(c1)

        self.stats_label = QLabel("")
        self.stats_label.setStyleSheet("color:#9A9DA6;")
        gl.addWidget(self.stats_label)
        gl.addStretch(1)
        self.add_content(grid)
        self.refresh()

    def refresh(self) -> None:
        days = self.days_spin.value()
        account_id = self.account_box.currentData()
        hist = self.ctx.analytics.task_history(days=days)
        self.task_chart.set_data([(d, v["completed"]) for d, v in hist.items()], "#4CC38A")
        ov = self.ctx.analytics.overview()
        cs = self.ctx.analytics.campaign_stats()
        if account_id is not None:
            # account filter: statistics of this account's campaigns
            camps = [c for c in self.ctx.campaigns.query() if c.account_id == account_id]
            cs = {
                "total": len(camps),
                "running": sum(1 for c in camps if c.status == "Running"),
                "completed": sum(1 for c in camps if c.status == "Completed"),
                "sent_total": sum(c.sent_count or 0 for c in camps),
                "failed_total": sum(c.failed_count or 0 for c in camps),
            }
        self.m_sent.set_value(cs["sent_total"])
        self.m_failed.set_value(max(cs["failed_total"], ov["tasks_failed"]))
        self.m_completed.set_value(ov["tasks_completed"])
        self.m_contacts.set_value(ov["contacts_optin"])
        self.m_dialogs.set_value(self.ctx.chats.count())
        self.stats_label.setText(
            f"Campaigns: {cs['total']} total · {cs['running']} running · {cs['completed']} completed\n"
            f"Errors: {ov['tasks_failed']} failed tasks"
        )
