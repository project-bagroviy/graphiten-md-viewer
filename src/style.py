#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Midnight style: one stylesheet, regenerated whenever the zoom changes.

The zoom is a single index into info.ZOOM_STEPS; ``zoom_css(index)`` derives
every size in the sheet from info.BASE_FONT_PX. Widgets that render text
through CSS (header title, buttons) grow with the step; the document text is
Pango text in the view, so its size comes from the md-* TextTags instead.

Font stacks follow GitHub markdown. GTK4's CSS parser keeps comma-separated
lists and picks the first installed family; Pango's mark-up attribute takes
only one family, so mdrender passes the first Linux-resolving family and
GTK's own fallback covers the rest.
"""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")

from gi.repository import Gdk, Gtk

import info

CLASS_VIEWER_WINDOW = "md-viewer-window"
CLASS_VIEW = "md-view"
CLASS_ZOOM_BUTTON = "md-zoom-button"
CLASS_POPOVER = "md-popover"
CLASS_POPOVER_ROW = "md-popover-row"
CLASS_FULLSCREEN = "is-fullscreen"

FONT_SANS = info.FONT_SANS_SCSS
FONT_MONO = info.FONT_MONO_SCSS


RADIUS_WINDOW = 12
RADIUS_ROW = 8
# Thin header, like Graphiten 1.2.3 toolbar_size=small (28 px, buttons 20 px).
HEADER_HEIGHT = 28
HEADER_BUTTON = 20
HEADER_WC_PAD = 2
CHROME_FONT_PX = 12
ZOOM_BUTTON_WIDTH = 51
ZOOM_BUTTON_HEIGHT = 22


def _header_css(chrome_px):
    return f"""
headerbar {{
    background-color: {info.COLOR_HEADER};
    color: {info.COLOR_FG};
    font-family: {FONT_SANS};
    min-height: {HEADER_HEIGHT}px;
    box-shadow: inset 0 -1px 0 #000000, inset 0 1px 0 rgba(255, 255, 255, 0.06);
}}
headerbar > windowhandle > box {{
    padding-top: 0;
    padding-bottom: 0;
}}
headerbar .title, headerbar .subtitle {{
    color: {info.COLOR_FG};
    font-family: {FONT_SANS};
}}
headerbar .title {{
    font-size: {chrome_px}px;
    font-weight: 600;
}}
headerbar button {{
    min-width: {HEADER_BUTTON}px;
    min-height: {HEADER_BUTTON}px;
    padding: 2px 4px;
    border-radius: {RADIUS_ROW}px;
}}
headerbar windowcontrols > button {{
    min-height: {HEADER_BUTTON}px;
    min-width: {HEADER_BUTTON}px;
    padding: {HEADER_WC_PAD}px;
    color: {info.COLOR_ICON};
}}
headerbar windowcontrols > button > image {{
    padding: {HEADER_WC_PAD}px;
    color: {info.COLOR_ICON};
}}
headerbar windowcontrols > button:hover {{
    background-color: {info.COLOR_HOVER};
}}
headerbar windowcontrols > button:active {{
    background-color: {info.COLOR_ACCENT};
}}
headerbar button.{CLASS_ZOOM_BUTTON} {{
    min-width: {ZOOM_BUTTON_WIDTH}px;
    min-height: {ZOOM_BUTTON_HEIGHT}px;
    padding: 0;
    font-family: {FONT_SANS};
    font-size: {chrome_px}px;
    font-weight: 600;
    color: {info.COLOR_ICON};
    background-color: {info.COLOR_BG};
    border-radius: {RADIUS_ROW}px;
}}
headerbar button.{CLASS_ZOOM_BUTTON}:hover {{
    background-color: {info.COLOR_HOVER};
}}
headerbar button.{CLASS_ZOOM_BUTTON}:active {{
    background-color: {info.COLOR_ACCENT};
}}
/* Zoom popover. Gtk.Popover is a Gtk.Native with its own GdkPopup surface,
   and its widget always carries the `background` class. Un-scoped
   `window.<window> .background {{ background-color: ... }}` (above) matched
   that popover node as well - the popover is a CSS descendant of the window -
   and painted the whole popup surface with the window background: the dark
   rectangle behind the rounded panel. `:not(.md-popover)` keeps the window
   rules off the popover; the popover surface itself is transparent and only
   `> contents` draws the rounded, 2px-white-bordered panel. The arrow is
   turned off in code (set_has_arrow(False)), so no arrow rule is needed. */
