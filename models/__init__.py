"""All wech DM database models."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base, IdMixin, TimestampMixin, utcnow

# ---------------------------------------------------------------- Accounts

class Account(Base, IdMixin, TimestampMixin):
    __tablename__ = "accounts"

    phone: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), default="")
    username: Mapped[str] = mapped_column(String(64), default="")
    tg_id: Mapped[str] = mapped_column(String(32), default="")
    api_id: Mapped[int] = mapped_column(Integer, default=0)
    api_hash_enc: Mapped[str] = mapped_column(Text, default="")  # DPAPI-encrypted
    status: Mapped[str] = mapped_column(String(32), default="Offline", index=True)
    is_authorized: Mapped[bool] = mapped_column(Boolean, default=False)
    avatar_color: Mapped[str] = mapped_column(String(9), default="#4C8DFF")
    last_connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")

    session: Mapped["TelegramSession | None"] = relationship(
        back_populates="account", uselist=False, cascade="all, delete-orphan"
    )


class TelegramSession(Base, IdMixin, TimestampMixin):
    __tablename__ = "telegram_sessions"

    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    session_file: Mapped[str] = mapped_column(String(256), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    account: Mapped[Account] = relationship(back_populates="session")


# ---------------------------------------------------------------- Chats

class Chat(Base, IdMixin, TimestampMixin):
    __tablename__ = "chats"
    __table_args__ = (
        Index("ix_chats_account_type", "account_id", "chat_type"),
        UniqueConstraint("account_id", "tg_chat_id", name="uq_chat_per_account"),
    )

    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False
    )
    tg_chat_id: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(256), default="")
    username: Mapped[str] = mapped_column(String(64), default="")
    chat_type: Mapped[str] = mapped_column(String(16), default="private", index=True)  # private|group|channel
    members_count: Mapped[int] = mapped_column(Integer, default=0)
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    last_message_text: Mapped[str] = mapped_column(Text, default="")
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# ---------------------------------------------------------------- Contacts

class Contact(Base, IdMixin, TimestampMixin):
    __tablename__ = "contacts"
    __table_args__ = (Index("ix_contacts_name", "first_name", "last_name"),)

    first_name: Mapped[str] = mapped_column(String(128), default="")
    last_name: Mapped[str] = mapped_column(String(128), default="")
    username: Mapped[str] = mapped_column(String(64), default="")
    tg_id: Mapped[str] = mapped_column(String(32), default="", index=True)
    phone: Mapped[str] = mapped_column(String(32), default="")
    consent_status: Mapped[str] = mapped_column(String(16), default="Unknown", index=True)  # Unknown|Opt-in|Opt-out|Blocked
    category: Mapped[str] = mapped_column(String(64), default="General")
    tags: Mapped[str] = mapped_column(Text, default="")  # comma separated
    notes: Mapped[str] = mapped_column(Text, default="")
    account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True)

    @property
    def display_name(self) -> str:
        return (self.first_name + " " + self.last_name).strip() or self.username or self.tg_id


# ---------------------------------------------------------------- Message Studio

class MessageTemplate(Base, IdMixin, TimestampMixin):
    __tablename__ = "message_templates"

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(64), default="General", index=True)
    tags: Mapped[str] = mapped_column(Text, default="")
    attachment_path: Mapped[str] = mapped_column(String(512), default="")
    attachment_kind: Mapped[str] = mapped_column(String(16), default="")  # image|document|""
    history_json: Mapped[str] = mapped_column(Text, default="[]")  # list of {ts, body}
    variants: Mapped[list["MessageVariant"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )


class MessageVariant(Base, IdMixin, TimestampMixin):
    __tablename__ = "message_variants"

    template_id: Mapped[int] = mapped_column(
        ForeignKey("message_templates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    label: Mapped[str] = mapped_column(String(100), default="Variant")
    body: Mapped[str] = mapped_column(Text, default="")

    template: Mapped[MessageTemplate] = relationship(back_populates="variants")


# ---------------------------------------------------------------- Campaigns

class Campaign(Base, IdMixin, TimestampMixin):
    __tablename__ = "campaigns"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    template_id: Mapped[int | None] = mapped_column(
        ForeignKey("message_templates.id", ondelete="SET NULL"), nullable=True
    )
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(16), default="Draft", index=True)  # Draft|Running|Paused|Completed|Stopped
    delay_seconds: Mapped[float] = mapped_column(Float, default=3.0)
    sent_count: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    recipients: Mapped[list["CampaignRecipient"]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan"
    )


class CampaignRecipient(Base, IdMixin):
    __tablename__ = "campaign_recipients"
    __table_args__ = (UniqueConstraint("campaign_id", "contact_id", name="uq_campaign_contact"),)

    campaign_id: Mapped[int] = mapped_column(
        ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    contact_id: Mapped[int] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), default="Pending", index=True)  # Pending|Sent|Failed|Skipped
    detail: Mapped[str] = mapped_column(Text, default="")

    campaign: Mapped[Campaign] = relationship(back_populates="recipients")
    contact: Mapped[Contact] = relationship()


# ---------------------------------------------------------------- Invitations

class Invitation(Base, IdMixin, TimestampMixin):
    __tablename__ = "invitations"

    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True
    )
    chat_title: Mapped[str] = mapped_column(String(256), default="")
    tg_chat_id: Mapped[str] = mapped_column(String(32), default="")
    link: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="Active", index=True)  # Active|Revoked|Expired
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    usage_limit: Mapped[int] = mapped_column(Integer, default=0)  # 0 = unlimited
    used_count: Mapped[int] = mapped_column(Integer, default=0)


# ---------------------------------------------------------------- Tasks

class Task(Base, IdMixin, TimestampMixin):
    __tablename__ = "tasks"

    kind: Mapped[str] = mapped_column(String(64), nullable=False)   # campaign|invite|sync|custom
    title: Mapped[str] = mapped_column(String(200), default="")
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(16), default="Pending", index=True)
    priority: Mapped[int] = mapped_column(Integer, default=5)
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    total: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resume_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # FloodWait pause


# ---------------------------------------------------------------- Activity / Notifications

class ActivityLog(Base, IdMixin, TimestampMixin):
    __tablename__ = "activity_log"
    __table_args__ = (Index("ix_activity_created", "created_at"),)

    category: Mapped[str] = mapped_column(String(32), default="system", index=True)  # auth|account|template|settings|task|error|system
    message: Mapped[str] = mapped_column(Text, nullable=False)
    level: Mapped[str] = mapped_column(String(16), default="info")  # info|warning|error
    account_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Notification(Base, IdMixin, TimestampMixin):
    __tablename__ = "notifications"

    kind: Mapped[str] = mapped_column(String(32), default="info", index=True)  # info|success|warning|error
    title: Mapped[str] = mapped_column(String(200), default="")
    message: Mapped[str] = mapped_column(Text, default="")
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True)


# ---------------------------------------------------------------- Theme / Settings / Plugins / Vault

class Theme(Base, IdMixin, TimestampMixin):
    __tablename__ = "themes"

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    data_json: Mapped[str] = mapped_column(Text, default="{}")


class UserSetting(Base, IdMixin, TimestampMixin):
    __tablename__ = "user_settings"
    __table_args__ = (UniqueConstraint("key", name="uq_setting_key"),)

    key: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    value_json: Mapped[str] = mapped_column(Text, default="null")


class Plugin(Base, IdMixin, TimestampMixin):
    __tablename__ = "plugins"
    __table_args__ = (UniqueConstraint("name", name="uq_plugin_name"),)

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    version: Mapped[str] = mapped_column(String(32), default="0.1.0")
    description: Mapped[str] = mapped_column(Text, default="")
    module_path: Mapped[str] = mapped_column(String(512), default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    compatible: Mapped[bool] = mapped_column(Boolean, default=True)
    last_error: Mapped[str] = mapped_column(Text, default="")


class VaultEntry(Base, IdMixin, TimestampMixin):
    __tablename__ = "vault_entries"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), default="note", index=True)  # note|setting|template|backup
    value_enc: Mapped[str] = mapped_column(Text, default="")  # DPAPI-encrypted
    tags: Mapped[str] = mapped_column(Text, default="")
