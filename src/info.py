#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only

APP_ID = "io.graphiten.mdviewer"
APP_NAME = "Graphiten Midnight Viewer"
APP_VERSION = "1.0.0"
APP_DESKTOP_NAME = APP_ID + ".desktop"

WINDOW_DEFAULT_WIDTH = 920
WINDOW_DEFAULT_HEIGHT = 720
WINDOW_MIN_WIDTH = 360
WINDOW_MIN_HEIGHT = 320

# Text zoom: one index into ZOOM_STEPS; 100% is the middle step.
ZOOM_STEPS = (0.875, 1.0, 1.125, 1.25, 1.5)
ZOOM_DEFAULT_INDEX = 1
ZOOM_LABEL = "100%"

# Limits keep pathological input from stalling layout.
MARKDOWN_MAX_BYTES = 1024 * 1024
MARKDOWN_MAX_TAGS = 4000

# Font stacks: GTK resolves the first installed family, so the CSS mirrors GitHub.
FONT_SANS_SCSS = (
    '-apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", '
    "Helvetica, Arial, sans-serif"
)
FONT_MONO_SCSS = (
    'ui-monospace, "SFMono-Regular", "SF Mono", Menlo, Consolas, monospace'
)
BASE_FONT_PX = 16
LINE_HEIGHT = 1.5
HEADING_WEIGHT = 600

PAGE_MAX_WIDTH = 820
MARGIN_X = 32
MARGIN_Y = 28

# Midnight palette (Graphiten 1.0.0).
COLOR_BG = "#050608"
COLOR_HEADER = "#12151a"
COLOR_FG = "#dce1e7"
COLOR_SELECTION = "#1e3a5f"
COLOR_SELECTION_FG = "#dce1e7"
COLOR_ACCENT = "rgba(53, 132, 228, 0.26)"
COLOR_HOVER = "rgba(53, 132, 228, 0.12)"
COLOR_LINK = "#58a6ff"