popover.{CLASS_POPOVER} {{
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
}}
popover.{CLASS_POPOVER} > contents {{
    background-color: {info.COLOR_BG};
    color: {info.COLOR_FG};
    border-radius: {RADIUS_WINDOW}px;
    border: 2px solid {info.COLOR_BORDER};
    background-clip: padding-box;
    box-shadow: none;
    padding: 8px;
}}
popover.{CLASS_POPOVER} > arrow {{
    background-color: transparent;
    border: none;
    box-shadow: none;
}}
popover.{CLASS_POPOVER} button.{CLASS_POPOVER_ROW} {{
    background-color: transparent;
    background-image: none;
    color: {info.COLOR_FG};
    font-family: {FONT_SANS};
    font-size: {chrome_px}px;
    border: none;
    box-shadow: none;
    border-radius: {RADIUS_ROW}px;
    padding: 6px 12px;
}}
popover.{CLASS_POPOVER} button.{CLASS_POPOVER_ROW}:hover {{
    background-color: {info.COLOR_HOVER};
}}
popover.{CLASS_POPOVER} button.{CLASS_POPOVER_ROW}:active {{
    background-color: {info.COLOR_ACCENT};
}}
/* The current zoom step stays readable but quiet: a soft highlight instead of
   the default disabled (30% opacity) look, and it never shows a filled bar. */
popover.{CLASS_POPOVER} button.{CLASS_POPOVER_ROW}:disabled {{
    background-color: transparent;
    color: {info.COLOR_FG};
    opacity: 0.55;
}}
"""


def _document_css(doc_px):
    return f"""
/* `.background:not(.md-popover)`: a Gtk.Popover is a CSS descendant of the
   window and always carries the `background` class; this rule must not paint
   the popover's own (popup) surface, only the window's background nodes. */
window.{CLASS_VIEWER_WINDOW},
window.{CLASS_VIEWER_WINDOW} .background:not(.{CLASS_POPOVER}),
window.{CLASS_VIEWER_WINDOW} > toolbarview {{
    background-color: {info.COLOR_BG};
    color: {info.COLOR_FG};
}}
window.{CLASS_VIEWER_WINDOW} textview,
window.{CLASS_VIEWER_WINDOW} textview > text {{
    font-family: {FONT_SANS};
    background-color: transparent;
    color: {info.COLOR_FG};
    font-size: {doc_px}px;
}}
window.{CLASS_VIEWER_WINDOW} textview text selection {{
    background-color: {info.COLOR_SELECTION};
    color: {info.COLOR_SELECTION_FG};
}}
/* Document fonts live in md-* TextTags (see mdrender); CSS text properties
   do not reach Pango data inserted into a text view. */
