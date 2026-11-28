"""Automated smoke test: start the GUI offscreen, exercise pages, close cleanly."""
import os
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ.setdefault("WECH_DM_DATA", r"D:\wech dm\data")
sys.path.insert(0, r"D:\wech dm")

import asyncio

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication


def main() -> int:
    import qasync

    from core import config
    from core.logging import setup_logging

    setup_logging()
    app = QApplication(sys.argv)
    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)
    with loop:
        from app.context import AppContext
        from services.telegram import TelegramService
        from ui.main_window import MainWindow

        ctx = AppContext()
        ctx.telegram = TelegramService(ctx)
        ctx.task_queue.attach_loop(loop)
        from modules.campaigns import runner

        runner.register(ctx)
        window = MainWindow(ctx)
        window.show()
        app.processEvents()

        # Regression check: background image/video preview must never cover UI.
        window._preview_theme({
            "accent": "#8B83FF", "mode": "dark", "bg_kind": "image",
            "bg_path": "", "bg_window": "#0B0C0F", "darkness": 30,
        })
        app.processEvents()
        assert window._body.isVisible()
        assert window.stack.isVisible()
        assert window.sidebar.isVisible()
        assert window.background.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        assert window._body.geometry().intersects(window.background.geometry())
        assert window._body.isVisibleTo(window)
        assert window.header.isVisibleTo(window)

        errors = []
        for key, page in window.pages.items():
            try:
                page.refresh()
            except Exception as exc:
                errors.append(f"{key}: {exc!r}")
        # palette opens
        window._open_palette()
        window.palette.close()
        # theme preview roundtrip
        window._preview_theme({"accent": "#FF0000", "mode": "dark", "bg_kind": "color"})
        # navigate every section
        for key in window.pages:
            window.navigate(key)
            app.processEvents()
            assert window.stack.currentWidget() is window.pages[key]
        window.close()
        if errors:
            print("PAGE ERRORS:")
            for e in errors:
                print(" -", e)
            return 1
        print("GUI smoke test OK —", len(window.pages), "pages exercised")
        return 0


if __name__ == "__main__":
    sys.exit(main())
