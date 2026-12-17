# Graphiten Midnight Viewer

> **Minimalist Markdown viewer** in the Graphiten Midnight style: one window,
> one zoom button, no settings and no light themes.
> Version 1.1.3. A standalone application — not part of [Graphiten](../Graphiten).

*Russian version: [README.md](README.md).*

## What it is

- **Single page.** Opens a `.md`/`.markdown` file and shows it rendered in one
  scrollable window.
- **Markdown.** ATX/setext headings, paragraphs, bullet and ordered lists,
  blockquotes (`>`), fenced and indented code, tables, thematic breaks; inline
  `**bold**`, `*italic*`, `***bold italic***`, `` `code` ``, `~~strike~~`,
  `[text](url)` links and bare `https://…` URLs.
  **Code in a frame**: card `#1a1e23` with a compact language badge above it
  (bright monospace accent `#e6a973`, no rules or lines), 16 px indent;
  **tables** are a monospace grid with column alignment (`:--:`/`--:`/`--`) and a
  dark background; **blockquotes** get a vertical `▌` bar in `#cc9463`, 18 px indent,
  their own panel background and full inline markup; text 17 px, `line-height` ~1.4,
  page margins 24/18 px.
- **Headings** have a clear hierarchy: H1 `×2.1`, H2 `×1.55`, H3 `×1.22`
  (weight 600), 18/6 px spacing — you can see where a new section starts while scrolling.
- **Lesson widgets.** Blocks `--- widget ---` (and ```` ```widget ````) are an internal
  YAML format: the viewer **interprets** them as UI and never shows `--- widget ---`,
  `type:` or `tick:`. Types: `quote` → a quote panel, `progress` → `▢` checklist + `▰ ▱`
  segment bar and `2/4` counter from `tick`, `check`/`choice` → question and `○` options,
  `task` → `▢` steps,
  `spoiler` → question and answer under `↳`, `callout` → a "Врезка" panel with a
  title and body. Unknown type → quiet stub, its text (`q:`/`text:`) stays visible.
- **Zoom.** One button in the header (`100%`) opens a dropdown list of
  percentages: 88 / 100 / 112 / 125 / 150 %.
  Shortcuts: `Ctrl++`, `Ctrl+−`, `Ctrl+0`.
- **GitHub markdown fonts.** Sans stack:
  `-apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial, sans-serif`;
  code stack: `ui-monospace, "SFMono-Regular", "SF Mono", Menlo, Consolas, monospace`.
  Base 17 px, line-height ~1.4, headings weight 600.
- **Graphiten Midnight colours.** Window `#13161b` (GitHub dark, затемнён), header `#4a4e53` (midnight `#12151a` lightened 24%, thin bottom border), text
  `#dce1e7`, selection `#1e3a5f`, accent `rgba(53,132,228,0.26)`, hover
  `rgba(53,132,228,0.12)`. Scheme `Adw.ColorScheme.FORCE_DARK`.
- **Stock thin window.** `Adw.ApplicationWindow` + `Adw.HeaderBar` (CSD,
  28 px header — like `toolbar_size=small` in Graphiten 1.2.3, single line):
  window controls — as in stock Graphiten. Window corners are rounded (12 px)
  and square up without gaps when maximized or tiled. `F11` toggles
  fullscreen. Window title is the file name; the path is in the tooltip.
- **Links** show the `[text](url)` label (the address is in the tooltip) and open
  in the system browser (`http://`, `https://`, `mailto:`); a bare URL stays visible text.
- **No network, accounts, telemetry or settings.** Nothing is written to
  `~/.local/share` or `~/.config`. One environment variable is honoured:
  `GRAPHITEN_MD_UNIQUE=0` (allow several windows).

## Run

```bash
./run.sh                 # empty window with a hint (maximized)
./run.sh file.md         # open a file (maximized)
./run.sh path/to/README.md
./run.sh --window file.md  # normal window
./run.sh --fullscreen file.md  # real fullscreen, no top bar (F11)
```

The window opens **maximized** by default (fills the screen but keeps the
GNOME top bar — workspace switcher and menu one click away; `F11` toggles real
fullscreen).

Requires Python 3, GTK 4, Libadwaita, PyGObject (`python3-gi`,
`gir1.2-gtk-4.0`, `gir1.2-adw-1`, `gir1.2-pango-1.0`).

## Install

```bash
./install.sh                 # ~/.local: graphiten-md-viewer command + menu entry
./build/deb_build/build_deb.sh    # build graphiten-md-viewer_1.1.3_all.deb
sudo apt install ./graphiten-md-viewer_1.1.3_all.deb
```

Application id `io.graphiten.mdviewer`, desktop entry
`io.graphiten.mdviewer.desktop`, icon `io.graphiten.mdviewer.svg`, command
`graphiten-md-viewer`. Data paths do not overlap with Graphiten.

## Layout

| file | role |
|---|---|
| `src/info.py` | constants: id, version, `ZOOM_STEPS`, limits, colours |
| `src/mdparse.py` | Markdown → block list + inline markup (Pango) |
| `src/mdrender.py` | blocks → `MarkupDocument` (lines, `md-*` tags, links) |
| `src/style.py` | single CSS provider: Midnight palette and zoom |
| `src/main.py` | `ViewerApplication`, window, zoom button, file opening |

Tables (`STYLES`, `ZOOM_STEPS`, `FONT_FAMILIES`, `WIDGET_LABEL`), colour
constants (`info.COLOR_*`) and named signal methods keep the code ready for a
C port.

## Headless tests

```bash
tests/run_all.sh             # all
tests/run_all.sh step3       # only tests with step3 in the name
```

The runner starts its own `gtk4-broadwayd` on a free port, redirects
`HOME`/`XDG_*` into `/tmp` and cleans up afterwards. Every step test refuses
to run without `GDK_BACKEND=broadway`, so no window ever appears on the real
display.

| file | checks |
|---|---|
| `step1_markdown.py` | block/inline/widget parsing, Pango validity, limits, stress |
| `step2_lines.py` | line/tag layout for every block kind (incl. widgets) |
| `step3_zoom.py` | CSS, palette, fonts, button/popover, step limits, F11, CSD |
| `step4_file.py` | opening files (CLI/do_open), errors, encodings, limit, links (incl. in widgets) |

## Known limitations

- Widgets are static: `progress`/`task` render a visual checklist and bar from `tick`,
  `check`/`choice` show no selected answer, and clicking items does not toggle state
  (the viewer never writes to the file).
- Editing, search, printing, export and settings are intentionally absent.

## License

GPL-3.0-only, see [LICENSE](LICENSE).
