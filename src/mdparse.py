#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Minimal Markdown parser: source text -> list of document block dicts.

Supported: ATX and setext headings, paragraphs, bullet and ordered lists,
blockquotes, fenced and indented code, thematic breaks, tables, and the inline
forms **bold**, *italic*, `code`, ~~strike~~, links and images. Raw HTML is
shown as literal text; nothing is executed.
"""

import re

import info


TABLE_SEPARATOR_RE = re.compile(r"^[ \t]*\|?[ \t]*:?-{1,}:?[ \t]*(\|[ \t]*:?-{1,}:?[ \t]*)*\|?[ \t]*$")
TABLE_SEPARATOR_SHORT_RE = re.compile(r"^[ \t]*\|?[ \t]*:?-{1,2}:?[ \t]*(\|[ \t]*:?-{1,2}:?[ \t]*)*\|?[ \t]*$")
ATX_RE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})([^`]*)$")
RULE_RE = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
BULLET_RE = re.compile(r"^([ \t]*)([-*+])(?:[ \t]+(.*))?$")
ORDERED_RE = re.compile(r"^([ \t]*)(\d{1,9})[.)](?:[ \t]+(.*))?$")
QUOTE_RE = re.compile(r"^ {0,3}>[ \t]?(.*)$")
SETEXT_RE = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
MARKER_RE = re.compile(r"^ {0,3}---[ \t]+([A-Za-z0-9_-]+)[ \t]+---[ \t]*$")
WIDGET_LABEL = {
    "callout": "Врезка",
    "progress": "Отметь, что понял",
    "check": "Проверь сам",
    "choice": "Выбери ответ",
    "spoiler": "Спроси себя",
    "task": "Сделай сам",
}
WIDGET_FALLBACK_LINE = "widget: unknown type"
WIDGET_FIELDS = ("type", "title", "text", "q", "answer", "items", "tick", "todo")

# Stashed inline fragments use private-use markers so later passes skip them.
PLACEHOLDER_OPEN = "\ue000"
PLACEHOLDER_CLOSE = "\ue001"
PLACEHOLDER_RE = re.compile(PLACEHOLDER_OPEN + r"(\d+)" + PLACEHOLDER_CLOSE)

INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1", re.DOTALL)
IMAGE_RE = re.compile(r'!\[([^\]]*)\]\(([^)\s]+)(?:[ \t]+"[^"]*")?\)')
LINK_RE = re.compile(r'\[([^\]]+)\]\(([^)\s]+)(?:[ \t]+"[^"]*")?\)')
AUTOLINK_RE = re.compile(r"<((?:https?|mailto|ftp)://[^\s<>]+)>")
BARE_URL_RE = re.compile(r"(?<![\w(" + PLACEHOLDER_OPEN + PLACEHOLDER_CLOSE + r"])(https?://[^\s<>()" + PLACEHOLDER_OPEN + PLACEHOLDER_CLOSE + r"]+)")
BOLD_STAR_RE = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", re.DOTALL)
BOLD_ITALIC_STAR_RE = re.compile(r"\*\*\*(?=\S)(.+?)(?<=\S)\*\*\*", re.DOTALL)
BOLD_UNDER_RE = re.compile(r"__(?=\S)(.+?)(?<=\S)__", re.DOTALL)
ITALIC_STAR_RE = re.compile(r"(?<!\*)\*(?=\S)([^*\n]+?)(?<=\S)\*(?!\*)")
ITALIC_UNDER_RE = re.compile(r"(?<![A-Za-z0-9_])_(?=\S)([^_\n]+?)(?<=\S)_(?![A-Za-z0-9_])")
STRIKE_RE = re.compile(r"~~(?=\S)(.+?)(?<=\S)~~", re.DOTALL)
ESCAPE_RE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!|~<>])")

# Pango link markup; the TextView has no <a> tag, so main.py turns these
# spans into underlined md-link tags using the URL kept in the attr.
LINK_OPEN = '<a href="'
LINK_MIDDLE = '">'
LINK_CLOSE = "</a>"

HEADING_SCALES = {1: 2.1, 2: 1.55, 3: 1.22, 4: 1.05, 5: 0.95, 6: 0.9}


def heading_scale(level):
    return HEADING_SCALES.get(level, 1.0)


def escape_markup(text):
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def escape_attr(text):
    return (
        escape_markup(text)
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


def indent_width(line):
    width = 0
    for char in line:
        if char == " ":
            width += 1
        elif char == "\t":
            width += 4 - width % 4
        else:
            break
    return width


def strip_indent(line, columns):
    removed = 0
    index = 0
    while index < len(line) and removed < columns:
        char = line[index]
        if char == " ":
            removed += 1
        elif char == "\t":
            step = 4 - removed % 4
            if removed + step > columns:
                return " " * (removed + step - columns) + line[index + 1:]
            removed += step
        else:
            break
        index += 1
    return line[index:]


def split_table_row(line):
    """Split one table row on ``|``; pipes inside ``code`` spans stay literal."""
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith("\\|"):
        stripped = stripped[:-1]
    cells = []
    current = []
    index = 0
    while index < len(stripped):
        char = stripped[index]
        if char == "\\" and index + 1 < len(stripped) and stripped[index + 1] == "|":
            current.append("|")
            index += 2
            continue
        if char == "`":
            # Copy the whole code span verbatim so `a|b` is not split into cells.
            ticks = 0
            while index + ticks < len(stripped) and stripped[index + ticks] == "`":
                ticks += 1
            fence = "`" * ticks
            close = stripped.find(fence, index + ticks)
            if close == -1:
                current.append(char)
                index += 1
                continue
            current.append(stripped[index:close + ticks])
            index = close + ticks
            continue
        if char == "|":
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(char)
        index += 1
    cells.append("".join(current).strip())
    return cells


def table_alignments(separator):
    aligns = []
    for cell in split_table_row(separator):
        left = cell.startswith(":")
        right = cell.endswith(":")
        aligns.append("center" if left and right else "right" if right else "left")
    return aligns


def is_table_start(lines, index):
    if index + 1 >= len(lines):
        return False
    if "|" not in lines[index] and "|" not in lines[index + 1]:
        return False
    separator_line = lines[index + 1]
    if not TABLE_SEPARATOR_RE.match(separator_line):
        return False
    columns = len(split_table_row(separator_line))
    if columns < 2 and TABLE_SEPARATOR_SHORT_RE.match(separator_line):
        return False
    header = split_table_row(lines[index])
    separator = split_table_row(lines[index + 1])
    return bool(header) and len(header) == len(separator)


def interrupts_paragraph(line):
    return bool(
        ATX_RE.match(line)
        or FENCE_RE.match(line)
        or RULE_RE.match(line)
        or QUOTE_RE.match(line)
        or BULLET_RE.match(line)
        or ORDERED_RE.match(line)
    )


def interferes(lines, index):
    line = lines[index]
    if ATX_RE.match(line) or FENCE_RE.match(line) or RULE_RE.match(line):
        return True
    if QUOTE_RE.match(line) or BULLET_RE.match(line) or ORDERED_RE.match(line):
        return True
    return bool(SETEXT_RE.match(line) and index > 0)


def parse(source):
    """Parse Markdown source into a list of document block dicts."""
    if len(source.encode("utf-8", "replace")) > info.MARKDOWN_MAX_BYTES:
        return [{"kind": "paragraph", "text": source}]
    lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
            continue

        widget_start = widget_block(lines, index)
        if widget_start is not None:
            block, index = widget_start
            blocks.append(block)
            continue

        fence = FENCE_RE.match(line)
        if fence and not (fence.group(1)[0] == "`" and "`" in fence.group(2)):
            marker = fence.group(1)[0]
            code = []
            index += 1
            while index < len(lines):
                candidate = lines[index]
                stripped = candidate.strip()
                if len(stripped) >= 3 and stripped[0] == marker and stripped == marker * len(stripped):
                    index += 1
                    break
                code.append(candidate)
                index += 1
            blocks.append({"kind": "code", "text": "\n".join(code), "lang": fence.group(2).strip()})
            continue

        if indent_width(line) >= 4 and not (
            blocks and blocks[-1].get("kind") == "list_item"
            and (BULLET_RE.match(line) or ORDERED_RE.match(line))
        ):
            code = []
            while index < len(lines):
                candidate = lines[index]
                if not candidate.strip():
                    code.append("")
                elif indent_width(candidate) >= 4:
                    code.append(strip_indent(candidate, 4))
                else:
                    break
                index += 1
            while code and not code[-1]:
                code.pop()
            blocks.append({"kind": "code", "text": "\n".join(code), "lang": ""})
            continue

        atx = ATX_RE.match(line)
        if atx:
            text = (atx.group(2) or "").strip()
            text = re.sub(r"[ \t]+#+[ \t]*$", "", text)
            blocks.append({"kind": "heading", "level": len(atx.group(1)), "text": text})
            index += 1
            continue

        if RULE_RE.match(line):
            blocks.append({"kind": "rule"})
            index += 1
            continue

        if is_table_start(lines, index):
            header = split_table_row(lines[index])
            aligns = table_alignments(lines[index + 1])
            rows = []
            index += 2
            while (
                index < len(lines)
                and lines[index].strip()
                and "|" in lines[index]
                and not interferes(lines, index)
            ):
                rows.append(split_table_row(lines[index]))
                index += 1
            blocks.append({"kind": "table", "header": header, "aligns": aligns, "rows": rows})
            continue

        quote = QUOTE_RE.match(line)
        if quote:
            quoted = []
            while index < len(lines):
                match = QUOTE_RE.match(lines[index])
                if match is None:
                    break
                quoted.append(match.group(1))
                index += 1
            blocks.append({"kind": "quote", "text": "\n".join(quoted)})
            continue

        bullet = BULLET_RE.match(line)
        ordered = None if bullet else ORDERED_RE.match(line)
        if bullet or ordered:
            match = bullet or ordered
            indent = indent_width(match.group(1))
            continuation = []
            index += 1
            while index < len(lines):
                candidate = lines[index]
                if not candidate.strip():
                    break
                if (BULLET_RE.match(candidate) or ORDERED_RE.match(candidate)) and indent_width(candidate) > indent:
                    break  # nested list item is a block of its own
                if indent_width(candidate) >= indent + 2:
                    continuation.append(candidate.strip())
                    index += 1
                    continue
                if interrupts_paragraph(candidate):
                    break
                continuation.append(candidate.strip())
                index += 1
            text = " ".join([match.group(3) or ""] + continuation).strip()
            block = {"kind": "list_item", "list": "bullet" if bullet else "ordered",
                     "indent": indent, "text": text}
            if ordered:
                block["number"] = int(ordered.group(2))
            blocks.append(block)
            continue

        paragraph = [line.strip()]
        index += 1
        while index < len(lines):
            candidate = lines[index]
            if not candidate.strip():
                break
            setext = SETEXT_RE.match(candidate)
            if setext:
                level = 1 if setext.group(1).startswith("=") else 2
                blocks.append({"kind": "heading", "level": level, "text": " ".join(paragraph)})
                paragraph = None
                index += 1
                break
            if interrupts_paragraph(candidate) or is_table_start(lines, index):
                break
            paragraph.append(candidate.strip())
            index += 1
        if paragraph is not None:
            blocks.append({"kind": "paragraph", "text": " ".join(paragraph)})
    return blocks


def _widget_end(lines, index, fenced):
    """Body lines of a widget at ``index`` and the next line to parse.

    A fenced ```widget block ends at the closing fence; a bare ``--- widget ---``
    block ends at the next marker line, at an ATX heading, or at a blank line.
    Returns (body, next_index) or (None, index) when no body follows.
    """
    body = []
    cursor = index + 1
    while cursor < len(lines):
        line = lines[cursor]
        if fenced:
            stripped = line.strip()
            if len(stripped) >= 3 and stripped == "`" * len(stripped):
                return (body, cursor + 1) if body else (None, index)
        elif line.strip() == "---" and body:
            # A closing ``---`` may be preceded by blank lines.
            return body, cursor + 1
        elif not line.strip():
            # Blank lines end a bare widget unless a closing ``---`` follows.
            ahead = cursor
            while ahead < len(lines) and not lines[ahead].strip():
                ahead += 1
            if ahead < len(lines) and lines[ahead].strip() == "---" and body:
                return body, ahead + 1
            break
        elif MARKER_RE.match(line) or ATX_RE.match(line):
            break
        body.append(line)
        cursor += 1
    if not body:
        return None, index
    return body, cursor


