#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Graphiten Midnight Viewer: one window, one Markdown file, one zoom button."""

import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Pango", "1.0")

from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango

import info
import mdrender
import style

EMPTY_STATE_HINT = (
    "Откройте файл Markdown: Ctrl+O или `graphiten-md-viewer file.md`.\n\n"
    f"Graphiten Midnight Viewer {info.APP_VERSION}\n"
)


def zoom_index(index):
    return max(0, min(index, len(info.ZOOM_STEPS) - 1))


def zoom_label(index):
    return f"{round(info.ZOOM_STEPS[zoom_index(index)] * 100)}%"


def font_px_for(index):
    return info.BASE_FONT_PX * info.ZOOM_STEPS[zoom_index(index)]


def safe_open_uri(uri):
    """Only web and mail links leave the viewer."""
    return uri.lower().startswith(("http://", "https://", "mailto:"))


def read_text_file(path):
    """Read a Markdown file up to info.MARKDOWN_MAX_BYTES (UTF-8, lossy)."""
    with open(path, "rb") as handle:
        data = handle.read(info.MARKDOWN_MAX_BYTES + 1)
    if len(data) > info.MARKDOWN_MAX_BYTES:
        data = data[:info.MARKDOWN_MAX_BYTES]
    # GTK buffers cannot hold NUL; treat it as invalid text like any other.
    return data.decode("utf-8", "replace").replace("\x00", "\ufffd")


POPOVER_OFFSET_Y = 8


