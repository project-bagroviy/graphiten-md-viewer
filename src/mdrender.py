#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Render parsed Markdown blocks for a read-only Gtk.TextView.

Each block becomes one or more lines in a flat markup document; block tags
(``md-*``) are applied per line by ``MarkupDocument.apply``. The view itself
carries no markup: after ``insert_markup`` the buffer holds plain text, so
line offsets match 1:1.

Links are emitted by mdparse as ``<a href="url">label</a>`` markup; Pango has
no ``<a>`` tag, so ``find_links`` folds each one into its label (with the
surrounding markup kept), records a (start, end, url) span for the click
handler, and the view underlines it with the plain-text ``md-link`` tag.

Widget blocks arrive already interpreted by mdparse (``kind: widget`` with a
type and fields); ``_render_widget`` lays them out as a quiet panel and never
emits their YAML keys. The blockquote bar and the progress-bar segments are
plain glyphs with extra span tags applied by ``MarkupDocument.apply``.
"""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Pango", "1.0")

from gi.repository import Pango

import html
import re

import info
import mdparse
from mdparse import escape_markup, heading_scale, inline_markup

PARAGRAPH_MARGIN = 0
PARAGRAPH_BOTTOM = 8
HEADING_MARGIN_TOP = 18
HEADING_MARGIN_BOTTOM = 6
LIST_MARGIN = 0
LIST_INDENT = 22
RULE_TEXT = "─" * 72
QUOTE_BAR = "▌"
QUOTE_PREFIX = QUOTE_BAR + " "
LIST_BULLET = "• "
CHECK_BOX = "▢ "
WIDGET_LABEL = {
    "callout": "Врезка",
    "progress": "Отметь, что понял",
    "check": "Проверь сам",
    "choice": "Выбери ответ",
    "spoiler": "Спроси себя",
    "task": "Сделай сам",
}
WIDGET_FALLBACK_LINE = "widget: unknown type"
CODE_BG = info.COLOR_CODE_BG  # code card, 20% darker than #21252c
WIDGET_BG = info.COLOR_WIDGET_BG  # widget panel, slightly darker than code
TABLE_BG = info.COLOR_CODE_BG
TABLE_MAX_WIDTH = 88  # chars: keep rows inside a ~920 px window without wrapping
FONT_FAMILIES = {
    "sans": "'Noto Sans', 'DejaVu Sans', sans-serif",
    "mono": "'DejaVu Sans Mono', 'Noto Mono', monospace",
}

STYLES = {
    "md-plain": {"family": "sans", "size": 1.0, "top": PARAGRAPH_MARGIN, "bottom": PARAGRAPH_BOTTOM},
    "md-h1": {"family": "sans", "size": heading_scale(1), "weight": info.HEADING_WEIGHT,
              "top": HEADING_MARGIN_TOP, "bottom": HEADING_MARGIN_BOTTOM},
    "md-h2": {"family": "sans", "size": heading_scale(2), "weight": info.HEADING_WEIGHT,
              "top": HEADING_MARGIN_TOP, "bottom": HEADING_MARGIN_BOTTOM},
    "md-h3": {"family": "sans", "size": heading_scale(3), "weight": info.HEADING_WEIGHT,
              "top": HEADING_MARGIN_TOP, "bottom": HEADING_MARGIN_BOTTOM},
    "md-h4": {"family": "sans", "size": heading_scale(4), "weight": info.HEADING_WEIGHT,
              "top": HEADING_MARGIN_TOP, "bottom": HEADING_MARGIN_BOTTOM},
    "md-h5": {"family": "sans", "size": heading_scale(5), "weight": info.HEADING_WEIGHT,
              "top": HEADING_MARGIN_TOP, "bottom": HEADING_MARGIN_BOTTOM},
    "md-h6": {"family": "sans", "size": heading_scale(6), "weight": info.HEADING_WEIGHT,
              "top": HEADING_MARGIN_TOP, "bottom": HEADING_MARGIN_BOTTOM},
    "md-quote": {"family": "sans", "size": 1.0,
                 "left": 18, "indent": 0,
                 "top": LIST_MARGIN, "bottom": LIST_MARGIN,
                 "background": WIDGET_BG},
    "md-list": {"family": "sans", "size": 1.0,
                "left": 8, "indent": 0,
                "top": LIST_MARGIN, "bottom": LIST_MARGIN},
    "md-code-badge": {"family": "mono", "size": 0.82, "foreground": info.COLOR_BADGE,
                      "left": 16, "indent": 0, "top": 8, "bottom": 0,
                      "background": CODE_BG},
    "md-code-block": {"family": "mono", "size": 0.875,
                      "left": 16, "indent": 0,
                      "top": 8, "bottom": 8,
                      "background": CODE_BG},
    "md-table": {"family": "mono", "size": 0.875,
                 "left": 8, "indent": 0,
                 "top": 3, "bottom": 3,
                 "background": TABLE_BG},
    "md-rule": {"family": "sans", "size": 0.85,
                "top": 8, "bottom": 8},
    "md-widget-head": {"family": "mono", "size": 0.82, "foreground": info.COLOR_BADGE,
                       "left": 14, "indent": 0, "top": 10, "bottom": 2,
                       "background": WIDGET_BG},
    "md-widget": {"family": "sans", "size": 1.0,
                  "left": 14, "indent": 0, "top": 0, "bottom": 0,
                  "background": WIDGET_BG},
    "md-widget-item": {"family": "sans", "size": 1.0,
                       "left": 22, "indent": 0, "top": 0, "bottom": 2,
                       "background": WIDGET_BG},
    "md-widget-opt": {"family": "sans", "size": 1.0, "foreground": info.COLOR_MUTED,
                      "left": 28, "indent": 0, "top": 0, "bottom": 0,
                      "background": WIDGET_BG},
    "md-widget-ans": {"family": "sans", "size": 0.95, "foreground": info.COLOR_ANSWER,
                      "left": 22, "indent": 0, "top": 4, "bottom": 10,
                      "background": WIDGET_BG},
    "md-widget-bar": {"family": "sans", "size": 0.95, "foreground": info.COLOR_BAR_TRACK,
                      "left": 22, "indent": 0, "top": 4, "bottom": 10,
                      "background": WIDGET_BG},
    "md-widget-bar-on": {"family": "sans", "size": 0.95, "foreground": info.COLOR_BAR,
                         "background": WIDGET_BG},
    "md-widget-counter": {"family": "sans", "size": 0.95, "foreground": info.COLOR_COUNTER,
                          "background": WIDGET_BG},
    "md-quote-bar": {"family": "sans", "size": 1.0, "weight": 700,
                     "foreground": info.COLOR_QUOTE_BAR,
                     "background": WIDGET_BG},
    "md-link": {"underline": Pango.Underline.SINGLE},
}

HEADING_TAGS = {1: "md-h1", 2: "md-h2", 3: "md-h3", 4: "md-h4", 5: "md-h5", 6: "md-h6"}

TAG_TAGS = ("b", "i", "s", "u", "span")

_MARKUP_ENTITIES = (
    ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'"), ("&amp;", "&"),
)

def markup_to_plain(markup):
    """Visible text of inline markup.

    Real markup tags are stripped BEFORE entity decoding: otherwise literal
    text like ``a &lt; b &amp; c &gt; d`` decodes to ``< b & c >`` and looks
    like a tag. mdparse emits every literal ``<``/``&`` as an entity, so
    after stripping the tags any remaining ``<`` is a literal already.
    """
    text = markup
    position = 0
    while True:
        head = text.find("<", position)
        if head < 0:
            break
        close = text.find(">", head)
        if close < 0:
            break
        name = text[head + 1:close].strip().lstrip("/").split(" ", 1)[0]
        if name in TAG_TAGS:
            text = text[:head] + text[close + 1:]
            position = head
        else:
            position = close + 1
    for entity, char in _MARKUP_ENTITIES:
        text = text.replace(entity, char)
    return text


def find_links(markup):
    """Fold ``<a href>`` markup into plain labels.

    Returns ``(label_markup, spans)``: ``label_markup`` keeps <u> around the
    label so the line still marks where a link is, and ``spans`` holds
    ``(start, end, url)`` offsets in the visible text of the line.
    """
    out = []
    spans = []
    position = 0
    plain_before = 0

    def append(segment):
        nonlocal plain_before
        out.append(segment)
        plain_before += len(markup_to_plain(segment))

    while True:
        head = markup.find(mdparse.LINK_OPEN, position)
        if head < 0:
            append(markup[position:])
            break
        middle = markup.find(mdparse.LINK_MIDDLE, head + len(mdparse.LINK_OPEN))
        close = markup.find(mdparse.LINK_CLOSE, middle + len(mdparse.LINK_MIDDLE))
        if middle < 0 or close < 0:
            append(markup[position:])
            break
        url = html.unescape(markup[head + len(mdparse.LINK_OPEN):middle])
        if url.lower().startswith(("javascript:", "data:", "vbscript:")):
            url = ""
        label_markup = markup[middle + len(mdparse.LINK_MIDDLE):close]
        append(markup[position:head])
        start = plain_before
        if url:
            out.append(f"<u>{label_markup}</u>")
        else:
            out.append(label_markup)
        plain_before += len(markup_to_plain(label_markup))
        spans.append((start, plain_before, url))
        position = close + len(mdparse.LINK_CLOSE)
    return "".join(out), spans


def tag_properties(style, font_px):
    """Gtk.TextTag properties for one STYLES row."""
    properties = {}
    # Line height comes from above/below line padding: Gtk.TextTag has no line-height.
    extra = round((info.LINE_HEIGHT - 1.0) * font_px / 2.0)
    # Inline-only tags (md-link) must not change line spacing: they apply to
    # spans inside a line whose block tag already set the paragraph metrics.
    if style.get("size", 1.0) == 1.0 and "family" in style:
        properties["pixels-above-lines"] = extra
        properties["pixels-below-lines"] = extra
    if "top" in style:
        properties["pixels-above-lines"] = int(style["top"])
    if "bottom" in style:
        properties["pixels-below-lines"] = int(style["bottom"])
    if "family" in style:
        properties["family"] = FONT_FAMILIES[style["family"]]
    if "size" in style and style["size"] != 1.0:
        properties["scale"] = float(style["size"])
    if "weight" in style:
        properties["weight"] = int(style["weight"])
    if "foreground" in style:
        properties["foreground"] = style["foreground"]
    if "underline" in style:
        properties["underline"] = style["underline"]
    if "background" in style:
        properties["paragraph-background"] = style["background"]
    # left/indent are absolute pixels (not scaled by the font size).
    if "left" in style:
        properties["left-margin"] = int(style["left"])
    if "indent" in style:
        properties["indent"] = int(style["indent"])
    return properties


class MarkupDocument:
    """Rendered lines with their block tag, visible link spans and font size."""

    def __init__(self):
        self.lines = []
        self.line_tags = []
        self.line_links = []
        self.line_plain = []
        self.line_quote_bar = []
        self.line_bar_spans = []
        self.line_counter_spans = []
        self.font_px = info.BASE_FONT_PX

    def _append(self, tag, markup, links, indent, quote_bar=False, bar_spans=(),
                counter_span=None):
        plain = markup_to_plain(markup)
        self.lines.append(markup)
        self.line_plain.append(plain)
        self.line_tags.append((tag, indent))
        self.line_links.append(tuple(links))
        self.line_quote_bar.append(quote_bar)
        self.line_bar_spans.append(tuple(bar_spans))
        self.line_counter_spans.append(counter_span)

    def add_line(self, tag, markup, links=(), indent=None, quote_bar=False, bar_spans=(),
                 counter_span=None):
        self._append(tag, markup, links, indent, quote_bar, bar_spans, counter_span)

    def add_blank(self):
        self._append("md-plain", "", (), None)

    def trim(self):
        while self.lines and self.line_plain[-1] == "" and not self.line_links[-1]:
            self.lines.pop()
            self.line_plain.pop()
            self.line_tags.pop()
            self.line_links.pop()
            self.line_quote_bar.pop()
            self.line_bar_spans.pop()
            self.line_counter_spans.pop()

    @property
    def markup(self):
        return "\n".join(self.lines)

    @property
    def text(self):
        return "\n".join(self.line_plain)

    def ensure_tags(self, buffer):
        """(Re)create the md-* TextTags on ``buffer`` for this font size."""
        table = buffer.get_tag_table()
        for name, style in STYLES.items():
            properties = tag_properties(style, self.font_px)
            tag = table.lookup(name)
            if tag is None:
                buffer.create_tag(name, **properties)
            else:
                for key, value in properties.items():
                    tag.set_property(key, value)

    def apply(self, buffer):
        """Replace ``buffer`` content with this document."""
        self.ensure_tags(buffer)
        buffer.set_text("", 0)
        buffer.insert_markup(buffer.get_end_iter(), self.markup, -1)
        table = buffer.get_tag_table()
        offset = 0
        for index, (tag, _indent) in enumerate(self.line_tags):
            length = len(self.line_plain[index])
            begin = buffer.get_iter_at_offset(offset)
            end = buffer.get_iter_at_offset(offset + length)
            if length == 0:
                end = buffer.get_iter_at_offset(min(offset + 1, buffer.get_char_count()))
            buffer.apply_tag(table.lookup(tag), begin, end)
            if self.line_quote_bar[index] and length:
                bar_len = len(markup_to_plain(QUOTE_BAR))
                buffer.apply_tag(table.lookup("md-quote-bar"), begin,
                                 buffer.get_iter_at_offset(offset + bar_len))
            for start, finish in self.line_bar_spans[index]:
                buffer.apply_tag(table.lookup("md-widget-bar-on"),
                                 buffer.get_iter_at_offset(offset + start),
                                 buffer.get_iter_at_offset(offset + finish))
            span = self.line_counter_spans[index]
            if span:
                buffer.apply_tag(table.lookup("md-widget-counter"),
                                 buffer.get_iter_at_offset(offset + span[0]),
                                 buffer.get_iter_at_offset(offset + span[1]))
            for start, finish, _url in self.line_links[index]:
                buffer.apply_tag(
                    table.lookup("md-link"),
                    buffer.get_iter_at_offset(offset + start),
                    buffer.get_iter_at_offset(offset + finish),
                )
            offset += length + 1
        return buffer

    def links_at(self, offset):
        """URLs of the links covering a plain-text offset."""
        cursor = 0
        for index, plain in enumerate(self.line_plain):
            if offset <= cursor + len(plain):
                column = offset - cursor
                return [url for start, finish, url in self.line_links[index]
                        if url and start <= column < finish]
            cursor += len(plain) + 1
        return []


def _render_inline(document, tag, text, indent=None, prefix=""):
    markup, spans = find_links(inline_markup(text))
    if prefix:
        shift = len(markup_to_plain(prefix))
        spans = [(start + shift, finish + shift, url) for start, finish, url in spans]
        markup = prefix + markup
    document.add_line(tag, markup, spans, indent)


def _render_plain(document, tag, text, indent=None):
    markup, spans = find_links(inline_markup(text, with_links=True))
    document.add_line(tag, markup, spans, indent)


def render_block(document, block):
    """Append one block's lines to ``document``."""
    kind = block.get("kind")
    if kind == "quote":
        _render_quote(document, block)
    elif kind == "table":
        _render_table(document, block)
    elif kind == "code":
        lang = (block.get("lang") or "").strip()
        if lang:
            # Compact badge on the card's top edge, no full-width rule.
            document.add_line("md-code-badge", escape_markup(lang))
        for line in (block["text"] or " ").split("\n"):
            document.add_line("md-code-block", escape_markup(line) if line else " ")
    elif kind == "widget":
        _render_widget(document, block)
    elif kind == "rule":
        document.add_line("md-rule", escape_markup(RULE_TEXT))
    elif kind == "heading":
        _render_plain(document, HEADING_TAGS.get(block["level"], "md-h3"), block["text"])
    elif kind == "list_item":
        marker = f'{block.get("number", 1)}. ' if block["list"] == "ordered" else LIST_BULLET
        _render_inline(document, "md-list", block["text"],
                       indent=LIST_INDENT + block.get("indent", 0), prefix=marker)
    else:
        _render_inline(document, "md-plain", block["text"])


