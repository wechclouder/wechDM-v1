"""Theme Studio: full visual editor with live background and transparency."""
from __future__ import annotations

import copy
import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
    QScrollArea,
    QFrame,
)

from services.themes import DEFAULT_PRESETS
from ui.components import Card, make_button
from ui.pages.base import Page

PRESET_NAMES = list(DEFAULT_PRESETS.keys()) + ["Custom Image", "Custom Video"]


class SliderRow(QWidget):
    def __init__(self, label: str, lo: int, hi: int, value: int, on_change, parent=None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel(f"{label}: {value}")
        lbl.setFixedWidth(170)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(lo, hi)
        slider.setValue(value)

        def changed(v: int) -> None:
            lbl.setText(f"{label}: {v}")
            on_change(v)

        slider.valueChanged.connect(changed)
        lay.addWidget(lbl)
        lay.addWidget(slider, 1)


class ThemesPage(Page):
    key = "themes"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Theme Studio", "Настройка оформления и собственного фона в реальном времени")
        self.draft: dict = {}
        self.current_theme_id: int | None = None
        self._loading = False

        splitter = QWidget()
        lay = QHBoxLayout(splitter)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        # ---- left: presets/themes list
        left = Card()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(10, 10, 10, 10)
        lv.addWidget(QLabel("Themes & presets"))
        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._pick_theme)
        lv.addWidget(self.list)
        for b, fn in (
            ("Apply", self._apply_theme),
            ("Save Preset…", self._save_preset),
            ("Reset", self._reset),
            ("Import", self._import),
            ("Export", self._export),
            ("Delete", self._delete),
        ):
            lv.addWidget(make_button(b, "Ghost", fn))
        lay.addWidget(left, 1)

        # ---- right: controls
        right = Card()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(14, 14, 14, 14)

        # accent + mode
        head = QWidget()
        hh = QHBoxLayout(head)
        hh.setContentsMargins(0, 0, 0, 0)
        hh.addWidget(QLabel("Accent:"))
        self.accent_edit = QLineEdit("#8B83FF")
        self.accent_edit.setFixedWidth(110)
        self.accent_edit.textChanged.connect(self._on_field)
        accent_pick = make_button("Pick…", "Ghost", self._pick_accent)
        hh.addWidget(self.accent_edit)
        hh.addWidget(accent_pick)
        hh.addWidget(QLabel("Mode:"))
        self.mode_btn = QPushButton("Dark")
        self.mode_btn.clicked.connect(self._cycle_mode)
        hh.addWidget(self.mode_btn)
        hh.addStretch(1)
        rv.addWidget(head)

        rv.addWidget(QLabel("Background"))
        self.bg_btn = make_button("Choose image / video…", "Ghost", self._choose_bg)
        self.bg_kind_label = QLabel("Background: color")
        rv.addWidget(self.bg_kind_label)
        rv.addWidget(self.bg_btn)
        clear_bg = make_button("Clear background", "Ghost", self._clear_bg)
        rv.addWidget(clear_bg)

        rv.addWidget(QLabel("Background adjustments"))
        self.sliders: dict[str, SliderRow] = {}
        for key, label, lo, hi in (
            ("brightness", "Brightness %", 0, 200),
            ("darkness", "Darkness overlay %", 0, 100),
            ("blur", "Blur px", 0, 30),
            ("bg_opacity", "Background opacity %", 0, 100),
            ("saturation", "Saturation %", 0, 200),
            ("contrast", "Contrast %", 20, 200),
            ("scale", "Scale %", 50, 300),
            ("pos_x", "Position X %", 0, 100),
            ("pos_y", "Position Y %", 0, 100),
        ):
            s = SliderRow(label, lo, hi, 100 if key not in ("pos_x", "pos_y") else 50, lambda v, k=key: self._on_slider(k, v))
            self.sliders[key] = s
            rv.addWidget(s)

        rv.addWidget(QLabel("Panel transparency"))
        for key, label in (
            ("panel_opacity", "Panel opacity %"),
            ("sidebar_opacity", "Sidebar opacity %"),
            ("card_opacity", "Card opacity %"),
            ("popup_opacity", "Popup opacity %"),
        ):
            s = SliderRow(label, 10, 100, 95, lambda v, k=key: self._on_slider(k, v))
            self.sliders[key] = s
            rv.addWidget(s)
        self.blur_behind = SliderRow("Blur behind panels px", 0, 40, 0, lambda v: self._on_slider("blur_behind", v))
        self.sliders["blur_behind"] = self.blur_behind
        rv.addWidget(self.blur_behind)

        rv.addWidget(QLabel("Video background"))
        vrow = QWidget()
        vh = QHBoxLayout(vrow)
        vh.setContentsMargins(0, 0, 0, 0)
        vh.addWidget(make_button("Play / Pause", "Ghost", lambda: self._video_ctl("toggle")))
        self.mute_btn = QPushButton("Muted: on")
        self.mute_btn.clicked.connect(self._cycle_mute)
        self.loop_btn = QPushButton("Loop: on")
        self.loop_btn.clicked.connect(self._cycle_loop)
        self.speed_btn = QPushButton("Speed: 1.0x")
        self.speed_btn.clicked.connect(self._cycle_speed)
        self.fit_btn = QPushButton("Видео: заполнить")
        self.fit_btn.clicked.connect(self._cycle_video_fit)
        self.start_edit = QLineEdit("0")
        self.start_edit.setFixedWidth(50)
        self.quality_btn = QPushButton("Quality: Auto")
        self.quality_btn.clicked.connect(self._cycle_quality)
        for w in (self.mute_btn, self.loop_btn, self.speed_btn, self.fit_btn, QLabel("Start (s):"), self.start_edit, self.quality_btn):
            vh.addWidget(w)
        apply_pos = make_button("Set start", "Ghost", self._set_start)
        vh.addWidget(apply_pos)
        rv.addWidget(vrow)
        rv.addStretch(1)
        # Controls remain usable on small windows instead of being squeezed
        # horizontally until labels and buttons overlap.
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.Shape.NoFrame)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        right_scroll.setMinimumWidth(420)
        right_scroll.setWidget(right)
        lay.addWidget(right_scroll, 2)
        self.add_content(splitter)
        self._load_active()

    # ------------------------------------------------------------ data
    def _load_active(self) -> None:
        theme, data = self.ctx.themes.active()
        self.current_theme_id = theme.id
        self.draft = copy.deepcopy(data)
        self._refresh_controls()
        self._refresh_list()

    def _refresh_list(self) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        for t in self.ctx.themes.list():
            name = t.name + (" (built-in)" if t.is_builtin else "") + (" ●" if t.is_active else "")
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, t.id)
            self.list.addItem(item)
        self.list.blockSignals(False)

    def _pick_theme(self, item) -> None:
        if item is None:
            return
        tid = item.data(Qt.ItemDataRole.UserRole)
        for t in self.ctx.themes.list():
            if t.id == tid:
                self.current_theme_id = t.id
                self.draft = copy.deepcopy(self.ctx.themes.data(t))
                if not self.draft:
                    # preset names handled live
                    self.draft = copy.deepcopy(DEFAULT_PRESETS.get(t.name, self.draft))
                self._refresh_controls()
                break

    def _refresh_controls(self) -> None:
        self._loading = True
        d = self.draft
        self.accent_edit.setText(d.get("accent", "#4C8DFF"))
        self.mode_btn.setText(d.get("mode", "dark").capitalize())
        self.bg_kind_label.setText(f"Фон: {d.get('bg_kind', 'color')}" +
                                   (f" — {d.get('bg_path', '')[-40:]}" if d.get("bg_path") else ""))
        mapping = {
            "brightness": d.get("brightness", 100), "darkness": d.get("darkness", 30),
            "blur": d.get("blur", 0), "bg_opacity": d.get("bg_opacity", 100),
            "saturation": d.get("saturation", 100), "contrast": d.get("contrast", 100),
            "scale": d.get("scale", 100), "pos_x": d.get("pos_x", 50), "pos_y": d.get("pos_y", 50),
        }
        for key, val in mapping.items():
            if key in self.sliders:
                self.sliders[key].findChild(QSlider).setValue(int(val))
        for key, scale in (("panel_opacity", 100), ("sidebar_opacity", 100),
                           ("card_opacity", 100), ("popup_opacity", 100), ("blur_behind", 1)):
            if key in self.sliders:
                self.sliders[key].findChild(QSlider).setValue(int(float(d.get(key, 0.94 if scale == 100 else 0)) * scale))
        v = d.get("video", {})
        self.mute_btn.setText(f"Muted: {'on' if v.get('muted', True) else 'off'}")
        self.loop_btn.setText(f"Loop: {'on' if v.get('loop', True) else 'off'}")
        self.speed_btn.setText(f"Speed: {v.get('speed', 1.0)}x")
        self.fit_btn.setText("Видео: вписать" if v.get("fit", "cover") == "contain" else "Видео: заполнить")
        self.quality_btn.setText(f"Quality: {v.get('quality', 'Auto')}")
        self._loading = False
        self._push_live()

    def _push_live(self) -> None:
        """Push draft to the live background/renderer immediately."""
        self.ctx.bus.emit("theme.preview", self.draft)

    # ------------------------------------------------------------ handlers
    def _on_field(self, _text: str = "") -> None:
        if self._loading:
            return
        self.draft["accent"] = self.accent_edit.text() or "#4C8DFF"
        self._push_live()

    def _on_slider(self, key: str, value: int) -> None:
        if self._loading:
            return
        if key in ("panel_opacity", "sidebar_opacity", "card_opacity", "popup_opacity"):
            self.draft[key] = value / 100.0
        else:
            self.draft[key] = value
        self._push_live()

    def _cycle_mode(self) -> None:
        self.draft["mode"] = "light" if self.draft.get("mode", "dark") == "dark" else "dark"
        self.mode_btn.setText(self.draft["mode"].capitalize())
        self._push_live()

    def _pick_accent(self) -> None:
        from PySide6.QtWidgets import QColorDialog

        color = QColorDialog.getColor()
        if color.isValid():
            self.accent_edit.setText(color.name())

    def _choose_bg(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose background", "", "Media (*.png *.jpg *.jpeg *.webp *.mp4 *.webm)"
        )
        if not path:
            return
        source = Path(path)
        try:
            from core import paths

            cache = paths.media_cache_dir()
            target = cache / source.name
            if target.resolve() != source.resolve():
                # Keep user media outside the install directory. This is
                # essential for the packaged EXE and survives source-file
                # moves, removable drives and application updates.
                stem, suffix = source.stem, source.suffix.lower()
                target = cache / f"background_{stem}{suffix}"
                counter = 1
                while target.exists() and target.stat().st_size != source.stat().st_size:
                    target = cache / f"background_{stem}_{counter}{suffix}"
                    counter += 1
                if not target.exists():
                    shutil.copy2(source, target)
            path = str(target)
        except (OSError, shutil.Error) as exc:
            self.ctx.notify("error", "Не удалось загрузить фон", str(exc))
            return
        ext = path.lower().rsplit(".", 1)[-1]
        self.draft["bg_kind"] = "video" if ext in ("mp4", "webm") else "image"
        self.draft["bg_path"] = path
        self._push_live()
        self._refresh_controls()
        # A background choice is a user setting, not only a preview. Save it
        # immediately so restarting the EXE keeps the selected file.
        self._apply_theme()
        self.ctx.notify("success", "Фон изменён", "Изображение сохранено в папке данных приложения")

    def _clear_bg(self) -> None:
        self.draft["bg_kind"] = "color"
        self.draft["bg_path"] = ""
        self._refresh_controls()
        self._push_live()
        self._apply_theme()

    def _video_ctl(self, action: str) -> None:
        self.ctx.bus.emit("theme.video", action)

    def _cycle_mute(self) -> None:
        v = self.draft.setdefault("video", {})
        v["muted"] = not v.get("muted", True)
        self.mute_btn.setText(f"Muted: {'on' if v['muted'] else 'off'}")
        self._push_live()

    def _cycle_loop(self) -> None:
        v = self.draft.setdefault("video", {})
        v["loop"] = not v.get("loop", True)
        self.loop_btn.setText(f"Loop: {'on' if v['loop'] else 'off'}")
        self._push_live()

    def _cycle_speed(self) -> None:
        v = self.draft.setdefault("video", {})
        speeds = [0.5, 1.0, 1.5, 2.0]
        cur = float(v.get("speed", 1.0))
        v["speed"] = speeds[(speeds.index(cur) + 1) % len(speeds)] if cur in speeds else 1.0
        self.speed_btn.setText(f"Speed: {v['speed']}x")
        self._push_live()

    def _cycle_video_fit(self) -> None:
        video = self.draft.setdefault("video", {})
        video["fit"] = "contain" if video.get("fit", "cover") == "cover" else "cover"
        self.fit_btn.setText("Видео: вписать" if video["fit"] == "contain" else "Видео: заполнить")
        self._push_live()

    def _cycle_quality(self) -> None:
        v = self.draft.setdefault("video", {})
        opts = ["Auto", "Low", "Medium", "High"]
        v["quality"] = opts[(opts.index(v.get("quality", "Auto")) + 1) % len(opts)]
        self.quality_btn.setText(f"Quality: {v['quality']}")

    def _set_start(self) -> None:
        try:
            seconds = max(0, int(self.start_edit.text() or 0))
        except ValueError:
            seconds = 0
        self.draft.setdefault("video", {})["start"] = seconds
        self._push_live()

    # ------------------------------------------------------------ persistence
    def _apply_theme(self) -> None:
        if self.current_theme_id is None:
            return
        # persist draft into the selected theme (creates a custom copy if builtin)
        theme = None
        for t in self.ctx.themes.list():
            if t.id == self.current_theme_id:
                theme = t
                break
        if theme is None:
            return
        if theme.is_builtin:
            saved = self.ctx.themes.save_custom(f"{theme.name} (modified)", self.draft, activate=True)
            self.current_theme_id = saved.id
        else:
            self.ctx.themes.save_custom(theme.name, self.draft, activate=True)
        self.ctx.bus.emit("theme.applied", self.draft)
        self.ctx.notify("success", "Theme applied", theme.name)
        self._refresh_list()

    def _save_preset(self) -> None:
        name, ok = _text_input(self, "Save preset", "Preset name:")
        if ok and name:
            saved = self.ctx.themes.save_custom(name, self.draft, activate=True)
            self.current_theme_id = saved.id
            self._refresh_list()

    def _reset(self) -> None:
        # restore defaults of the base preset
        base = None
        for t in self.ctx.themes.list():
            if t.id == self.current_theme_id:
                base = t.name.replace(" (modified)", "")
                break
        preset = DEFAULT_PRESETS.get(base, DEFAULT_PRESETS["Dark Graphite"])
        self.draft = copy.deepcopy(preset)
        self._refresh_controls()
        self.ctx.notify("info", "Reset", "Draft restored to preset defaults")

    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import theme", "", "JSON (*.json)")
        if path:
            t = self.ctx.themes.import_theme(path)
            self.current_theme_id = t.id
            self.draft = copy.deepcopy(self.ctx.themes.data(t))
            self._refresh_controls()
            self._refresh_list()

    def _export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export theme", "theme.json", "JSON (*.json)")
        if path and self.current_theme_id:
            self.ctx.themes.export_theme(self.current_theme_id, path)
            self.ctx.notify("success", "Exported", path)

    def _delete(self) -> None:
        if not self.current_theme_id:
            return
        theme = next((t for t in self.ctx.themes.list() if t.id == self.current_theme_id), None)
        if theme is None:
            return
        if theme.is_builtin:
            self.ctx.notify("warning", "Cannot delete", "Built-in themes cannot be removed")
            return
        answer = QMessageBox.question(self, "Delete theme", f"Delete '{theme.name}'?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        if self.ctx.themes.delete(self.current_theme_id):
            self._load_active()

    def refresh(self) -> None:
        self._load_active()


def _text_input(parent, title, label) -> tuple[str, bool]:
    from PySide6.QtWidgets import QInputDialog

    return QInputDialog.getText(parent, title, label)
