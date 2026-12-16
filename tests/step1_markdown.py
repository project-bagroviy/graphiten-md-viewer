#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Parsing and markup: blocks, inline forms, limits, Pango validity."""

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
gi.require_version("Pango", "1.0")
from gi.repository import Gtk, Pango  # noqa: E402

import info  # noqa: E402
import mdparse  # noqa: E402
import mdrender  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))


def kinds(source):
    return [block["kind"] for block in mdparse.parse(source)]


SAMPLE = """# Заголовок

Параграф с **жирным**, *курсивом*, `кодом`, ~~зачёркнутым~~ и [ссылкой](https://example.com).

- пункт один
- пункт два
  продолжение

1. первый
2. второй

> цитата
> вторая строка

```python
def f(x):
    return x  # <tag> & "q"
```

---
| A | B |
|:--|--:|
| 1 | `2` |
"""


def pango_valid(markup):
    try:
        Pango.parse_markup(markup, -1, "\x00")
    except Exception as error:  # noqa: BLE001
        return f"{type(error).__name__}: {error}"
    return None


def main():
    blocks = mdparse.parse(SAMPLE)
    found = [block["kind"] for block in blocks]
    expected = ["heading", "paragraph", "list_item", "list_item", "list_item",
                "list_item", "quote", "code", "rule", "table"]
    check("1a блоки: заголовок, абзац, списки, цитата, код, разделитель, таблица",
          found == expected, str(found))
    check("1b уровни заголовков", blocks[0]["level"] == 1)
    check("1c нумерация упорядоченного списка",
          [b.get("number") for b in blocks if b.get("list") == "ordered"] == [1, 2])
    check("1d таблица: шапка, выравнивание, строки",
          blocks[-1]["header"] == ["A", "B"] and blocks[-1]["aligns"] == ["left", "right"]
          and blocks[-1]["rows"] == [["1", "`2`"]])

    setext = mdparse.parse("Заголовок\n===\n\nПодзаголовок\n---\n")
    check("1e setext-заголовки",
          [b["level"] for b in setext] == [1, 2], str(setext))

    indented = mdparse.parse("    code line\n    second\n\ntext\n")
    check("1f отступной код", indented[0] == {"kind": "code", "text": "code line\nsecond", "lang": ""})

    inline = mdparse.inline_markup("**ж** *к* `c` ~~з~~ [s](https://e.com) https://bare.example/x.")
    check("1g инлайн: жирный, курсив, код, зачёркнутый",
          "<b>ж</b>" in inline and "<i>к</i>" in inline and "код" not in inline
          and 'font_family="monospace"' in inline and "<s>з</s>" in inline, inline)
    check("1h инлайн: ссылка и голый URL",
          'href="https://e.com"' in inline and 'href="https://bare.example/x"' in inline, inline)
    check("1i сущности не дают тегов",
          "&lt;script&gt;" in mdparse.inline_markup("<script>alert(1)</script>"))

    link = mdparse.inline_markup("[подпись](https://example.com/a?x=1&y=2)")
    check("1j подпись ссылки: текст ссылки вместо подписи (как на GitHub)",
          'href="https://example.com/a?x=1&amp;y=2"' in link
          and link.endswith(">https://example.com/a?x=1&amp;y=2</a>"), link)

    doc = mdrender.render_markdown(SAMPLE)
    tags = {tag for tag, _indent in doc.line_tags}
    check("1k теги блоков в документе",
          {"md-h1", "md-plain", "md-list", "md-quote", "md-code-block",
           "md-rule", "md-table"} <= tags, str(sorted(tags)))
    markup = doc.markup
    error = pango_valid(markup)
    check("1l разметка валидна для Pango", error is None, error or "")
    check("1m текст документа без разметки",
          not ("<a " in doc.text or "<b>" in doc.text)
          and "Заголовок" in doc.text and "https://example.com" in doc.text)
    check("1n код экранирован", "&lt;tag&gt; &amp; \"q\"" in markup)

    buf = Gtk.TextBuffer()
    doc.apply(buf)
    check("1o буфер: текст совпадает",
          buf.get_slice(buf.get_start_iter(), buf.get_end_iter(), True) == doc.text)
    table_iter = buf.get_iter_at_line(0)
    offsets = [0]
    for line in doc.line_plain:
        offsets.append(offsets[-1] + len(line) + 1)
    for index, (tag, _indent) in enumerate(doc.line_tags):
        if index + 1 >= len(offsets) or offsets[index] + len(doc.line_plain[index]) > buf.get_char_count():
            continue
        if not doc.line_plain[index]:
            continue
        found_tags = {t.props.name for t in buf.get_iter_at_offset(offsets[index]).get_tags()}
        if tag not in found_tags:
            check(f"1p тег строки {index} ({tag}) применён", False, str(found_tags))
            break
    else:
        check("1p теги строк применены ко всем строкам", True)
    link_offset = doc.text.index("https://example.com")
    check("1q ссылка подчёркнута и кликабельна",
          "md-link" in {t.props.name for t in buf.get_iter_at_offset(link_offset).get_tags()}
          and doc.links_at(link_offset) == ["https://example.com"],
          str(doc.links_at(link_offset)))
    del table_iter

    font_tags = [t for t in [buf.get_tag_table().lookup(n) for n in mdrender.STYLES] if t is not None]
    h1 = buf.get_tag_table().lookup("md-h1")
    check("1r заголовок H1: масштаб 2.0 и вес 600",
          abs(h1.props.scale - 2.0) < 1e-6 and h1.props.weight == 600,
          f"scale={h1.props.scale} weight={h1.props.weight}")
    check("1s теги блоков созданы", len(font_tags) == len(mdrender.STYLES))
    check("1t шрифт sans объявлен с GitHub-стеком",
          "Noto Sans" in h1.props.family and "sans-serif" in h1.props.family, h1.props.family)
    code_tag = buf.get_tag_table().lookup("md-code-block")
    check("1u код моноширинный", "Mono" in (code_tag.props.family or ""), code_tag.props.family)
    table_tag = buf.get_tag_table().lookup("md-table")
    check("1u2 код в отдельной зоне: фон в таблице стилей + отступ 16 px",
          "background" in mdrender.STYLES["md-code-block"]
          and code_tag.props.left_margin == 16, f"left={code_tag.props.left_margin}")
    check("1u3 таблица: моно + фон + отступ 8 px",
          table_tag is not None and "Mono" in (table_tag.props.family or "")
          and "background" in mdrender.STYLES["md-table"]
          and table_tag.props.left_margin == 8,
          f"family={table_tag.props.family} left={table_tag.props.left_margin}")
    check("1u4 интерлиньяж плотный: above/below <= 6 px у текста",
          buf.get_tag_table().lookup("md-plain").props.pixels_above_lines <= 6
          and buf.get_tag_table().lookup("md-plain").props.pixels_below_lines <= 6)

    big = "x" * (info.MARKDOWN_MAX_BYTES + 10)
    started = time.monotonic()
    blocks = mdparse.parse(big)
    elapsed = (time.monotonic() - started) * 1000
    check("1v файл больше лимита: один абзац без разметки за < 200 мс",
          len(blocks) == 1 and blocks[0]["kind"] == "paragraph" and elapsed < 200,
          f"{elapsed:.0f} мс")

    started = time.monotonic()
    stress = mdrender.render_markdown("`a` " * 4000 + "\n\n<b " * 2000)
    elapsed = (time.monotonic() - started) * 1000
    check("1w стресс-документ (шум `a` и <b): < 1000 мс", elapsed < 1000, f"{elapsed:.0f} мс")
    check("1x стресс-документ валиден для Pango", pango_valid(stress.markup) is None)

    empty = mdrender.render_markdown("")
    check("1y пустой файл: пустой документ", empty.markup == "" and empty.line_tags == [])

    esc = mdrender.render_markdown("a < b & c > d\n")
    check("1z экранирование: '< b & c >' не съедается как тег",
          esc.text == "a < b & c > d", repr(esc.text))
    bt = mdrender.render_markdown("\\`code\\`\n")
    check("1z1 экранированный обратный апостроф: \\`code\\` → `code`, не инлайн-код",
          bt.text == "`code`" and "monospace" not in bt.markup, repr(bt.markup))
    ang = mdrender.render_markdown("\\<https://e.com\\>\n")
    check("1z2 экранированные угловые скобки: ссылка без маркеров \ue000",
          ang.text == "<https://e.com>" and all("\ue000" not in u for u in
              [url for _, _, url in ang.line_links[0]]), repr(ang.text))
    tbl = mdrender.render_markdown("| A | B |\n|---|---|\n| `a|b` | c |\n")
    check("1z3 таблица: | внутри кода не делит ячейку",
          tbl.line_plain[1] == "a|b ┃ c", repr(tbl.line_plain))
    tlink = mdrender.render_markdown("| A | B |\n|---|---|\n| [l](https://e.com) | c |\n")
    urls = [u for _, _, u in tlink.line_links[1]]
    check("1z4 таблица: ссылка кликабельна (span в строке)", urls == ["https://e.com"], str(urls))
    nested = mdrender.render_markdown("- a\n  - b\n    - c\n")
    check("1z2 вложенные списки: три элемента md-list",
          [t for t, _ in nested.line_tags if t != "md-plain"] == ["md-list"] * 3
          and [x for x in nested.line_plain if x] == ["• a", "• b", "• c"],
          str(nested.line_plain))

    wide = mdrender.render_markdown(
        "| A | B | C |\n|---|---|---|\n| " + "word " * 30 + "| b | c |\n")
    rows = [p for i, (t, _) in enumerate(wide.line_tags) if t == "md-table"
            for p in [wide.line_plain[i]]]
    check("1z5 широкие таблицы укладываются в TABLE_MAX_WIDTH",
          rows and max(len(p) for p in rows) <= mdrender.TABLE_MAX_WIDTH,
          f"max={max(len(p) for p in rows) if rows else 0}")
    check("1z6 широкий markdown не режет markup (pango valid)",
          pango_valid(wide.markup) is None)
    wl = mdrender.render_markdown("| A | B |\n|---|---|\n| [l](https://e.com) | " + "x " * 60 + "|\n")
    has = any("https://e.com" in u for spans in wl.line_links for _, _, u in spans)
    check("1z7 ссылка в широкой таблице остаётся кликабельной после переноса", has)

    # --- regressions from the hard review ---
    def _ok(name, source):
        try:
            mdrender.render_markdown(source)
            return True
        except Exception as exc:  # noqa: BLE001
            return f"{type(exc).__name__}: {exc}"
    for name, source in (
        ("D1 link with code label in table", "| A | B |\n|---|---|\n| [`x`](x.md) | y |\n"),
        ("D2 escape inside code", "`a\\|b` `chmod \\+x` `\\d+\\.\\d+`\n"),
        ("D6 user PUA marker", "A\ue0002\ue001B\n"),
    ):
        res = _ok(name, source)
        check(f"1w {name}: рендерится без исключения", res is True, str(res))
    d2 = mdrender.render_markdown("`a\\|b`\n")
    check("1w1 escape в коде — литерал a\\|b (CommonMark: backslash literal)", d2.text == "a\\|b", repr(d2.text))
    d3 = mdrender.render_markdown("| A | B |\n|---|---|\n| **b** | *i* |\n")
    check("1w2 ячейки таблицы сохраняют разметку", "<b>b</b>" in d3.markup and "<i>i</i>" in d3.markup,
          repr(d3.markup[:80]))
    lab = mdrender.render_markdown("[**b**](https://e.com)\n")
    check("1w3 подпись ссылки рендерит markdown (<b>b</b>)", "<b>b</b>" in lab.markup, repr(lab.markup))
    code_in_table = mdrender.render_markdown("| A | B |\n|---|---|\n| `a|b` | c |\n")
    check("1w4 `a|b` в таблице — одна ячейка", code_in_table.line_plain[1] == "a|b ┃ c",
          repr(code_in_table.line_plain))

    long_cell = mdrender.render_markdown(
        "| A | B | C |\n|---|---|---|\n| " + "`" + "x" * 50 + "`" + " | " + "y " * 40 + " | z |\n")
    rows = [long_cell.line_plain[i] for i, (t, _) in enumerate(long_cell.line_tags)
            if t == "md-table"]
    check("1w5 длинный код-атом в таблице укладывается в TABLE_MAX_WIDTH",
          rows and max(len(p) for p in rows) <= mdrender.TABLE_MAX_WIDTH,
          f"max={max(len(p) for p in rows) if rows else 0}")
    check("1w6 длинная таблица с кодом: pango valid", pango_valid(long_cell.markup) is None)
    rx = mdrender.render_markdown("`\\d+\\.\\d+`\n")
    check("1w7 regex в коде сохраняет обратный слэш", rx.text == "\\d+\\.\\d+", repr(rx.text))

    failure = [name for name, ok, _ in RESULTS if not ok]
    print(f"ИТОГО: {len(RESULTS) - len(failure)}/{len(RESULTS)} PASS")
    return 1 if failure else 0


if __name__ == "__main__":
    sys.exit(main())