def _render_quote(document, block):
    for line in block["text"].split("\n"):
        if not line.strip():
            document.add_line("md-quote", escape_markup(QUOTE_BAR), quote_bar=True)
            continue
        markup, spans = find_links(inline_markup(line.lstrip(), with_links=True))
        shift = len(QUOTE_PREFIX)
        shifted = [(start + shift, finish + shift, url) for start, finish, url in spans]
        document.add_line("md-quote", f"{escape_markup(QUOTE_PREFIX)}{markup}", shifted,
                          quote_bar=True)


def _split_top_level(text, separator):
    """Split on ``separator`` outside double quotes (``["a, b", "c"]``)."""
    parts = []
    current = []
    quoted = False
    for char in text:
        if char == '"':
            quoted = not quoted
        if char == separator and not quoted:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    parts.append("".join(current))
    return parts


def _widget_items(fields):
    """``items`` / ``todo`` values split into checklist pieces.

    ``items`` is separated by ``|``; ``todo`` by a ``N.`` step marker.
    """
    raw = (fields.get("items") or fields.get("todo") or "").strip()
    pieces = []
    for part in _split_top_level(raw, "|"):
        if fields.get("items"):
            pieces.append(part)
        else:
            pieces.extend(re.split(r"\s+(?=\d{1,2}\.\s)", part))
    cleaned = []
    for piece in pieces:
        piece = piece.strip().rstrip("|").strip()
        if piece:
            cleaned.append(piece)
    return cleaned


