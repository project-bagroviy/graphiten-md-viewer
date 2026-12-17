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
    check("1j подпись ссылки: видна подпись, адрес — в href (как на GitHub)",
          link == '<a href="https://example.com/a?x=1&amp;y=2">подпись</a>', link)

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
          and "Заголовок" in doc.text and "ссылкой" in doc.text)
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
    link_offset = doc.text.index("ссылкой")
    check("1q ссылка подчёркнута и кликабельна (по подписи)",
          "md-link" in {t.props.name for t in buf.get_iter_at_offset(link_offset).get_tags()}
          and doc.links_at(link_offset) == ["https://example.com"],
          str(doc.links_at(link_offset)))
    del table_iter

    font_tags = [t for t in [buf.get_tag_table().lookup(n) for n in mdrender.STYLES] if t is not None]
    h1 = buf.get_tag_table().lookup("md-h1")
    check("1r заголовок H1: масштаб из HEADING_SCALES, вес 600",
          abs(h1.props.scale - mdparse.HEADING_SCALES[1]) < 1e-6
          and h1.props.weight == 600,
          f"scale={h1.props.scale} weight={h1.props.weight}")
    h2 = buf.get_tag_table().lookup("md-h2")
    h3 = buf.get_tag_table().lookup("md-h3")
    check("1r2 иерархия заголовков: H1 > H2 > H3 по размеру",
          h1.props.scale > h2.props.scale > h3.props.scale > 1.0,
          f"h1={h1.props.scale} h2={h2.props.scale} h3={h3.props.scale}")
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
    check("1u4 интерлиньяж плотный: above/below <= 8 px у текста",
          buf.get_tag_table().lookup("md-plain").props.pixels_above_lines <= 8
          and buf.get_tag_table().lookup("md-plain").props.pixels_below_lines <= 8)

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

    # --- widget blocks: YAML keys never reach the document --------------------
    widget_src = (
        "--- widget ---\n"
        "type: quote\n"
        "text: «**Умный** текст»\n"
        "---\n\n"
        "--- widget ---\n"
        "type: progress\n"
        "items: типы | if и сравнения | цикл for\n"
        "tick: 1\n"
        "---\n\n"
        "--- widget ---\n"
        "type: check\n"
        "q: Какой тип у 3.5?\n"
        "answer: [\"float\", \"int\", \"str\"]\n"
        "---\n\n"
        "--- widget ---\n"
        "type: task\n"
        "todo: 1. Запусти. 2. Сверь.\n"
        "---\n\n"
        "--- widget ---\n"
        "type: spoiler\n"
        "text: Что выведет?\n"
        "answer: B — 80 >= 90 ложно\n"
        "---\n"
    )
    wdoc = mdrender.render_markdown(widget_src)
    check("1w8 виджет: служебные ключи не попадают в текст",
          "type:" not in wdoc.text and "tick:" not in wdoc.text
          and "widget" not in wdoc.text and "answer:" not in wdoc.text,
          repr(wdoc.text[:120]))
    check("1w9 виджет quote: текст цитаты с инлайном (<b>)",
          "«<b>Умный</b> текст»" in wdoc.markup and "ЦИТАТА" in wdoc.text)
    check("1w10 виджет progress: чеклист и сегментная шкала по tick",
          "▢ типы" in wdoc.text and "▢ if и сравнения" in wdoc.text
          and "■ □ □   1/3" in wdoc.text, repr(wdoc.text))
    check("1w11 виджет check: вопрос и варианты без JSON-скобок",
          "Какой тип у 3.5?" in wdoc.text and "○ float" in wdoc.text
          and "○ str" in wdoc.text and "[" not in wdoc.text, repr(wdoc.text))
    check("1w12 виджет task: шаги todo разбиты на пункты",
          "▢ 1. Запусти." in wdoc.text and "▢ 2. Сверь." in wdoc.text)
    check("1w13 виджет spoiler: вопрос + ответ под стрелкой",
          "Что выведет?" in wdoc.text and "↳ B — 80 &gt;= 90 ложно" in wdoc.markup)
    check("1w14 виджет-разметка валидна для Pango", pango_valid(wdoc.markup) is None)
    wtags = [t for t, _ in wdoc.line_tags]
    check("1w15 виджет помечен md-widget* тегами, без md-quote",
          all(t.startswith("md-widget") for t in wtags), str(sorted(set(wtags))))

    badw = mdrender.render_markdown("--- widget ---\ntype: unknown\nfoo: bar\n---\n\nafter\n")
    check("1w16 неизвестный виджет: заглушка без YAML, текст после него цел",
          "type:" not in badw.text and "foo:" not in badw.text
          and badw.text.endswith("after") and mdrender.WIDGET_FALLBACK_LINE in badw.text,
          repr(badw.text))
    fencedw = mdrender.render_markdown("```widget\ntype: quote\ntext: «Привет»\n```\n")
    check("1w17 виджет в ```widget-блоке тоже интерпретируется",
          "«Привет»" in fencedw.text and "```" not in fencedw.text
          and "type:" not in fencedw.text, repr(fencedw.text))

    edgew = mdrender.render_markdown(
        "--- widget ---\ntype: quote\ntext: hi\n\n---\n\nafter\n")
    check("1w17b виджет: пустые строки перед закрывающим --- не ломают блок",
          edgew.text == " ЦИТАТА \nhi\nafter", repr(edgew.text))
    emptyw = mdrender.render_markdown("--- widget ---\n---\n\nafter\n")
    check("1w17c пустой виджет: маркеры не утекают в текст",
          "--- widget ---" not in emptyw.text and emptyw.text.endswith("after"),
          repr(emptyw.text))

    # --- regressions from the design pass critic ------------------------------
    wlink = mdrender.render_markdown(
        "--- widget ---\ntype: quote\ntext: «[ссылка](https://e.com)»\n---\n")
    check("1w26 ссылка внутри виджета: подпись, клик, нет <a> в тексте",
          "ссылка" in wlink.text and "<a " not in wlink.text
          and wlink.links_at(wlink.text.index("ссылка")) == ["https://e.com"]
          and "<u>ссылка</u>" in wlink.markup, repr(wlink.text))
    wq = mdrender.render_markdown("--- widget ---\ntype: check\nq: [q](https://e.com)\nanswer: [\"a\"]\n---\n")
    check("1w27 ссылка в вопросе виджета: кликабельна и pango-валидна",
          pango_valid(wq.markup) is None and wq.links_at(wq.text.index("q")) == ["https://e.com"])
    cow = mdrender.render_markdown("--- widget ---\ntype: callout\ntitle: Предупреждение\ntext: Не забудь.\n---\n")
    check("1w28 callout: врезка с заголовком и текстом, без YAML",
          "ВРЕЗКА" in cow.text and "Предупреждение" in cow.text and "Не забудь." in cow.text
          and "type:" not in cow.text, repr(cow.text))
    both = mdrender.render_markdown(
        "--- widget ---\ntype: callout\nq: Q-заголовок\ntitle: T-заголовок\n"
        "answer: A-текст\ntext: X-текст\n---\n")
    check("1w28b callout с обоими ключами: q:/answer: важнее title:/text:, дублей нет",
          both.text == " ВРЕЗКА \nQ-заголовок\nA-текст", repr(both.text))
    wtodo = mdrender.render_markdown("--- widget ---\ntype: task\ntodo: 1. a | 2. b | 3. c\n---\n")
    check("1w29 todo с разделителем |: три пункта без висячего |",
          wtodo.text.count("▢") == 3 and "|" not in wtodo.text, repr(wtodo.text))
    wans = mdrender.render_markdown("--- widget ---\ntype: spoiler\ntext: q?\nanswer: \"B — 90\"\n---\n")
    check("1w30 скалярный ответ в кавычках: кавычки сняты",
          "↳ B — 90" in wans.text and '"' not in wans.text, repr(wans.text))
    weps = mdrender.render_markdown("--- widget ---\ntype: progress\nitems: a | b\ntick: 0\n---\n")
    check("1w31 progress tick=0: пустая сегментная шкала 0/2", "□ □   0/2" in weps.text, repr(weps.text))

    # --- heading hierarchy ----------------------------------------------------
    hdoc = mdrender.render_markdown("# H1\n\n## H2\n\n### H3\n")
    h1t = hdoc.line_tags[0][0]
    h2t = hdoc.line_tags[1][0]
    h3t = hdoc.line_tags[2][0]
    check("1w18 заголовки: отдельные теги H1/H2/H3",
          [h1t, h2t, h3t] == ["md-h1", "md-h2", "md-h3"]
          and mdparse.HEADING_SCALES[1] > mdparse.HEADING_SCALES[2] > mdparse.HEADING_SCALES[3],
          f"{mdparse.HEADING_SCALES}")

    # --- code language badge --------------------------------------------------
    cdoc = mdrender.render_markdown("```python\nx = 1\n```\n")
    check("1w19 код: язык — бейдж (не линия), карточка без обрезанной рамки",
          [t for t, _ in cdoc.line_tags] == ["md-code-badge", "md-code-block"]
          and cdoc.line_plain[0].strip() == "python"
          and not any(set(p) <= {"─"} for p in cdoc.line_plain),
          str(cdoc.line_plain))
    nolang = mdrender.render_markdown("```\nx = 1\n```\n")
    check("1w19b код: бейдж на фоне карточки, отдельной линии-рамки нет",
          "md-code-edge" not in mdrender.STYLES
          and mdrender.STYLES["md-code-badge"].get("background") == mdrender.CODE_BG)
    check("1w20 код без языка: без пустого бейджа",
          [t for t, _ in nolang.line_tags] == ["md-code-block"],
          str([t for t, _ in nolang.line_tags]))

    # --- blockquote: inline markdown and panel background ---------------------
    qdoc = mdrender.render_markdown("> **жирный** и `код` и [ссылка](https://e.com)\n")
    check("1w21 цитата: инлайн-разметка сохранена",
          "<b>жирный</b>" in qdoc.markup and 'font_family="monospace"' in qdoc.markup
          and "<u>ссылка</u>" in qdoc.markup, qdoc.markup)
    qoff = qdoc.text.index("ссылка")
    check("1w22 цитата: ссылка кликабельна", qdoc.links_at(qoff) == ["https://e.com"])
    check("1w23 цитата: собственный фон-панель",
          "background" in mdrender.STYLES["md-quote"])

    # --- link labels ----------------------------------------------------------
    ll = mdrender.render_markdown("[подпись](https://e.com/x) и <https://bare.example/y>\n")
    check("1w24 ссылки: подпись видна, голый URL остаётся URL",
          "подпись" in ll.text and "https://bare.example/y" in ll.text
          and "https://e.com/x" not in ll.text,
          repr(ll.text))
    check("1w25 ссылка-подпись кликабельна по подписи",
          ll.links_at(ll.text.index("подпись")) == ["https://e.com/x"])

    failure = [name for name, ok, _ in RESULTS if not ok]
    print(f"ИТОГО: {len(RESULTS) - len(failure)}/{len(RESULTS)} PASS")
    return 1 if failure else 0


if __name__ == "__main__":
    sys.exit(main())
