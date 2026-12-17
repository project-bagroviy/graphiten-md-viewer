#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Line slots: single source of truth for how each Markdown block is laid out.

Duplication between mdparse (block shape) and mdrender (line count per block)
is the main correctness risk of a flat renderer, so every block kind gets an
exact expected line count and tag sequence here.
"""

import os
import sys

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
from gi.repository import Gtk  # noqa: E402

import mdparse  # noqa: E402
import mdrender  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))


def layout(source):
    doc = mdrender.render_markdown(source)
    return [tag for tag, _indent in doc.line_tags], doc


def main():
    cases = (
        ("h1", "# T", ["md-h1"]),
        ("h2", "## T", ["md-h2"]),
        ("h6", "###### T", ["md-h6"]),
        ("paragraph", "text", ["md-plain"]),
        ("two paragraphs", "a\n\nb", ["md-plain", "md-plain"]),
        ("bullet", "- item\n- item2", ["md-list", "md-list"]),
        ("ordered", "1. one\n2. two", ["md-list", "md-list"]),
        ("quote", "> q1\n> q2", ["md-quote", "md-quote"]),
        ("fenced code", "```py\na = 1\nb = 2\n```", ["md-code-badge", "md-code-block", "md-code-block"]),
        ("fenced code, no lang", "```\na = 1\n```", ["md-code-block"]),
        ("indented code", "    a = 1\n    b = 2", ["md-code-block", "md-code-block"]),
        ("rule", "---", ["md-rule"]),
        ("table", "| A | B |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |",
         ["md-table", "md-table", "md-table", "md-table"]),
        ("setext", "T\n===", ["md-h1"]),
    )
    for name, source, expected in cases:
        tags, doc = layout(source)
        check(f"2a {name}: {expected}", tags == expected, f"{tags} ({len(doc.lines)} lines)")

    _, doc = layout("| A | BB |\n|---|---|\n| long | x |\n| y | z |")
    check("2a2 таблица: колонки выровнены по ширине (моно-сетка)",
          doc.line_plain[0] == "A    ┃ BB" and doc.line_plain[2] == "y    ┃ z",
          repr(doc.line_plain[:3]))

    tags, doc = layout("> q\n>\n> - item")
    check("2b цитата с пустой строкой и списком: 3 строки md-quote",
          tags == ["md-quote"] * 3, str(tags))
    check("2c в цитате пустая строка — только полоса",
          doc.line_plain[1] == mdrender.QUOTE_BAR, repr(doc.line_plain[1]))

    tags, doc = layout("> ### h\n>\n> code\n> ```")
    check("2d цитата с множеством строк: по строке на каждую строку цитаты",
          tags == ["md-quote"] * 4, str(tags))
    check("2e в цитате строка с «###» остаётся текстом с маркером",
          doc.line_plain[0] == mdrender.QUOTE_BAR + " ### h", repr(doc.line_plain[0]))

    tags, doc = layout("```\n\n```\n")
    check("2f пустой кодовый блок: одна строка карточки", tags == ["md-code-block"],
          str(tags))
    check("2g пустая строка кода не теряется", doc.line_plain[0] == " ", repr(doc.line_plain))

    tags, doc = layout("- a\n- b\n\n- c\n")
    check("2h два списка подряд — без пустой строки (плотно)",
          tags == ["md-list", "md-list", "md-list"], str(tags))

    _, doc = layout("A\n\nB")
    check("2i абзацы идут без пустой строки (разделяются отступом)",
          doc.line_plain == ["A", "B"], repr(doc.line_plain))

    _, doc = layout("```py\nx = 1\n\n```")
    check("2j пустая строка внутри кода сохраняется",
          doc.line_plain[1:3] == ["x = 1", " "], repr(doc.line_plain))
    check("2j2 бейдж языка над кодом (не линия), под кодом — нет обрезанной рамки",
          doc.line_plain[0].strip() == "py" and not doc.line_plain[0].startswith("─")
          and not any(set(p) <= {"─"} for p in doc.line_plain),
          repr(doc.line_plain[0]))

    # --- widgets: exact line layout for each type -----------------------------
    cases_w = (
        ("quote widget", "--- widget ---\ntype: quote\ntext: hi\n---",
         ["md-widget-head", "md-widget"]),
        ("progress widget", "--- widget ---\ntype: progress\nitems: a | b\ntick: 1\n---",
         ["md-widget-head", "md-widget-item", "md-widget-item", "md-widget-bar"]),
        ("check widget", "--- widget ---\ntype: check\nq: q?\nanswer: [\"a\", \"b\"]\n---",
         ["md-widget-head", "md-widget", "md-widget-opt", "md-widget-opt"]),
        ("task widget", "--- widget ---\ntype: task\ntodo: 1. a 2. b\n---",
         ["md-widget-head", "md-widget-item", "md-widget-item"]),
        ("spoiler widget", "--- widget ---\ntype: spoiler\ntext: q?\nanswer: a\n---",
         ["md-widget-head", "md-widget", "md-widget-ans"]),
        ("unknown widget", "--- widget ---\ntype: nope\n---",
         ["md-widget-head", "md-widget"]),
    )
    for name, source, expected in cases_w:
        tags, _ = layout(source)
        check(f"2n {name}: {expected}", tags == expected, str(tags))

    link_props = mdrender.tag_properties(mdrender.STYLES["md-link"], 16.0)
    check("2k0 md-link не меняет межстрочный интервал (инлайн-тег)",
          "pixels-above-lines" not in link_props and "pixels-below-lines" not in link_props,
          str(link_props))
    props = mdrender.tag_properties(mdrender.STYLES["md-h1"], 16.0)
    check("2k1 заголовок: top/bottom из STYLES применяются (18/6)",
          props["pixels-above-lines"] == 18 and props["pixels-below-lines"] == 6, str(props))
    plain_props = mdrender.tag_properties(mdrender.STYLES["md-plain"], 17.0)
    check("2k2 абзац: отступы 0/8 (плотно, но дышит)",
          plain_props["pixels-above-lines"] == 0 and plain_props["pixels-below-lines"] == 8,
          str(plain_props))

    doc = mdrender.render_markdown("# T\n\n```\ncode\n```", font_px=24.0)
    check("2k font_px сохраняется в документе", doc.font_px == 24.0)
    attrs = mdrender.tag_properties(mdrender.STYLES["md-list"], 24.0)
    check("2l отступы — в px (не масштабируются font_px: иначе 16px давал 384px)",
          attrs["indent"] == 0 and attrs["left-margin"] == 8, str(attrs))

    buf = Gtk.TextBuffer()
    h1 = buf.create_tag("md-h1", scale=2.0, weight=600)
    doc = mdrender.render_markdown("# T\n")
    doc.font_px = 24.0
    doc.ensure_tags(buf)
    check("2m ensure_tags переиспользует существующие теги",
          buf.get_tag_table().lookup("md-h1") is h1 and h1.props.weight == 600)
    del h1

    failure = [name for name, ok, _ in RESULTS if not ok]
    print(f"ИТОГО: {len(RESULTS) - len(failure)}/{len(RESULTS)} PASS")
    return 1 if failure else 0


if __name__ == "__main__":
    sys.exit(main())
