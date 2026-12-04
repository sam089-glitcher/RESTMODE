"""Bundled Bebas Neue + Montserrat font loader and typography helpers."""

from __future__ import annotations

import logging
from pathlib import Path

import customtkinter as ctk
import matplotlib
import matplotlib.font_manager as mpl_fm

from config.settings import resource_path

logger = logging.getLogger("restmode.fonts")

FONT_DISPLAY = "Bebas Neue"
FONT_BODY = "Montserrat"

_LOADED = False


def load_bundled_fonts() -> None:
    """Register bundled Bebas Neue and Montserrat TTFs with CustomTkinter and Matplotlib."""
    global _LOADED
    if _LOADED:
        return

    fonts_dir = resource_path("assets/fonts")
    if not fonts_dir.exists():
        fonts_dir = resource_path("fonts")

    if fonts_dir.is_dir():
        for ttf in sorted(fonts_dir.glob("*.ttf")):
            try:
                ctk.FontManager.load_font(str(ttf))
            except Exception as exc:
                logger.warning("CTk font load skipped for %s: %s", ttf.name, exc)
            try:
                mpl_fm.fontManager.addfont(str(ttf))
            except Exception as exc:
                logger.warning("Matplotlib font add skipped for %s: %s", ttf.name, exc)

    matplotlib.rcParams["font.family"] = FONT_BODY
    _LOADED = True


def display_font(size: int) -> ctk.CTkFont:
    """Return Bebas Neue display font for headings, titles, and hero numbers."""
    return ctk.CTkFont(family=FONT_DISPLAY, size=size)


def body_font(size: int, weight: str = "normal") -> ctk.CTkFont:
    """Return Montserrat body font for labels, descriptions, pills, and controls."""
    return ctk.CTkFont(family=FONT_BODY, size=size, weight=weight)