scrolledwindow,
scrolledwindow > viewport,
scrollbar {{
    background-color: transparent;
}}
scrolledwindow>viewport>scrollbar,
scrollbar slider {{
    border-radius: 999px;
}}
scrollbar slider {{
    background-color: {info.COLOR_ACCENT};
    min-width: 6px;
    min-height: 6px;
}}
scrollbar slider:hover {{
    background-color: {info.COLOR_ACCENT};
}}
"""


def window_css():
    """Window corners: rounded with CSD; square when maximized/fullscreen/tiled.

    All selectors are scoped to ``window.md-viewer-window``: the zoom popover
    is a CSS descendant of the window and carries the `.background` class, so
    unscoped `window.csd` / `.background` rules painted the popup surface too.
    """
    radius = f"{RADIUS_WINDOW}px"
    win = f"window.csd.{CLASS_VIEWER_WINDOW}"
    hb = "toolbarview > .top-bar > windowhandle > box > headerbar"
    return f"""
{win} {{
    border-radius: {radius};
}}
{win}.background,
{win} toolbarview,
{win} toolbarview > .top-bar {{
    border-radius: {radius};
}}
{win} {hb},
{win} toolbarview > .top-bar {{
    border-bottom-left-radius: 0;
    border-bottom-right-radius: 0;
}}
{win} {hb} {{
    border-top-left-radius: {radius};
    border-top-right-radius: {radius};
}}
/* Maximized: no corners, the window touches the screen edges. */
{win}.maximized,
{win}.maximized.background,
{win}.maximized toolbarview,
{win}.maximized toolbarview > .top-bar,
{win}.maximized {hb} {{
    border-radius: 0;
}}
/* Tiled: corners only on the free sides. */
{win}.tiled,
{win}.tiled.background,
{win}.tiled toolbarview,
{win}.tiled toolbarview > .top-bar {{
    border-radius: {radius};
}}
{win}.tiled {hb} {{
    border-top-left-radius: {radius};
    border-top-right-radius: {radius};
    border-bottom-left-radius: 0;
    border-bottom-right-radius: 0;
}}
/* GTK adds tiled-top/bottom/left/right for the snapped edges: square those. */
{win}.tiled-left,
{win}.tiled-left.background,
{win}.tiled-left toolbarview,
{win}.tiled-left toolbarview > .top-bar,
{win}.tiled-left {hb} {{
    border-top-left-radius: 0;
    border-bottom-left-radius: 0;
}}
{win}.tiled-right,
{win}.tiled-right.background,
{win}.tiled-right toolbarview,
{win}.tiled-right toolbarview > .top-bar,
{win}.tiled-right {hb} {{
    border-top-right-radius: 0;
    border-bottom-right-radius: 0;
}}
{win}.tiled-top,
{win}.tiled-top.background,
{win}.tiled-top toolbarview,
{win}.tiled-top toolbarview > .top-bar,
{win}.tiled-top {hb} {{
    border-top-left-radius: 0;
    border-top-right-radius: 0;
}}
{win}.tiled-bottom,
{win}.tiled-bottom.background,
{win}.tiled-bottom toolbarview,
{win}.tiled-bottom toolbarview > .top-bar,
{win}.tiled-bottom {hb} {{
    border-bottom-left-radius: 0;
    border-bottom-right-radius: 0;
}}
/* Fullscreen: no corners at all (the desktop would show through them). */
{win}.is-fullscreen,
{win}.is-fullscreen.background,
{win}.is-fullscreen toolbarview,
{win}.is-fullscreen toolbarview > .top-bar,
{win}.is-fullscreen {hb} {{
    border-radius: 0;
}}
"""


def zoom_css(index):
    """Stylesheet for one zoom step; ``index`` is clamped to the table."""
    step = info.ZOOM_STEPS[max(0, min(index, len(info.ZOOM_STEPS) - 1))]
    chrome_px = max(1, round(CHROME_FONT_PX * step))
    return _document_css(round(info.BASE_FONT_PX * step)) + _header_css(chrome_px) + window_css()


class StyleManager:
    """Owns the single application CSS provider and swaps its content."""

    def __init__(self):
        self.provider = None
        self.index = None

    def apply(self, index):
        display = Gdk.Display.get_default()
        if display is None:
            return False
        if self.provider is None:
            self.provider = Gtk.CssProvider()
            Gtk.StyleContext.add_provider_for_display(
                display,
                self.provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )
        self.provider.load_from_string(zoom_css(index))
        self.index = index
        return True
