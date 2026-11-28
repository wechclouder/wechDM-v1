"""wech DM entry point.

Wires the qasync loop (Telethon + asyncio + Qt on one loop), bootstraps the
database and services, then shows the main window.
"""
from __future__ import annotations

import asyncio
import sys
import traceback

from PySide6.QtWidgets import QApplication, QMessageBox


def main() -> int:
    try:
        import qasync
    except ImportError:
        QMessageBox.critical(None, "wech DM", "qasync is required. Run: pip install -r requirements.txt")
        return 1

    from core import config
    from core.logging import setup_logging

    setup_logging()
    log = __import__("core.logging", fromlist=["get_logger"]).get_logger("main")

    app = QApplication(sys.argv)
    app.setApplicationName(config.APP_NAME)
    app.setOrganizationName("wech")

    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)

    try:
        with loop:
            from app.context import AppContext
            from services.task_queue import TaskQueueService
            from services.telegram import TelegramService
            from ui.main_window import MainWindow

            ctx = AppContext()
            ctx.telegram = TelegramService(ctx)
            ctx.task_queue.attach_loop(loop)
            from modules.campaigns import runner

            runner.register(ctx)

            window = MainWindow(ctx)
            window.show()
            ctx.log_activity("system", f"Application started v{config.APP_VERSION}")
            loop.run_forever()
            return 0
    except Exception:
        log.critical("fatal error:\n%s", traceback.format_exc())
        QMessageBox.critical(None, "wech DM", "Fatal error on startup. See logs for details.")
        return 1
    finally:
        try:
            loop.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