def _unquote(value):
    """Drop one pair of matching quotes around a scalar YAML-ish value."""
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _widget_options(fields):
    """Options of a check/choice widget: a JSON-ish ``["a", "b"]`` list or a
    ``a | b`` split; a bare string stays one option."""
    raw = (fields.get("answer") or "").strip()
    if raw.startswith("[") and raw.endswith("]"):
        raw = raw[1:-1]
    parts = []
    for piece in _split_top_level(raw, "|"):
        for part in _split_top_level(piece, ","):
            part = _unquote(part)
            if part:
                parts.append(part)
    return parts


def _render_progress_bar(document, filled, total):
    """Segment progress bar: slanted segments (``▰`` filled / ``▱`` empty),
    distinct from the ``▢`` checkboxes; a narrow gap then the counter."""
    markup = ""
    spans = []
    offset = 0
    for index in range(total):
        if index:
            markup += " "
            offset += 1
        glyph = "▰" if index < filled else "▱"
        if index < filled:
            spans.append((offset, offset + 1))
        markup += escape_markup(glyph)
        offset += 1
    markup += escape_markup("  ")
    counter_start = offset + 2
    markup += escape_markup(f"{filled}/{total}")
    document.add_line("md-widget-bar", markup, bar_spans=tuple(spans),
                      counter_span=(counter_start, len(markup_to_plain(markup))))


