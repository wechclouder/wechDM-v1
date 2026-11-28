"""Background layer: solid color, image or video with live-adjustable filters.

Minimalist by design — no particles, no decorations. Image processing is
performed on a screen-sized downscaled copy and debounced for performance.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEventLoop, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QGraphicsVideoItem
from PySide6.QtWidgets import (
    QGraphicsBlurEffect,
    QGraphicsScene,
    QGraphicsView,
    QLabel,
    QWidget,
)

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXTS = {".mp4", ".webm"}

MAX_PROCESS_SIZE = 2200  # process at most a 2200px-wide copy


class BackgroundLayer(QWidget):
    """Full-window background: color | image | video."""

    qualityChanged = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        # The wallpaper is visual-only.  It must never become the mouse or
        # keyboard target when it is placed below the translucent UI layer.
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self._cfg: dict = {"bg_kind": "color"}
        self._source_pixmap: QPixmap | None = None
        self._debounce = QTimer(self)
        self._debounce.setInterval(120)
        self._debounce.setSingleShot(True)
        self._debounce.timeout.connect(self._apply_filters)

        # image view
        self._img_label = QLabel(self)
        self._img_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._overlay = QLabel(self)  # darkness overlay
        self._overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        # video pipeline
        self._scene = QGraphicsScene(self)
        self._view = QGraphicsView(self._scene, self)
        self._view.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._view.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._view.setFrameShape(QGraphicsView.Shape.NoFrame)
        self._view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._view.setStyleSheet("background: transparent;")
        self._video_item = QGraphicsVideoItem()
        self._video_item.nativeSizeChanged.connect(lambda _size: self._fit_video())
        self._scene.addItem(self._video_item)
        self._media = QMediaPlayer(self)
        self._audio = QAudioOutput(self)
        self._media.setAudioOutput(self._audio)
        self._media.setVideoOutput(self._video_item)
        self._media.errorOccurred.connect(lambda e, s: print("video error:", s))
        self._video_visible = False
        self._video_aspect_mode = "cover"
        self._view.hide()

    # ------------------------------------------------------------- config
    def set_config(self, cfg: dict) -> None:
        self._cfg = cfg
        self._video_aspect_mode = "contain" if cfg.get("video", {}).get("fit", "cover") == "contain" else "cover"
        kind = cfg.get("bg_kind", "color")
        path = cfg.get("bg_path", "")
        self._img_label.hide()
        if kind in ("image", "video") and path and Path(path).exists():
            ext = Path(path).suffix.lower()
            if kind == "video" or ext in VIDEO_EXTS:
                self._setup_video(path)
            else:
                self._setup_image(path)
        else:
            self._source_pixmap = None
            kind = "color"
        self._video_visible = (kind == "video")
        if self._video_visible:
            self._view.show()
            self._img_label.hide()
            self._media.play()
        elif kind == "image" and self._source_pixmap is not None:
            # A QLabel child needs to be explicitly shown after switching
            # from video or color mode. Without this, a selected photo is
            # stored but never becomes visible.
            self._view.hide()
            self._img_label.show()
            self._media.pause()
        else:
            self._view.hide()
            self._img_label.hide()
            self._media.pause()
        self._overlay.show()
        # Render immediately when the user changes the background. The timer
        # is still used for slider changes, but choosing a photo must give
        # instant visual feedback.
        self._apply_filters()

    def video_set_aspect_mode(self, mode: str) -> None:
        """Set video fit mode: cover (crop) or contain (letterbox)."""
        self._video_aspect_mode = "contain" if mode == "contain" else "cover"
        self._fit_video()

    def _fit_video(self) -> None:
        size = self._video_item.nativeSize()
        if not size.isValid() or size.isEmpty():
            return
        if self._video_aspect_mode == "contain":
            scale = min(self.width() / size.width(), self.height() / size.height())
        else:
            scale = max(self.width() / size.width(), self.height() / size.height())
        w, h = size.width() * scale, size.height() * scale
        from PySide6.QtCore import QSizeF

        self._scene.setSceneRect(0, 0, self.width(), self.height())
        self._video_item.setSize(QSizeF(w, h))
        self._video_item.setPos((self.width() - w) / 2, (self.height() - h) / 2)

    def _setup_image(self, path: str) -> None:
        img = QImage(path)
        if img.isNull():
            self._source_pixmap = None
            return
        self._source_pixmap = QPixmap.fromImage(img)

    def _setup_video(self, path: str) -> None:
        if self._media.source() != QUrl.fromLocalFile(path):
            self._media.setSource(QUrl.fromLocalFile(path))
        v = self._cfg.get("video", {})
        self._media.setLoops(-1 if v.get("loop", True) else 1)
        self._media.setPlaybackRate(float(v.get("speed", 1.0)) or 1.0)
        self._audio.setMuted(bool(v.get("muted", True)))
        start = int(v.get("start", 0) or 0)
        if start > 0:
            self._media.setPosition(start * 1000)
        if v.get("playing", True):
            self._media.play()
        else:
            self._media.pause()

    # video controls -------------------------------------------------
    def video_toggle(self) -> None:
        if self._media.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._media.pause()
        else:
            self._media.play()

    def video_set_muted(self, muted: bool) -> None:
        self._audio.setMuted(muted)

    def video_set_speed(self, speed: float) -> None:
        self._media.setPlaybackRate(max(0.25, min(4.0, speed)))

    def video_set_loop(self, loop: bool) -> None:
        self._media.setLoops(-1 if loop else 1)

    def video_set_position(self, seconds: int) -> None:
        self._media.setPosition(max(0, int(seconds)) * 1000)

    # ------------------------------------------------------------- filters
    def _apply_filters(self) -> None:
        kind = self._cfg.get("bg_kind", "color")
        self._overlay.setStyleSheet("background: rgba(0,0,0,%.2f);" % (float(self._cfg.get("darkness", 30)) / 100.0))
        if kind == "image" and self._source_pixmap:
            self._render_image()
        elif kind == "video":
            self._video_item.setOpacity(float(self._cfg.get("bg_opacity", 100)) / 100.0)
            # Avoid allocating/replacing a graphics effect on every slider tick.
            if self._cfg.get("blur", 0):
                self._video_item.setGraphicsEffect(self._make_blur_effect())
            else:
                self._video_item.setGraphicsEffect(None)
            self._fit_video()

    def _make_blur_effect(self) -> QGraphicsBlurEffect | None:
        blur = int(self._cfg.get("blur", 0) or 0)
        if blur <= 0:
            return None
        effect = QGraphicsBlurEffect()
        effect.setBlurRadius(blur)
        return effect

    def _render_image(self) -> None:
        src = self._source_pixmap
        if src is None or self.width() < 2 or self.height() < 2:
            return
        # scale factor: cover the widget, honoring user Scale (50..200%)
        scale_pct = float(self._cfg.get("scale", 100)) / 100.0
        base = max(self.width() / src.width(), self.height() / src.height()) * scale_pct
        target_w = int(src.width() * base)
        target_h = int(src.height() * base)

        # process a bounded copy for speed
        process_scale = min(1.0, MAX_PROCESS_SIZE / max(target_w, target_h))
        process_w = max(1, int(target_w * process_scale))
        process_h = max(1, int(target_h * process_scale))
        img = src.toImage().scaled(process_w, process_h, Qt.AspectRatioMode.IgnoreAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
        if any(float(self._cfg.get(k, default)) != default for k, default in
               (("brightness", 100), ("saturation", 100), ("contrast", 100))):
            img = self._process_pixels(img)
        pm = QPixmap.fromImage(img)
        pm = pm.scaled(target_w, target_h, Qt.AspectRatioMode.IgnoreAspectRatio,
                       Qt.TransformationMode.SmoothTransformation)

        self._img_label.setPixmap(pm)
        self._position_image(target_w, target_h)
        opacity = float(self._cfg.get("bg_opacity", 100)) / 100.0
        self._img_label.setStyleSheet(
            "background: rgba(0,0,0,0.001);" if opacity >= 0.99 else
            f"background: rgba(0,0,0,0.001); opacity:{opacity};"
        )
        # Qt labels don't honor opacity; approximate via window opacity on pixmap
        self._img_label.setWindowOpacity(1.0)
        # Do not call adjustSize here: it resets the geometry and was the
        # reason photos could appear outside the visible background after a
        # resize or after switching from a video.

    def _process_pixels(self, img: QImage) -> QImage:
        """Brightness / saturation / contrast via one LUT pass (fast)."""
        brightness = float(self._cfg.get("brightness", 100)) / 100.0
        saturation = float(self._cfg.get("saturation", 100)) / 100.0
        contrast = float(self._cfg.get("contrast", 100)) / 100.0

        lut = []
        for i in range(256):
            v = i * brightness
            v = (v - 128) * contrast + 128
            lut.append(int(max(0.0, min(255.0, v))))

        out = img.convertToFormat(QImage.Format.Format_ARGB32)
        sat = saturation
        gray_lut = []
        for i in range(256):
            gray_lut.append(int(0.299 * i + 0.587 * i + 0.114 * i))  # cheap; refine below

        s = out.bits()
        h, w = out.height(), out.width()
        use_gray_mix = abs(sat - 1.0) > 0.01
        for y in range(h):
            line = out.scanLine(y)
            view = memoryview(line)[: w * 4]
            for x in range(w):
                b, g, r, a = view[x * 4], view[x * 4 + 1], view[x * 4 + 2], view[x * 4 + 3]
                r2 = lut[r]
                g2 = lut[g]
                b2 = lut[b]
                if use_gray_mix:
                    gray = int(0.299 * r2 + 0.587 * g2 + 0.114 * b2)
                    r2 = int(gray + (r2 - gray) * sat)
                    g2 = int(gray + (g2 - gray) * sat)
                    b2 = int(gray + (b2 - gray) * sat)
                    r2 = 0 if r2 < 0 else 255 if r2 > 255 else r2
                    g2 = 0 if g2 < 0 else 255 if g2 > 255 else g2
                    b2 = 0 if b2 < 0 else 255 if b2 > 255 else b2
                view[x * 4] = b2
                view[x * 4 + 1] = g2
                view[x * 4 + 2] = r2
        return out

    def _position_image(self, w: int, h: int) -> None:
        px = float(self._cfg.get("pos_x", 50)) / 100.0
        py = float(self._cfg.get("pos_y", 50)) / 100.0
        x = int((self.width() - w) * px)
        y = int((self.height() - h) * py)
        self._img_label.setGeometry(x, y, w, h)
        self._img_label.setPixmap(self._img_label.pixmap())  # keep pixmap

    # ------------------------------------------------------------- events
    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._overlay.setGeometry(self.rect())
        self._view.setGeometry(self.rect())
        from PySide6.QtCore import QSizeF

        self._fit_video()
        self._debounce.start()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        color = self._cfg.get("bg_window", "#101114")

        if self._cfg.get("bg_kind", "color") in ("image", "video") and (
            self._source_pixmap is not None or self._cfg.get("bg_kind") == "video"
        ):
            # photo/video fills the window; widgets render above it
            painter.fillRect(self.rect(), color)
            painter.end()
            return

        # Calm layered wallpaper: vertical depth gradient + one soft accent glow.
        accent = self._cfg.get("accent", "#4F8BFF")
        accent = (accent or "#4F8BFF").lstrip("#")
        if len(accent) == 3:
            accent = "".join(c * 2 for c in accent)
        try:
            ar, ag, ab = int(accent[0:2], 16), int(accent[2:4], 16), int(accent[4:6], 16)
        except (ValueError, IndexError):
            ar, ag, ab = 0x4F, 0x8B, 0xFF

        from PySide6.QtGui import QLinearGradient, QRadialGradient

        base = (color or "#0E1013").lstrip("#")
        if len(base) == 3:
            base = "".join(c * 2 for c in base)
        try:
            br, bg_, bb = int(base[0:2], 16), int(base[2:4], 16), int(base[4:6], 16)
        except (ValueError, IndexError):
            br, bg_, bb = 14, 16, 19

        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0.0, QColor(br, bg_, bb))
        grad.setColorAt(1.0, QColor(max(0, br - 6), max(0, bg_ - 6), max(0, bb - 8)))
        painter.fillRect(self.rect(), grad)

        # one quiet radial glow, top-left (no particles, no noise)
        glow_alpha = 26 if self._cfg.get("mode", "dark") != "light" else 16
        radial = QRadialGradient(self.width() * 0.22, self.height() * 0.08, max(self.width(), self.height()) * 0.75)
        radial.setColorAt(0.0, QColor(ar, ag, ab, glow_alpha))
        radial.setColorAt(1.0, QColor(ar, ag, ab, 0))
        painter.fillRect(self.rect(), radial)
        painter.end()
