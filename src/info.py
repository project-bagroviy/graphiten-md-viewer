#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only

APP_ID = "io.graphiten.mdviewer"
APP_NAME = "Graphiten Midnight Viewer"
APP_VERSION = "1.1.3"

WINDOW_DEFAULT_WIDTH = 920
WINDOW_DEFAULT_HEIGHT = 720
WINDOW_MIN_WIDTH = 360
WINDOW_MIN_HEIGHT = 320

# Text zoom: one index into ZOOM_STEPS; 100% is the middle step.
ZOOM_STEPS = (0.875, 1.0, 1.125, 1.25, 1.5)
ZOOM_DEFAULT_INDEX = 1
# Limits keep pathological input from stalling layout.
MARKDOWN_MAX_BYTES = 1024 * 1024

# Font stacks: GTK resolves the first installed family, so the CSS mirrors GitHub.
FONT_SANS_SCSS = (
    '-apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", '
    "Helvetica, Arial, sans-serif"
)
FONT_MONO_SCSS = (
    'ui-monospace, "SFMono-Regular", "SF Mono", Menlo, Consolas, monospace'
)
BASE_FONT_PX = 17
LINE_HEIGHT = 1.4
HEADING_WEIGHT = 600

MARGIN_X = 24
MARGIN_Y = 18

# Midnight palette (Graphiten 1.0.0).
COLOR_BG = "#13161b"  # window background, 20% darker than #181c22
COLOR_HEADER = "#4a4e53"  # midnight #12151a lightened ~24% toward white
COLOR_ICON = "#ffffff"
COLOR_BORDER = "#8b949e"  # gray border of the zoom popover
COLOR_FG = "#dce1e7"
COLOR_SELECTION = "#1e3a5f"
COLOR_SELECTION_FG = "#dce1e7"
COLOR_ACCENT = "rgba(53, 132, 228, 0.26)"
COLOR_CODE_EDGE = "#cc9463"  # orange accent muted 30% with gray (softer for the eyes)
COLOR_HOVER = "rgba(53, 132, 228, 0.12)"
COLOR_BADGE = "#e6a973"  # brighter badge accent for labels
COLOR_BAR = "#e6a973"    # progress bar fill
COLOR_BAR_TRACK = "#5a6270"  # progress bar empty track (readable on #171b21)
COLOR_COUNTER = "#9aa4b0"  # progress counter (filled/total)
COLOR_MUTED = "#b6bec8"    # widget option text
COLOR_ANSWER = "#9fb6cc"   # widget answer / spoiler text
COLOR_CODE_INLINE = "#1c2128"  # inline code span background
COLOR_CODE_BG = "#1a1e23"  # code card background
COLOR_WIDGET_BG = "#171b21"  # widget / blockquote panel background
COLOR_QUOTE_BAR = "#cc9463"  # blockquote left bar