def _widget_fields(body):
    """``key: value`` pairs of a widget body; unknown keys are dropped."""
    fields = {}
    for line in body:
        name, sep, value = line.partition(":")
        name = name.strip()
        if sep and name in WIDGET_FIELDS and value.strip():
            fields.setdefault(name, value.strip())
    return fields


def widget_block(lines, index):
    """Read a widget at ``index``; return (block, next_index) or None.

    Recognised spellings: a fenced ```widget ... ``` block and a bare
    ``--- widget ---`` block closed by another marker line or a blank line.
    The marker lines, ``type:`` and every other YAML key are consumed here and
    never reach the document text; the renderer only gets the interpreted
    fields.
    """
    line = lines[index]
    fence = FENCE_RE.match(line)
    if fence and fence.group(1) == "```" and fence.group(2).strip() == "widget":
        fenced = True
    else:
        marker = MARKER_RE.match(line)
        if not marker or marker.group(1).lower() != "widget":
            return None
        fenced = False
    body, following = _widget_end(lines, index, fenced)
    if body is None:
        if not fenced:
            # An empty ``--- widget ---`` block is still a widget: never let
            # its markers fall through into the document text.
            body, following = [], index + 1
            if following < len(lines) and lines[following].strip() == "---":
                following += 1
        else:
            return None
    fields = _widget_fields(body)
    return {"kind": "widget", "type": fields.get("type", "").lower(),
            "fields": fields}, following


