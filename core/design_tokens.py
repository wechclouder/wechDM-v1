"""Single source of truth for the wech DM visual language.

Widgets should use semantic tokens instead of inventing their own colors.
The QSS builder consumes theme values and falls back to these tokens.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DesignTokens:
    background: str = "#0B0C0F"
    sidebar: str = "#0E1014"
    panel: str = "#13161B"
    panel_secondary: str = "#181C22"
    border: str = "#252A32"
    text: str = "#F1F3F5"
    text_secondary: str = "#9299A5"
    text_muted: str = "#626B78"
    accent: str = "#8B83FF"
    success: str = "#36B37E"
    warning: str = "#E5AE55"
    error: str = "#E15B64"
    radius_small: int = 6
    radius_medium: int = 8
    radius_large: int = 10
    space_1: int = 4
    space_2: int = 8
    space_3: int = 12
    space_4: int = 16
    space_5: int = 24


TOKENS = DesignTokens()
