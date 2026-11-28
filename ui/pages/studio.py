"""Message Studio: template editor with variables, variants, preview, I/O."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from services.templates import VARIABLES
from ui.components import Card, SearchBox, make_button
from ui.pages.base import Page


class EmojiPicker(QDialog):
    EMOJI = "😀 😊 😉 🥰 😍 😎 🤝 👍 🙏 🔥 ✅ ❌ 💡 📌 ⭐ 🎉 ❤️ ✨ 📅 ⏰ 📎 📷 📄 🚀 💬".split()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Emoji")
        self.setFixedWidth(280)
        lay = QVBoxLayout(self)
        grid = QWidget()
        glow = QHBoxLayout(grid)
        row_len = 8
        rows = [self.EMOJI[i:i + row_len] for i in range(0, len(self.EMOJI), row_len)]
        from PySide6.QtWidgets import QGridLayout

        g = QGridLayout(grid)
        g.setSpacing(2)
        self.chosen = ""
        for r, row in enumerate(rows):
            for c, e in enumerate(row):
                b = QPushButton(e)
                b.setFixedSize(32, 32)
                b.clicked.connect(lambda _=False, ch=e: self._pick(ch))
                g.addWidget(b, r, c)
        lay.addWidget(grid)

    def _pick(self, ch: str) -> None:
        self.chosen = ch
        self.accept()


class StudioPage(Page):
    key = "studio"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Message Studio", "Templates with {name} {username} {chat_name} {date} {time}")

        self.current_id: int | None = None
        self._loading = False

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.add_content(splitter)

        # ---- library
        lib_card = Card()
        lv = QVBoxLayout(lib_card)
        lv.setContentsMargins(10, 10, 10, 10)
        self.search = SearchBox("Search templates…")
        self.search.textChanged.connect(self._load_list)
        new_btn = make_button("+ New", "Primary", self._new)
        dup_btn = make_button("Duplicate", "Ghost", self._duplicate)
        del_btn = make_button("Delete", "Danger", self._delete)
        exp_btn = make_button("Export", "Ghost", self._export)
        imp_btn = make_button("Import", "Ghost", self._import)
        btn_row = QWidget()
        lb = QHBoxLayout(btn_row)
        lb.setContentsMargins(0, 0, 0, 0)
        for b in (new_btn, dup_btn, del_btn):
            lb.addWidget(b)
        btn_row2 = QWidget()
        lb2 = QHBoxLayout(btn_row2)
        lb2.setContentsMargins(0, 0, 0, 0)
        for b in (exp_btn, imp_btn):
            lb2.addWidget(b)
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(lambda it: self._select(it))
        self.list.currentItemChanged.connect(lambda cur, _prev: self._select(cur) if cur else None)
        lv.addWidget(self.search)
        lv.addWidget(btn_row)
        lv.addWidget(btn_row2)
        lv.addWidget(self.list)
        splitter.addWidget(lib_card)

        # ---- editor
        ed_card = Card()
        ev = QVBoxLayout(ed_card)
        ev.setContentsMargins(12, 12, 12, 12)
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Template title")
        self.body_edit = QTextEdit()
        self.body_edit.setPlaceholderText("Message body. Use {name}, {username}, {chat_name}, {date}, {time}")
        tools = QWidget()
        tl = QHBoxLayout(tools)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(make_button("😀", "Ghost", self._emoji))
        tl.addWidget(make_button("**bold**", "Ghost", lambda: self.body_edit.insertPlainText("**bold**")))
        tl.addWidget(make_button("__italic__", "Ghost", lambda: self.body_edit.insertPlainText("__italic__")))
        tl.addWidget(make_button("`code`", "Ghost", lambda: self.body_edit.insertPlainText("`code`")))
        tl.addWidget(make_button("📎 Attach", "Ghost", self._attach))
        for var in VARIABLES:
            tl.addWidget(make_button(var, "Ghost", lambda _=False, v=var: self.body_edit.insertPlainText(v)))
        tl.addStretch(1)
        vars_row = QWidget()
        vr = QHBoxLayout(vars_row)
        vr.setContentsMargins(0, 0, 0, 0)
        cat_label = QLabel("Category:")
        self.category_edit = QLineEdit("General")
        self.category_edit.setFixedWidth(140)
        tags_label = QLabel("Tags:")
        self.tags_edit = QLineEdit()
        vr.addWidget(cat_label)
        vr.addWidget(self.category_edit)
        vr.addWidget(tags_label)
        vr.addWidget(self.tags_edit, 1)
        self.attachment_label = QLabel("")
        self.attachment_label.setStyleSheet("color:#9A9DA6;")
        self.preview = QTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("Preview appears here")
        ev.addWidget(self.title_edit)
        ev.addWidget(tools)
        ev.addWidget(vars_row)
        ev.addWidget(self.body_edit, 2)
        ev.addWidget(QLabel("Preview"))
        ev.addWidget(self.preview, 1)
        ev.addWidget(self.attachment_label)
        splitter.addWidget(ed_card)
        splitter.setSizes([320, 700])

        # variants panel
        var_card = Card()
        vv = QVBoxLayout(var_card)
        vv.setContentsMargins(10, 10, 10, 10)
        vv.addWidget(QLabel("Message variants"))
        self.variants_list = QListWidget()
        vv.addWidget(self.variants_list)
        vrow = QWidget()
        vl = QHBoxLayout(vrow)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.addWidget(make_button("Add variant", "Ghost", self._add_variant))
        vl.addWidget(make_button("Del variant", "Ghost", self._del_variant))
        vl.addWidget(make_button("Use variant", "Ghost", self._use_variant))
        vv.addWidget(vrow)
        splitter.addWidget(var_card)
        splitter.setSizes([300, 620, 260])

        # autosave
        self._autosave = QTimer(self)
        self._autosave.setInterval(2500)
        self._autosave.timeout.connect(self._autosave_tick)
        self._autosave.start()
        self.body_edit.textChanged.connect(self._update_preview)
        self._load_list()

    # ------------------------------------------------------------- list
    def _load_list(self) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        for t in self.ctx.templates.query(search=self.search.text()):
            item = QListWidgetItem(f"{t.title}  ·  {t.category}")
            item.setData(Qt.ItemDataRole.UserRole, t.id)
            self.list.addItem(item)
        self.list.blockSignals(False)

    def _select(self, item) -> None:
        if item is None:
            return
        tid = item.data(Qt.ItemDataRole.UserRole)
        t = self.ctx.templates.get(tid)
        if t is None:
            return
        self._loading = True
        self.current_id = t.id
        self.title_edit.setText(t.title)
        self.body_edit.setPlainText(t.body)
        self.category_edit.setText(t.category)
        self.tags_edit.setText(t.tags)
        self.attachment_label.setText(f"Attachment: {t.attachment_path}" if t.attachment_path else "")
        self.variants_list.clear()
        for v in t.variants:
            it = QListWidgetItem(f"{v.label}: {v.body[:60]}")
            it.setData(Qt.ItemDataRole.UserRole, v.id)
            self.variants_list.addItem(it)
        self._loading = False
        self._update_preview()

    # ------------------------------------------------------------- actions
    def _new(self) -> None:
        t = self.ctx.templates.create("Untitled template", "")
        self._load_list()
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.ItemDataRole.UserRole) == t.id:
                self.list.setCurrentRow(i)
                break

    def _duplicate(self) -> None:
        if self.current_id:
            self.ctx.templates.duplicate(self.current_id)
            self._load_list()

    def _delete(self) -> None:
        if not self.current_id:
            return
        self.ctx.templates.delete(self.current_id)
        self.current_id = None
        self._load_list()

    def _export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export templates", "templates.json", "JSON (*.json)")
        if path:
            n = self.ctx.templates.export_json(path)
            QMessageBox.information(self, "Export", f"Exported {n} templates.")

    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import templates", "", "JSON (*.json)")
        if path:
            n = self.ctx.templates.import_json(path)
            QMessageBox.information(self, "Import", f"Imported {n} templates.")
            self._load_list()

    def _attach(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Attach file", "", "Media (*.png *.jpg *.jpeg *.webp *.pdf *.zip *.*)")
        if path and self.current_id:
            kind = "image" if path.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) else "document"
            self.ctx.templates.update(self.current_id, attachment_path=path, attachment_kind=kind)
            self.attachment_label.setText(f"Attachment: {path}")

    def _emoji(self) -> None:
        dlg = EmojiPicker(self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.chosen:
            self.body_edit.insertPlainText(dlg.chosen)

    def _add_variant(self) -> None:
        if not self.current_id:
            return
        label, ok = _input(self, "Variant label", "e.g. Casual")
        if ok and label:
            self.ctx.templates.add_variant(self.current_id, label, self.body_edit.toPlainText())
            self._select_current()

    def _del_variant(self) -> None:
        item = self.variants_list.currentItem()
        if item:
            self.ctx.templates.delete_variant(item.data(Qt.ItemDataRole.UserRole))
            self._select_current()

    def _use_variant(self) -> None:
        item = self.variants_list.currentItem()
        if item:
            t = self.ctx.templates.get(self.current_id)
            from services.database import new_session
            from models import MessageVariant

            with new_session() as s:
                v = s.get(MessageVariant, item.data(Qt.ItemDataRole.UserRole))
                body = v.body if v else ""
                s.expunge(v) if v else None
            self.body_edit.setPlainText(body)

    def _select_current(self) -> None:
        item = self.list.currentItem()
        if item:
            self._select(item)

    # ------------------------------------------------------------- save
    def _autosave_tick(self) -> None:
        self._save(silent=True)

    def _save(self, silent: bool = False) -> None:
        if self._loading or not self.current_id:
            return
        t = self.ctx.templates.get(self.current_id)
        if t is None:
            return
        if (t.title, t.body, t.category, t.tags) == (
            self.title_edit.text(), self.body_edit.toPlainText(),
            self.category_edit.text(), self.tags_edit.text(),
        ):
            return
        self.ctx.templates.update(
            self.current_id,
            title=self.title_edit.text() or "Untitled",
            body=self.body_edit.toPlainText(),
            category=self.category_edit.text() or "General",
            tags=self.tags_edit.text(),
        )
        if not silent:
            self.ctx.notify("success", "Template saved", self.title_edit.text())

    def _update_preview(self) -> None:
        rendered = self.ctx.templates.render(
            self.body_edit.toPlainText(), name="Alex Morgan", username="alex_m", chat_name="Design Team"
        )
        self.preview.setPlainText(rendered)

    def refresh(self) -> None:
        self._load_list()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._save(silent=True)
        super().closeEvent(event)


def _input(parent, title, label) -> tuple[str, bool]:
    from PySide6.QtWidgets import QInputDialog

    text, ok = QInputDialog.getText(parent, title, label)
    return text, ok