def trim_url(url):
    """Drop sentence punctuation that Markdown leaves outside bare URLs."""
    while url and url[-1] in ".,;:!?'\"":
        url = url[:-1]
    return url


def inline_markup(text, with_links=True):
    """Convert inline Markdown to Pango markup.

    ``with_links=False`` keeps links as plain text (headings, table cells).
    """
    text = text.replace(PLACEHOLDER_OPEN, "").replace(PLACEHOLDER_CLOSE, "")
    fragments = []

    def stash(kind, value):
        fragments.append((kind, value))
        return f"{PLACEHOLDER_OPEN}{len(fragments) - 1}{PLACEHOLDER_CLOSE}"

    # Code spans are found on the raw text and stashed first: Markdown does not
    # interpret escapes inside code, so `` `a\|b` `` must stay verbatim.
    # A backslash-escaped backtick does not open a code span: hide escapes
    # behind placeholders before scanning for code.
    masked = ESCAPE_RE.sub(lambda m: stash("esc", m.group(1)), text)
    pieces = []
    last = 0
    for match in INLINE_CODE_RE.finditer(masked):
        pieces.append(masked[last:match.start()])
        code = match.group(2)
        if len(code) >= 2 and code[0] == " " and code[-1] == " " and code.strip():
            code = code[1:-1]
        # A backslash inside a code span is literal: restore the masked
        # escapes WITH their backslash (CommonMark does not unescape in code).
        code = PLACEHOLDER_RE.sub(
            lambda m: "\\" + fragments[int(m.group(1))][1]
            if fragments[int(m.group(1))][0] == "esc" else m.group(0), code)
        pieces.append(stash("code", code))
        last = match.end()
    pieces.append(masked[last:])
    plain = "".join(pieces)

    # Escapes outside code spans are literals; other escapes may still appear.
    plain = ESCAPE_RE.sub(lambda m: stash("esc", m.group(1)), plain)

    plain = AUTOLINK_RE.sub(lambda m: stash("link", m.group(1)), plain)
    plain = IMAGE_RE.sub(lambda m: stash("link", m.group(2)), plain)

    def restore(text):
        """Rebuild source Markdown for already-stashed fragments of a label."""
        def repl(m):
            kind, payload = fragments[int(m.group(1))]
            if kind == "code":
                return "`" + payload + "`"
            if kind == "esc":
                return "\\" + payload
            return payload
        return PLACEHOLDER_RE.sub(repl, text)

    def link_repl(match):
        label, target = match.group(1), match.group(2)
        if label == target:
            return stash("link", label)
        # The label is inline Markdown of its own (`[**b**](url)` -> bold label).
        # The visible text is the label; the URL rides in href (tooltip + click).
        label_markup = inline_markup(restore(label), with_links=False)
        return stash("labeled", (label_markup, target))

    plain = LINK_RE.sub(link_repl, plain)
    plain = BARE_URL_RE.sub(lambda m: stash("link", trim_url(m.group(1))), plain)
    plain = STRIKE_RE.sub(lambda m: stash("strike", m.group(1)), plain)
    plain = BOLD_ITALIC_STAR_RE.sub(lambda m: stash("bolditalic", m.group(1)), plain)
    plain = BOLD_STAR_RE.sub(lambda m: stash("bold", m.group(1)), plain)
    plain = BOLD_UNDER_RE.sub(lambda m: stash("bold", m.group(1)), plain)
    plain = ITALIC_STAR_RE.sub(lambda m: stash("italic", m.group(1)), plain)
    plain = ITALIC_UNDER_RE.sub(lambda m: stash("italic", m.group(1)), plain)

    def render(value):
        out = []
        pos = 0
        for match in PLACEHOLDER_RE.finditer(value):
            out.append(escape_markup(value[pos:match.start()]))
            index = int(match.group(1))
            if 0 <= index < len(fragments):
                kind, payload = fragments[index]
                if kind == "code":
                    out.append(f'<span font_family="monospace" background="#1c2128">'
                               f'{escape_markup(payload)}</span>')
                elif kind == "bold":
                    out.append(f"<b>{render(payload)}</b>")
                elif kind == "bolditalic":
                    out.append(f"<b><i>{render(payload)}</i></b>")
                elif kind == "italic":
                    out.append(f"<i>{render(payload)}</i>")
                elif kind == "strike":
                    out.append(f"<s>{render(payload)}</s>")
                elif kind == "link":
                    if with_links:
                        out.append(f"{LINK_OPEN}{escape_attr(payload)}{LINK_MIDDLE}"
                                   f"{escape_markup(payload)}{LINK_CLOSE}")
                    else:
                        out.append(escape_markup(payload))
                elif kind == "esc":
                    out.append(escape_markup(payload))
                elif kind == "labeled":
                    label_markup, target = payload
                    if with_links:
                        out.append(f"{LINK_OPEN}{escape_attr(target)}{LINK_MIDDLE}"
                                   f"{label_markup}{LINK_CLOSE}")
                    else:
                        out.append(label_markup)
                else:
                    out.append(render(payload))  # nested placeholders in text
            pos = match.end()
        out.append(escape_markup(value[pos:]))
        return "".join(out)

    return render(plain)