def _render_widget(document, block):
    """Interpreted widget block: heading + body lines, never raw YAML.

    Known types are laid out as a small panel (label, content); an unknown or
    empty type collapses to a one-line placeholder that keeps the text out of
    the document. The ``--- widget ---``/``type:``/``tick:`` keys never reach
    ``document``.
    """
    fields = block.get("fields") or {}
    kind = (block.get("type") or "").strip().lower()

    def line(tag, text, prefix=""):
        markup, spans = find_links(inline_markup(text))
        shift = len(markup_to_plain(prefix))
        if prefix:
            markup = escape_markup(prefix) + markup
            spans = [(start + shift, finish + shift, url) for start, finish, url in spans]
        document.add_line(tag, markup, spans)

    if kind == "quote":
        text = fields.get("text", "")
        document.add_line("md-widget-head", " ЦИТАТА ")
        line("md-widget", text) if text else document.add_line("md-widget", " ")
        return
    if kind == "callout":
        # Template spelling: q: title, answer: body (text:/title: also accepted).
        title = fields.get("q") or fields.get("title") or ""
        body = fields.get("answer") or fields.get("text") or ""
        document.add_line("md-widget-head", " ВРЕЗКА ")
        if title:
            line("md-widget", title)
        if body:
            line("md-widget-item", _unquote(body))
        return
    label = WIDGET_LABEL.get(kind, "")
    if not label:
        # Unknown type: keep its text visible under a quiet stub, never YAML keys.
        document.add_line("md-widget-head", " ")
        text = fields.get("q") or fields.get("text") or ""
        line("md-widget", text) if text else document.add_line(
            "md-widget", escape_markup(WIDGET_FALLBACK_LINE))
        return
    document.add_line("md-widget-head", f" {escape_markup(label.upper())} ")
    if kind == "progress":
        items = _widget_items(fields)
        for item in items:
            line("md-widget-item", item, CHECK_BOX)
        try:
            tick = int(fields.get("tick", "0"))
        except ValueError:
            tick = 0
        total = len(items)
        if total:
            filled = max(0, min(tick, total))
            _render_progress_bar(document, filled, total)
        return
    if kind == "task":
        for item in _widget_items(fields):
            line("md-widget-item", item, CHECK_BOX)
        return
    question = fields.get("q") or fields.get("text") or ""
    if question:
        line("md-widget", question)
    if kind == "spoiler":
        answer = _unquote(fields.get("answer", ""))
        if answer:
            line("md-widget-ans", answer, "↳ ")
        return
    for option in _widget_options(fields):
        line("md-widget-opt", option, "○ ")


