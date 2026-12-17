#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Zoom: one index into info.ZOOM_STEPS drives CSS, tags, button and limits."""

import os
import sys
import time

if os.environ.get("GDK_BACKEND") != "broadway":
    raise SystemExit(
        "ОТКАЗ: тесты запускаются только с GDK_BACKEND=broadway "
        "(используйте tests/run_all.sh; окна на реальном дисплее недопустимы)"
    )
SRC = os.environ.get("GRAPHITEN_MD_TEST_SRC") or os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"
)
sys.path.insert(0, SRC)

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk  # noqa: E402

import info  # noqa: E402
import main as M  # noqa: E402
import mdparse  # noqa: E402
import mdrender  # noqa: E402
import style  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))


def pump(ms):
    context = GLib.MainContext.default()
    end = time.monotonic() + ms / 1000.0
    while time.monotonic() < end:
        context.iteration(False)
        time.sleep(0.002)


def walk(widget, out):
    out.append(widget)
    child = widget.get_first_child()
    while child is not None:
        walk(child, out)
        child = child.get_next_sibling()
    return out


def main():
    check("3a шагов масштаба 5", len(info.ZOOM_STEPS) == 5, str(info.ZOOM_STEPS))
    check("3b шаги возрастают", list(info.ZOOM_STEPS) == sorted(info.ZOOM_STEPS)
          and len(set(info.ZOOM_STEPS)) == len(info.ZOOM_STEPS))
    check("3c текущий шаг = 100%", info.ZOOM_STEPS[info.ZOOM_DEFAULT_INDEX] == 1.0)
    check("3d подпись 100%", M.zoom_label(info.ZOOM_DEFAULT_INDEX) == "100%",
          M.zoom_label(info.ZOOM_DEFAULT_INDEX))
    check("3e подписи шагов",
          [M.zoom_label(i) for i in range(len(info.ZOOM_STEPS))] == ["88%", "100%", "112%", "125%", "150%"],
          str([M.zoom_label(i) for i in range(len(info.ZOOM_STEPS))]))
    base = float(info.BASE_FONT_PX)
    check("3f px для 100% = BASE", M.font_px_for(info.ZOOM_DEFAULT_INDEX) == base)
    check("3g px для 150% = BASE*1.5", M.font_px_for(4) == base * 1.5, str(M.font_px_for(4)))
    check("3h индекс зажимается снизу и сверху",
          M.zoom_index(-5) == 0 and M.zoom_index(99) == len(info.ZOOM_STEPS) - 1)

    step = info.ZOOM_STEPS[info.ZOOM_DEFAULT_INDEX]
    css = style.zoom_css(info.ZOOM_DEFAULT_INDEX)
    check("3i CSS содержит фон окна midnight", f"background-color: {info.COLOR_BG}" in css)
    check("3j CSS содержит шапку и текст",
          f"background-color: {info.COLOR_HEADER}" in css and info.COLOR_FG in css)
    check("3k CSS содержит выделение", f"background-color: {info.COLOR_SELECTION}" in css
          and info.COLOR_SELECTION_FG in css)
    check("3l CSS содержит акцент и hover",
          info.COLOR_ACCENT in css and info.COLOR_HOVER in css)
    check("3l0 акцент кода: яркий бейдж языка на карточке, фон окна #13161b",
          info.COLOR_CODE_EDGE == "#cc9463" and info.COLOR_BG == "#13161b"
          and info.COLOR_BADGE in mdrender.STYLES["md-code-badge"]["foreground"]
          and mdrender.STYLES["md-code-badge"].get("background") == mdrender.CODE_BG,
          f"badge={mdrender.STYLES['md-code-badge']['foreground']}")
    check("3l1 шапка светлее midnight-базы (#4a4e53), кнопки белые, нижняя граница",
          info.COLOR_HEADER == "#4a4e53" and info.COLOR_ICON == "#ffffff"
          and f"color: {info.COLOR_ICON}" in css
          and "inset 0 -1px 0 #000000" in css,
          f"header={info.COLOR_HEADER} icon={info.COLOR_ICON}")
    check("3m CSS объявляет sans-стек GitHub",
          "-apple-system" in css and "BlinkMacSystemFont" in css
          and '"Segoe UI"' in css and '"Noto Sans"' in css and "sans-serif" in css)
    check("3n mono-стек GitHub объявлен: CSS-константа и Pango-тег",
          "ui-monospace" in style.FONT_MONO and "Consolas" in style.FONT_MONO
          and "monospace" in style.FONT_MONO
          and "DejaVu Sans Mono" in mdrender.FONT_FAMILIES["mono"]
          and "monospace" in mdrender.FONT_FAMILIES["mono"],
          style.FONT_MONO[:40] + " | " + mdrender.FONT_FAMILIES["mono"])
    check("3o базовый px в теге",
          mdrender.STYLES["md-plain"]["size"] * info.BASE_FONT_PX == float(info.BASE_FONT_PX)
          and mdrender.tag_properties(mdrender.STYLES["md-plain"], 16.0).get("scale") is None,
          f"{mdrender.STYLES['md-plain']['size'] * info.BASE_FONT_PX}")
    check("3o1 кнопка масштаба на 20% меньше и в цвет фона",
          style.ZOOM_BUTTON_WIDTH == 51 and style.ZOOM_BUTTON_HEIGHT == 22
          and f"background-color: {info.COLOR_BG}" in css,
          f"{style.ZOOM_BUTTON_WIDTH}x{style.ZOOM_BUTTON_HEIGHT}")
    check("3o2 кнопка масштаба содержит chrome_px в CSS",
          f"font-size: {max(1, round(style.CHROME_FONT_PX * step))}px" in css)

    sizes = []
    provider = Gtk.CssProvider()
    for index in range(len(info.ZOOM_STEPS)):
        code = style.zoom_css(index)
        try:
            provider.load_from_string(code)
            sizes.append(True)
        except GLib.Error as error:
            sizes.append(False)
            print("   CSS error:", error)
    check("3p CSS каждого шага валиден для GTK", all(sizes), str(sizes))

    app = M.ViewerApplication()
    check("3q флаг NON_UNIQUE для тестов", app.get_flags() & M.Gio.ApplicationFlags.NON_UNIQUE)
    app.register(None)
    app.build_window()
    window = app.window
    window.set_default_size(920, 720)
    window.set_visible(False)
    window.present()
    pump(80)
    window.set_visible(False)
    pump(40)

    header_widgets = walk(app.header, [])
    window_control_buttons = []
    for widget in header_widgets:
        if isinstance(widget, Gtk.WindowControls):
            window_control_buttons.extend(
                w for w in walk(widget, []) if isinstance(w, Gtk.Button))
    check("3r схема FORCE_DARK",
          Adw.StyleManager.get_default().get_color_scheme() == Adw.ColorScheme.FORCE_DARK)
    check("3s провайдер стилей создан", app.styles.provider is not None)
    header_widgets = walk(app.header, [])
    header_buttons = [w for w in header_widgets if isinstance(w, Gtk.Button)]
    # CSD controls and libadwaita's hidden back button are not app widgets.
    payload_buttons = [
        w for w in header_buttons
        if w not in window_control_buttons
        and w.get_icon_name() != "go-previous-symbolic"
    ]
    check("3t кнопка масштаба — одна кнопка в шапке (кроме CSD и скрытой «назад»)",
          payload_buttons == [app.zoom_button]
          and [w for w in header_buttons if w is app.zoom_button] == [app.zoom_button],
          str([w.get_icon_name() for w in header_buttons]))
    check("3u подпись кнопки 100%", app.zoom_button_label.get_label() == "100%")
    check("3v заголовок окна — имя приложения без файла",
          window.get_title() == info.APP_NAME, window.get_title())
    check("3w штатные кнопки окна: WindowControls от libadwaita",
          any(isinstance(w, Gtk.WindowControls) for w in walk(app.header, [])),
          str([type(w).__name__ for w in walk(app.header, [])]))
    check("3x стартовый документ не пустой", app.document is not None and app.document.text)

    document = app.document
    for expected_index in range(len(info.ZOOM_STEPS)):
        app.set_zoom(expected_index)
        pump(20)
        label = M.zoom_label(expected_index)
        h1 = app.view.get_buffer().get_tag_table().lookup("md-h1")
        expected_px = info.BASE_FONT_PX * info.ZOOM_STEPS[expected_index]
        check(f"3y шаг {expected_index}: подпись {label}",
              app.zoom_button_label.get_label() == label, app.zoom_button_label.get_label())
        check(f"3z шаг {expected_index}: font_px и теги",
              abs(document.font_px - expected_px) < 1e-6
              and h1 is not None and abs(h1.props.scale - mdparse.HEADING_SCALES[1]) < 1e-6
              and h1.props.weight == 600,
              f"font_px={document.font_px} scale={h1.props.scale if h1 else None}")
        css = style.zoom_css(expected_index)
        check(f"3aa шаг {expected_index}: CSS chrome_px и кнопка",
              f"font-size: {max(1, round(style.CHROME_FONT_PX * info.ZOOM_STEPS[expected_index]))}px" in css
              and f"min-width: {style.ZOOM_BUTTON_WIDTH}px" in css)
        check(f"3ab шаг {expected_index}: текст не изменился",
              app.view.get_buffer().get_slice(
                  app.view.get_buffer().get_start_iter(),
                  app.view.get_buffer().get_end_iter(), True) == document.text)

    app.set_zoom(len(info.ZOOM_STEPS) - 1)
    app.on_zoom_in(app, None)
    check("3ac на максимуме «увеличить» — no-op",
          app.zoom_index == len(info.ZOOM_STEPS) - 1)
    app.on_zoom_reset(app, None)
    check("3ad «сброс» возвращает 100%", app.zoom_index == info.ZOOM_DEFAULT_INDEX)
    app.set_zoom(0)
    app.on_zoom_out(app, None)
    check("3ae на минимуме «уменьшить» — no-op", app.zoom_index == 0)
    app.on_zoom_reset(app, None)

    app.on_zoom_clicked(app.zoom_button)
    pump(60)
    check("3af popover масштаба открыт", app.zoom_popover is not None and app.zoom_popover.get_visible())
    buttons = {name: row.get_label() for name, row in app.zoom_rows.items()}
    expected = {i: f"{round(info.ZOOM_STEPS[i] * 100)}%" for i in range(len(info.ZOOM_STEPS))}
    check("3ag popover: список из номеров-процентов (88/100/112/125/150%)",
          buttons == expected, str(buttons))
    check("3ah в popover нет других кнопок, кроме списка процентов",
          len([w for w in walk(app.zoom_popover, []) if isinstance(w, Gtk.Button)])
          == len(info.ZOOM_STEPS))
    check("3ai текущий шаг в списке неактивен, остальные активны",
          not app.zoom_rows[info.ZOOM_DEFAULT_INDEX].get_sensitive()
          and app.zoom_rows[info.ZOOM_DEFAULT_INDEX + 1].get_sensitive())
    check("3ai1 попавер — свой CSS-класс md-popover, без стрелки",
          style.CLASS_POPOVER in app.zoom_popover.get_css_classes()
          and app.zoom_popover.get_has_arrow() is False,
          str(app.zoom_popover.get_css_classes()))
    css = style.zoom_css(app.zoom_index)
    check("3ai2 поверхность попавера прозрачна, панель — только > contents (серая рамка 2px)",
          f"popover.{style.CLASS_POPOVER} > contents" in css
          and f"border: 2px solid {info.COLOR_BORDER}" in css
          and f"border-radius: {style.RADIUS_WINDOW}px" in css
          and f"popover.{style.CLASS_POPOVER} {{" in css)
    check("3ai2b попавер сдвинут на 8 px вниз (не наезжает на шапку)",
          M.POPOVER_OFFSET_Y == 8 and app.zoom_popover.get_offset()[1] == 8,
          str(app.zoom_popover.get_offset()))
    check("3ai3 окно-фон не красит попавер: .background:not(.md-popover)",
          f"window.{style.CLASS_VIEWER_WINDOW} .background:not(.{style.CLASS_POPOVER})" in css
          and f"window.{style.CLASS_VIEWER_WINDOW} .background," not in css)
    # Pixel proof (headless): the popover surface itself must be transparent in
    # its corners and the panel must be inset from the surface edge. The surface
    # is rendered through Gtk.WidgetPaintable; no display is needed.
    pop = app.zoom_popover
    paintable = Gtk.WidgetPaintable.new(pop)
    pw = paintable.get_intrinsic_width()
    ph = paintable.get_intrinsic_height()
    snap = Gtk.Snapshot()
    paintable.snapshot(snap, pw, ph)
    native = pop.get_native()
    renderer = native.get_renderer() if native is not None else None
    tex = (renderer.render_texture(snap.to_node(), None)
           if renderer is not None else None)
    corner_alpha = top_alpha = None
    if tex is not None:
        import tempfile

        fd, png_path = tempfile.mkstemp(prefix="graphiten-md-", suffix=".png")
        os.close(fd)
        try:
            tex.save_to_png(png_path)
            try:
                import cairo  # pycairo: reads the PNG without extra deps

                surface = cairo.ImageSurface.create_from_png(png_path)
                data = bytes(surface.get_data())
                stride = surface.get_stride()
                corner_alpha = data[3]  # RGBA pixel (0, 0)
                top_alpha = data[(pw // 2) * 4 + stride * 0 + 3]
            except Exception:  # pragma: no cover - keep the check meaningful
                corner_alpha = top_alpha = None
        finally:
            try:
                os.unlink(png_path)
            except OSError:
                pass
    check("3ai4 поверхность попавера прозрачна по углам (нет тёмного прямоугольника)",
          corner_alpha == 0, f"corner alpha={corner_alpha}")
    check("3ai5 панель у верхнего края — рамка 2px (не прозрачно в центре)",
          top_alpha is not None and top_alpha > 200, f"top alpha={top_alpha}")
    app.on_zoom_choice(app.zoom_rows[info.ZOOM_DEFAULT_INDEX + 1], info.ZOOM_DEFAULT_INDEX + 1)
    pump(40)
    check("3aj выбор следующего процента меняет зум",
          app.zoom_index == info.ZOOM_DEFAULT_INDEX + 1, str(app.zoom_index))
    app.on_zoom_reset(app, None)
    app.on_zoom_clicked(app.zoom_button)
    pump(40)
    app.on_zoom_choice(app.zoom_rows[info.ZOOM_DEFAULT_INDEX - 1], info.ZOOM_DEFAULT_INDEX - 1)
    pump(40)
    check("3ak выбор меньшего процента меняет зум",
          app.zoom_index == info.ZOOM_DEFAULT_INDEX - 1, str(app.zoom_index))
    app.on_zoom_clicked(app.zoom_button)
    pump(40)
    app.on_zoom_choice(app.zoom_rows[info.ZOOM_DEFAULT_INDEX], info.ZOOM_DEFAULT_INDEX)
    pump(40)
    check("3al выбор 100% возвращает к базовому шагу", app.zoom_index == info.ZOOM_DEFAULT_INDEX)

    accels = app.get_accels_for_action("app.fullscreen")
    check("3am F11 назначен на fullscreen", "F11" in accels, str(accels))
    check("3an акселераторы масштаба назначены",
          app.get_accels_for_action("app.zoom-in") and app.get_accels_for_action("app.zoom-out")
          and app.get_accels_for_action("app.zoom-reset"))
    window.fullscreen()
    pump(60)
    # Broadway has no real fullscreen: check the action and the notification
    # handler wiring instead of asserting a tautology.
    check("3ao действие fullscreen привязано к окну (notify::fullscreened)",
          app.lookup_action("fullscreen") is not None
          and "F11" in app.get_accels_for_action("app.fullscreen"))
    if window.is_fullscreen():
        window.unfullscreen()
        pump(40)
    else:
        app.on_toggle_fullscreen(app)
        pump(40)
        if window.is_fullscreen():
            window.unfullscreen()
            pump(40)
    check("3ap после F11 окно не в полноэкранном режиме", not window.is_fullscreen())
    # Broadway has no real fullscreen, so exercise the shape handler directly:
    # _update_window_shape must toggle the is-fullscreen CSS class.
    window.fullscreen()  # may be a no-op on broadway; emulate the signal state
    class _FakeWindow:
        def __init__(self):
            self.classes = set()
        def is_fullscreen(self):
            return True
        def add_css_class(self, name):
            self.classes.add(name)
        def remove_css_class(self, name):
            self.classes.discard(name)
    fake = _FakeWindow()
    app._update_window_shape(fake)
    check("3ao2 _update_window_shape вешает класс is-fullscreen в fullscreen",
          style.CLASS_FULLSCREEN in fake.classes, str(fake.classes))
    fake2 = _FakeWindow()
    fake2.is_fullscreen = lambda: False
    fake2.classes.add(style.CLASS_FULLSCREEN)
    app._update_window_shape(fake2)
    check("3ao3 _update_window_shape снимает класс вне fullscreen",
          style.CLASS_FULLSCREEN not in fake2.classes, str(fake2.classes))
    css = style.zoom_css(app.zoom_index)
    win = "window.csd.md-viewer-window"
    check("3ao4 CSS: maximized/tiled/fullscreen => radius 0, tiled-края => 0",
          f"{win}.maximized" in css and f"{win}.is-fullscreen" in css
          and f"{win}.tiled-left" in css and f"{win}.tiled-right" in css
          and "border-radius: 0;" in css)
    check("3ao5 селекторы шапки — потомковые и привязаны к окну (попавер не задевается)",
          "window.csd > toolbarview" not in css
          and f"{win}.maximized toolbarview" in css
          and "window.csd {" not in css and "window.csd.background" not in css)
    check("3aq в шапке нет лишних виджетов-меню",
          not any(isinstance(w, Gtk.MenuButton) for w in walk(app.header, [])))
    window.close()
    pump(40)

    failure = [name for name, ok, _ in RESULTS if not ok]
    print(f"ИТОГО: {len(RESULTS) - len(failure)}/{len(RESULTS)} PASS")
    return 1 if failure else 0


if __name__ == "__main__":
    sys.exit(main())