class ViewerApplication(Adw.Application):
    def __init__(self, argv=None):
        unique = os.environ.get("GRAPHITEN_MD_UNIQUE", "1") == "1"
        flags = Gio.ApplicationFlags.DEFAULT_FLAGS if unique else Gio.ApplicationFlags.NON_UNIQUE
        flags |= Gio.ApplicationFlags.HANDLES_OPEN
        super().__init__(application_id=info.APP_ID, flags=flags)
        self.window = None
        self.view = None
        self.header = None
        self.title_label = None
        self.zoom_button = None
        self.zoom_button_label = None
        self.zoom_popover = None
        self.zoom_rows = {}
        self.document = None
        self.zoom_index = info.ZOOM_DEFAULT_INDEX
        self.path = None
        self.styles = style.StyleManager()
        argv = list(argv if argv is not None else sys.argv[1:])
        windowed = "--window" in argv
        self.launch_fullscreen = "--fullscreen" in argv
        # Default: the window fills the work area (maximized) so the GNOME top
        # bar stays accessible; --window opens a normal window.
        self.launch_maximized = not windowed and not self.launch_fullscreen
        argv = [a for a in argv if a not in ("--fullscreen", "--window")]
        self.create_action("zoom-in", self.on_zoom_in)
        self.create_action("zoom-out", self.on_zoom_out)
        self.create_action("zoom-reset", self.on_zoom_reset)
        self.create_action("fullscreen", self.on_toggle_fullscreen, ["F11"])
        self.create_action("open-file", self.on_open_file, ["<primary>o"])
        self.create_action("quit", self.on_quit, ["<primary>q"])
        self.set_accels_for_action("app.zoom-in", ["<primary>plus", "<primary>equal", "<primary>KP_Add"])
        self.set_accels_for_action("app.zoom-out", ["<primary>minus", "<primary>KP_Subtract"])
        self.set_accels_for_action("app.zoom-reset", ["<primary>0", "<primary>KP_0"])

    def create_action(self, name, callback, shortcuts=None):
        action = Gio.SimpleAction.new(name, None)
        action.connect("activate", callback)
        self.add_action(action)
        if shortcuts:
            self.set_accels_for_action(f"app.{name}", shortcuts)

    def do_startup(self):
        Adw.Application.do_startup(self)
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        self.styles.apply(self.zoom_index)

    def do_activate(self):
        if self.window is None:
            self.build_window()
        self.window.present()
        self._maybe_maximized()

    def do_open(self, files, _n_files, _hint):
        if self.window is None:
            self.build_window()
        for file in files:
            path = file.get_path()
            if path:
                self.load_path(path)
                break
        self.window.present()
        self._maybe_maximized()

    def build_window(self):
        window = Adw.ApplicationWindow(
            application=self,
            title=info.APP_NAME,
            default_width=info.WINDOW_DEFAULT_WIDTH,
            default_height=info.WINDOW_DEFAULT_HEIGHT,
        )
        window.add_css_class(style.CLASS_VIEWER_WINDOW)
        window.set_size_request(info.WINDOW_MIN_WIDTH, info.WINDOW_MIN_HEIGHT)
        window.connect("close-request", self.on_window_close)
        window.connect("notify::fullscreened", self._update_window_shape)
        window.connect("notify::maximized", self._update_window_shape)
        self.window = window

        title_box = self.build_title_widget()
        self.zoom_button_label = Gtk.Label(label=zoom_label(self.zoom_index))
        self.zoom_button = Gtk.Button(
            tooltip_text="Масштаб текста",
            css_classes=[style.CLASS_ZOOM_BUTTON],
            width_request=style.ZOOM_BUTTON_WIDTH,
            height_request=style.ZOOM_BUTTON_HEIGHT,
            valign=Gtk.Align.CENTER,
            child=self.zoom_button_label,
        )
        self.zoom_button.connect("clicked", self.on_zoom_clicked)

        header = Adw.HeaderBar()
        header.set_title_widget(title_box)
        header.pack_end(self.zoom_button)
        self.header = header

        self.view = Gtk.TextView(
            editable=False,
            cursor_visible=False,
            wrap_mode=Gtk.WrapMode.WORD_CHAR,
            accepts_tab=False,
            vexpand=True,
            hexpand=True,
        )
        self.view.set_left_margin(info.MARGIN_X)
        self.view.set_right_margin(info.MARGIN_X)
        self.view.set_top_margin(info.MARGIN_Y)
        self.view.set_bottom_margin(info.MARGIN_Y)
        self.view.set_pixels_inside_wrap(2)
        self.view.add_css_class(style.CLASS_VIEW)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self.on_view_motion)
        self.view.add_controller(motion)
        click = Gtk.GestureClick()
        click.connect("released", self.on_view_clicked)
        self.view.add_controller(click)

        scrolled = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        scrolled.set_child(self.view)
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)
        toolbar.set_content(scrolled)
        window.set_content(toolbar)
        self.show_source(EMPTY_STATE_HINT, title=info.APP_NAME, source="")

    def build_title_widget(self):
        title_label = Gtk.Label(label=info.APP_NAME, css_classes=["title"],
                                ellipsize=Pango.EllipsizeMode.MIDDLE)
        self.title_label = title_label
        return title_label

    def show_source(self, text, title, source):
        self.document = mdrender.render_markdown(text, font_px_for(self.zoom_index))
        self.document.apply(self.view.get_buffer())
        self.title_label.set_label(title)
        self.title_label.set_tooltip_text(source or None)
        self.window.set_title(title)

    def load_path(self, path):
        try:
            text = read_text_file(path)
        except OSError as error:
            name = os.path.basename(path) or path
            message = (f"Не удалось открыть файл:\n\n`{path}`\n\n"
                       f"{error.strerror or error}\n")
            self.show_source(message, title=name, source="")
            self.path = None
            return False
        self.path = path
        name = os.path.basename(path) or path
        self.show_source(text, title=name, source=path)
        self.view.get_buffer().place_cursor(self.view.get_buffer().get_start_iter())
        return True

    def apply_style(self):
        if not self.styles.apply(self.zoom_index):
            return
        if self.document is not None:
            self.document.font_px = font_px_for(self.zoom_index)
            self.document.apply(self.view.get_buffer())
        if self.zoom_button_label is not None:
            self.zoom_button_label.set_label(zoom_label(self.zoom_index))
        self.update_zoom_rows()

    def set_zoom(self, index):
        index = zoom_index(index)
        if index == self.zoom_index:
            return
        self.zoom_index = index
        self.apply_style()

    def on_zoom_in(self, *_args):
        self.set_zoom(self.zoom_index + 1)

    def on_zoom_out(self, *_args):
        self.set_zoom(self.zoom_index - 1)

    def on_zoom_reset(self, *_args):
        self.set_zoom(info.ZOOM_DEFAULT_INDEX)

    def on_zoom_clicked(self, _button):
        if self.zoom_popover is None:
            self.build_zoom_popover()
        self.zoom_popover.popup()

    def build_zoom_popover(self):
        """One dropdown list of zoom percentages (no +/- buttons)."""
        popover = Gtk.Popover()
        # Own class: keeps the window's `.background` rule from painting the
        # popover's surface (see style.py), and scopes the popover CSS.
        popover.add_css_class(style.CLASS_POPOVER)
        popover.set_has_arrow(False)
        popover.set_parent(self.zoom_button)
        # Drop the panel 8 px below the button so it never overlaps the header.
        popover.set_offset(0, POPOVER_OFFSET_Y)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.set_margin_top(6)
        box.set_margin_bottom(6)
        box.set_margin_start(6)
        box.set_margin_end(6)
        self.zoom_rows = {}
        for index in range(len(info.ZOOM_STEPS)):
            row = Gtk.Button(label=zoom_label(index), css_classes=[style.CLASS_POPOVER_ROW])
            row.connect("clicked", self.on_zoom_choice, index)
            box.append(row)
            self.zoom_rows[index] = row
        popover.set_child(box)
        self.zoom_popover = popover
        self.update_zoom_rows()

    def on_zoom_choice(self, _row, index):
        self.set_zoom(index)
        if self.zoom_popover is not None:
            self.zoom_popover.popdown()

    def update_zoom_rows(self):
        """Mark the current step in the list (disabled look for the active one)."""
        for index, row in self.zoom_rows.items():
            row.set_sensitive(index != self.zoom_index)

    def _maybe_maximized(self):
        # Maximized (not fullscreen): the window fills the work area and the
        # GNOME Shell top bar stays visible.
        if self.window is None:
            return
        if self.launch_fullscreen:
            self.window.fullscreen()
        elif self.launch_maximized:
            self.window.maximize()

    def _update_window_shape(self, window, _pspec=None):
        """Rounded corners with CSD; squared when fullscreen, tiled or maximized."""
        if window.is_fullscreen():
            window.add_css_class(style.CLASS_FULLSCREEN)
        else:
            window.remove_css_class(style.CLASS_FULLSCREEN)

    def on_toggle_fullscreen(self, *_args):
        if self.window.is_fullscreen():
            self.window.unfullscreen()
        else:
            self.window.fullscreen()

    def on_window_close(self, *_args):
        if self.zoom_popover is not None:
            self.zoom_popover.unparent()
            self.zoom_popover = None
        return False

    def on_open_file(self, *_args):
        dialog = Gtk.FileDialog(title="Открыть файл Markdown")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        markdown_filter = Gtk.FileFilter(name="Markdown")
        markdown_filter.add_pattern("*.md")
        markdown_filter.add_pattern("*.markdown")
        filters.append(markdown_filter)
        all_filter = Gtk.FileFilter(name="Все файлы")
        all_filter.add_pattern("*")
        filters.append(all_filter)
        dialog.set_filters(filters)
        dialog.set_default_filter(markdown_filter)
        dialog.open(self.window, None, self.on_open_file_done)

    def on_open_file_done(self, dialog, result):
        try:
            file = dialog.open_finish(result)
        except GLib.Error:
            return
        path = file.get_path()
        if path:
            self.load_path(path)

    def on_quit(self, *_args):
        self.quit()

    def link_at(self, view, x, y):
        _ok, txt_iter, _trailing = view.get_iter_at_location(x, y)
        if txt_iter is None or self.document is None:
            return None
        urls = self.document.links_at(txt_iter.get_offset())
        return urls[0] if urls else None

    def on_view_motion(self, _controller, x, y):
        url = self.link_at(self.view, x, y)
        self.view.set_cursor_from_name("pointer" if url else "text")
        self.view.set_tooltip_text(url)

    def on_view_clicked(self, _gesture, _n_press, x, y):
        url = self.link_at(self.view, x, y)
        if url and safe_open_uri(url):
            try:
                Gtk.show_uri(self.window, url, Gdk.CURRENT_TIME)
            except GLib.Error:
                pass


def main():
    argv = [arg for arg in sys.argv if arg not in ("--fullscreen", "--window")]
    app = ViewerApplication(argv)
    return app.run(argv)


if __name__ == "__main__":
    sys.exit(main())