def _table_cell_width(cell):
    """Visible width of a table cell (markup stripped)."""
    return len(markup_to_plain(cell))


def _pad_cell(cell, width, align):
    plain = markup_to_plain(cell)
    pad = max(0, width - len(plain))
    if align == "right":
        return " " * pad + cell
    if align == "center":
        left = pad // 2
        return " " * left + cell + " " * (pad - left)
    return cell + " " * pad


def _hard_split(atom, width, kind):
    """Split an over-wide atom (code span or link) into visible chunks <= width."""
    if kind == "code":
        ticks = atom.startswith("```") and "```" or "`"
        body = atom[len(ticks):-len(ticks)]
        chunks = []
        rest = body
        while len(rest) > width:
            chunks.append("`" + rest[:width] + "`")
            rest = rest[width:]
        if rest:
            chunks.append("`" + rest + "`")
        return chunks or ["``"]
    # link/autolink: put the visible URL text into chunks by characters
    plain = markup_to_plain(inline_markup(atom, with_links=False))
    chunks = []
    rest = plain
    while len(rest) > width:
        chunks.append(rest[:width])
        rest = rest[width:]
    if rest:
        chunks.append(rest)
    return chunks or [""]


def _wrap_source(text, width):
    """Split source Markdown into chunks <= width visible chars at word bonds.

    Code spans stay whole (never split inside `` `...` ``); the split happens
    on the SOURCE text, so inline markup survives into every chunk.
    """
    # Tokenise into code spans and plain runs, then fold plain runs by words.
    tokens = []
    pos = 0
    pattern = re.compile(
        mdparse.INLINE_CODE_RE.pattern + "|" + mdparse.LINK_RE.pattern
        + "|" + mdparse.AUTOLINK_RE.pattern)
    for match in pattern.finditer(text):
        if match.start() > pos:
            tokens.append(("text", text[pos:match.start()]))
        tokens.append(("atom", match.group(0)))
        pos = match.end()
    if pos < len(text):
        tokens.append(("text", text[pos:]))

    def visible(part):
        return len(markup_to_plain(inline_markup(part, with_links=False)))

    chunks = []
    current = ""
    for kind, part in tokens:
        if kind != "text":
            if visible(part) > width:
                # An atom that is wider than the column is split on visible
                # characters; code spans get new backticks, links lose the
                # atom shape? (links here are short: URLs; keep them whole only
                # if they fit, otherwise hard-split their text at spaces)
                if current:
                    chunks.append(current)
                    current = ""
                for piece in _hard_split(part, width, kind):
                    chunks.append(piece)
                continue
            if current and visible(current) + visible(part) > width:
                chunks.append(current)
                current = ""
            current += part
            continue
        for word in part.split(" "):
            candidate = (current + " " + word) if current else word
            if current and visible(candidate) > width:
                chunks.append(current)
                current = word
            else:
                current = candidate
    if current:
        chunks.append(current)
    return chunks or [""]


