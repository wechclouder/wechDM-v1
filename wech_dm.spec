# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for wech DM (Windows, onedir)."""
from pathlib import Path

ROOT = Path(SPECPATH)  # noqa: F821

icon = ROOT / "ui" / "assets" / "icon.ico"

a = Analysis(
    ["main.py"],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(ROOT / "alembic.ini"), "."),
        (str(ROOT / "migrations"), "migrations"),
        (str(ROOT / "plugins"), "plugins"),
    ] + ([(str(icon), "ui/assets")] if icon.exists() else []),
    hiddenimports=["qasync", "telethon", "sqlalchemy", "alembic", "pydantic"],
    excludes=["tkinter", "unittest", "pydoc_data"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="wech DM",
    icon=str(icon) if icon.exists() else None,
    console=False,
    disable_windowed_traceback=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    name="wech DM",
)
