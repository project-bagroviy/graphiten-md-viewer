#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Opening files: CLI path, missing file, encodings, limits, links, title."""

import os
import sys
import tempfile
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
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

import info  # noqa: E402
import main as M  # noqa: E402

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


def buffer_text(view):
    buffer = view.get_buffer()
    return buffer.get_slice(buffer.get_start_iter(), buffer.get_end_iter(), True)


def main():
    app = M.ViewerApplication()
    app.register(None)
    app.build_window()
    window = app.window
    window.set_default_size(920, 720)
    window.set_visible(False)
    window.present()
    pump(80)
    window.set_visible(False)
    pump(40)

    work = tempfile.mkdtemp(prefix="graphiten-md-file-")
    try:
        sample = os.path.join(work, "Заметка про Graphiten.md")
        with open(sample, "w", encoding="utf-8") as handle:
            handle.write("# Привет\n\nТекст **жирный** и [ссылка](https://example.com).\n")

        check("4a стартовое состояние: подсказка и имя приложения",
              app.path is None and app.title_label.get_label() == info.APP_NAME
              and "Откройте файл" in buffer_text(app.view))
        check("4a2 версия 1.1.3 в подсказке и info.APP_VERSION",
              info.APP_VERSION == "1.1.3"
              and f"{info.APP_NAME} {info.APP_VERSION}" in buffer_text(app.view))

        ok = app.load_path(sample)
        pump(30)
        check("4b файл открыт", ok and app.path == sample)
        check("4c заголовок окна = имя файла без каталога",
              window.get_title() == "Заметка про Graphiten.md", window.get_title())
        check("4d подпись title-виджета", app.title_label.get_label() == "Заметка про Graphiten.md")
        check("4e путь — в тултипе заголовка (шапка в одну строку)",
              app.title_label.get_tooltip_text() == sample)
        text = buffer_text(app.view)
        check("4f markdown отрендерен: заголовок без «#»", "Привет" in text and "# Привет" not in text,
              text[:60])
        check("4g inline-разметка: жирный/курсив сняты", "жирный" in text and "**" not in text)
        check("4h ссылка: видна подпись, адрес в span (tooltip/клик)",
              "ссылка" in text and "https://example.com" not in text
              and app.document.links_at(app.document.text.find("ссылка")) == ["https://example.com"])
        offset = app.document.text.find("ссылка")
        buffer = app.view.get_buffer()
        tags = {tag.props.name for tag in buffer.get_iter_at_offset(offset).get_tags()}
        check("4i тег md-link на ссылке", "md-link" in tags, str(tags))
        check("4j после открытия курсор в начале",
              buffer.get_iter_at_mark(buffer.get_insert()).get_offset() == 0)

        wpath = os.path.join(work, "виджет.md")
        with open(wpath, "w", encoding="utf-8") as handle:
            handle.write("--- widget ---\ntype: quote\ntext: «[открой](https://example.com)»\n---\n")
        app.load_path(wpath)
        pump(20)
        wtext = buffer_text(app.view)
        check("4j1 файл с виджетом-ссылкой: буфер не пуст, ссылка кликабельна",
              "открой" in wtext and "ЦИТАТА" in wtext
              and app.document.links_at(wtext.index("открой")) == ["https://example.com"]
              and "<a " not in wtext, repr(wtext[:60]))
        app.load_path(sample)
        pump(20)

        missing = os.path.join(work, "нет-такого.md")
        ok = app.load_path(missing)
        pump(30)
        check("4k отсутствующий файл: не падает, сообщение и имя в заголовке",
              ok is False and "Не удалось открыть файл" in buffer_text(app.view)
              and window.get_title() == "нет-такого.md"
              and not app.title_label.get_tooltip_text())
        check("4l путь сбрасывается после ошибки", app.path is None)
        check("4m по умолчанию окно развёрнуто (maximize, панель GNOME видна); --window — обычное, --fullscreen — полный экран",
              M.ViewerApplication([]).launch_maximized is True
              and M.ViewerApplication([]).launch_fullscreen is False
              and M.ViewerApplication(["--window"]).launch_maximized is False
              and M.ViewerApplication(["--fullscreen"]).launch_fullscreen is True
              and M.ViewerApplication(["--fullscreen"]).launch_maximized is False)

        binary = os.path.join(work, "бинарный.md")
        with open(binary, "wb") as handle:
            handle.write(b"# \xff\xfe\x00 bad bytes\n\x80\x81 text\n")
        ok = app.load_path(binary)
        pump(30)
        check("4m не-UTF-8: открывается с заменой символов",
              ok and "\ufffd" in buffer_text(app.view) and "text" in buffer_text(app.view))

        empty = os.path.join(work, "пустой.md")
        open(empty, "w", encoding="utf-8").close()
        ok = app.load_path(empty)
        pump(30)
        check("4n пустой файл: окно открывается, буфер пуст",
              ok and buffer_text(app.view) == "" and window.get_title() == "пустой.md")

        huge = os.path.join(work, "большой.md")
        with open(huge, "w", encoding="utf-8") as handle:
            handle.write("# Start\n\n" + ("абв " * 300000) + "\nend-marker\n")
        started = time.monotonic()
        ok = app.load_path(huge)
        elapsed = (time.monotonic() - started) * 1000
        pump(30)
        check("4o файл больше лимита: обрезан, быстрый (< 1500 мс), без падения",
              ok and elapsed < 1500 and len(buffer_text(app.view)) <= info.MARKDOWN_MAX_BYTES + 1024,
              f"{elapsed:.0f} мс, {len(buffer_text(app.view))} символов")

        upper = os.path.join(work, "ВТОРOЙ.MD")
        with open(upper, "w", encoding="utf-8") as handle:
            handle.write("## Второй\n")
        file = Gio.File.new_for_path(upper)
        app.do_open([file], 1, "")
        pump(30)
        check("4p do_open (командная строка / HANDLES_OPEN) открывает файл",
              app.path == upper and "Второй" in buffer_text(app.view)
              and window.get_title() == "ВТОРOЙ.MD")

        check("4q приложение помечено HANDLES_OPEN",
              bool(app.get_flags() & Gio.ApplicationFlags.HANDLES_OPEN))
        check("4r имя файла с пробелами и кириллицей в заголовке",
              window.get_title() == "Заметка про Graphiten.md" or window.get_title() == "ВТОРOЙ.MD")

        # Zoom must survive opening another file and keep the same font size.
        app.set_zoom(len(info.ZOOM_STEPS) - 1)
        pump(20)
        app.load_path(sample)
        pump(30)
        h1 = app.view.get_buffer().get_tag_table().lookup("md-h1")
        check("4s масштаб сохраняется при открытии нового файла",
              app.zoom_index == len(info.ZOOM_STEPS) - 1
              and abs(app.document.font_px - info.BASE_FONT_PX * info.ZOOM_STEPS[-1]) < 1e-6
              and h1.props.weight == 600
              and app.zoom_button_label.get_label() == "150%")
        app.on_zoom_reset(app, None)

        check("4t заголовок окна не содержит путь",
              os.sep not in window.get_title() or window.get_title() == os.path.basename(window.get_title()))
        check("4u ссылки открываются только http/https/mailto",
              M.safe_open_uri("https://example.com") and M.safe_open_uri("mailto:a@b.c")
              and not M.safe_open_uri("file:///etc/passwd")
              and not M.safe_open_uri("javascript:alert(1)"))
        check("4v read_text_file читает UTF-8",
              M.read_text_file(sample).startswith("# Привет"))
    finally:
        import shutil

        shutil.rmtree(work, ignore_errors=True)
    window.close()
    pump(40)

    failure = [name for name, ok, _ in RESULTS if not ok]
    print(f"ИТОГО: {len(RESULTS) - len(failure)}/{len(RESULTS)} PASS")
    return 1 if failure else 0


if __name__ == "__main__":
    sys.exit(main())