def _render_table(document, block):
    """Table as a monospace grid; wide rows fold on the SOURCE cell text.

    Folding never cuts a rendered markup string: cells are split as Markdown
    source, so bold/italic/code spans and links survive the fold.
    """
    header = block["header"]
    width = len(header)
    aligns = block.get("aligns") or ["left"] * width
    rows = [header] + block["rows"]
    natural = []
    for row in rows:
        natural.append([markup_to_plain(inline_markup(row[c] if c < len(row) else "",
                                                     with_links=False))
                        for c in range(width)])
    sep = " ┃ "
    sep_plain = markup_to_plain(sep)
    budget = max(TABLE_MAX_WIDTH - len(sep_plain) * (width - 1), width * 6)
    share = max(6, budget // width)
    widths = [min(max(len(r[c]) for r in natural), share) for c in range(width)]
    while sum(widths) > budget:
        widest = max(range(width), key=lambda c: widths[c])
        widths[widest] = max(6, widths[widest] - 1)
    for row_index, row in enumerate(rows):
        chunks = []
        for column in range(width):
            source = row[column] if column < len(row) else ""
            chunks.append(_wrap_source(source, widths[column]))
        height = max(len(c) for c in chunks)
        for line_index in range(height):
            parts = []
            links = []
            offset = 0
            for column in range(width):
                chunk = chunks[column][line_index] if line_index < len(chunks[column]) else ""
                markup, spans = find_links(inline_markup(chunk, with_links=True))
                if row_index == 0:
                    markup = f"<b>{markup}</b>"
                aligned = aligns[column] if row_index else "left"
                padded = _pad_cell(markup, widths[column], aligned)
                chunk_width = _table_cell_width(markup)
                lead = widths[column] - chunk_width if aligned == "right" else (
                    (widths[column] - chunk_width) // 2 if aligned == "center" else 0)
                for a, b, url in spans:
                    links.append((offset + lead + a, offset + lead + b, url))
                parts.append(padded)
                offset += len(markup_to_plain(padded)) + len(sep_plain)
            document.add_line("md-table", sep.join(parts).rstrip(), links)


def render(blocks, font_px=info.BASE_FONT_PX):
    """Render parsed blocks into one MarkupDocument for ``font_px``."""
    document = MarkupDocument()
    document.font_px = font_px
    previous = None
    for block in blocks:
        if previous == "code" and block.get("kind") == "code":
            document.add_blank()
        render_block(document, block)
        previous = block.get("kind")
    document.trim()
    return document


def render_markdown(source, font_px=info.BASE_FONT_PX):
    return render(mdparse.parse(source), font_px)
