# Graphiten Midnight Viewer

> **Минималистичный просмотрщик Markdown** в стиле Graphiten Midnight:
> одно окно, одна кнопка масштаба, никаких настроек и светлых тем.
> Отдельное приложение — не часть [Graphiten](../Graphiten).

*English version: [ENREADME.md](ENREADME.md).*

## Что это

- **Одностраничник.** Открывает `.md`/`.markdown`-файл и показывает его
  отрендеренным в одном окне с прокруткой.
- **Разметка.** Заголовки (`#`…`######` и setext), абзацы, списки (маркированные
  и нумерованные), цитаты (`>`), кодовые блоки (``` и отступ), таблицы,
  горизонтальные линии; инлайн — `**жирный**`, `*курсив*`, `` `код` ``,
  `~~зачёркнутый~~`, ссылки `[текст](url)` и голые `https://…`.
- **Масштаб.** Одна кнопка в шапке (`100%`) открывает три действия:
  «Увеличить», «Уменьшить», «100%». Шаги: 88 / 100 / 112 / 125 / 150 %.
  Горячие клавиши: `Ctrl++`, `Ctrl+−`, `Ctrl+0`.
- **Шрифты как у GitHub markdown.** Без засечек:
  `-apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial, sans-serif`;
  код: `ui-monospace, "SFMono-Regular", "SF Mono", Menlo, Consolas, monospace`.
  Базовый размер 16 px, `line-height` ~1.5, заголовки weight 600.
- **Цвета Graphiten Midnight.** Фон `#050608`, шапка `#12151a`, текст
  `#dce1e7`, выделение `#1e3a5f`, акцент `rgba(53,132,228,0.26)`,
  hover `rgba(53,132,228,0.12)`. Схема `Adw.ColorScheme.FORCE_DARK`.
- **Штатное окно.** `Adw.ApplicationWindow` + `Adw.HeaderBar` (CSD): кнопки
  свернуть/развернуть/закрыть — как у стокового Graphiten. `F11` —
  полноэкранный режим (без отдельной кнопки). Заголовок окна — имя файла.
- **Ссылки** открываются системным браузером (`http://`, `https://`, `mailto:`).
- **Без сети, аккаунтов, телеметрии и настроек.** Никаких файлов состояния:
  приложение ничего не пишет в `~/.local/share` и `~/.config`.
  Единственная переменная окружения — `GRAPHITEN_MD_UNIQUE=0` (несколько окон).

## Запуск

```bash
./run.sh                    # пустое окно с подсказкой
./run.sh file.md            # открыть файл
./run.sh путь/к/README.md
```

Нужны: Python 3, GTK 4, Libadwaita, PyGObject (`python3-gi`,
`gir1.2-gtk-4.0`, `gir1.2-adw-1`, `gir1.2-pango-1.0`).

## Установка

```bash
./install.sh                # в ~/.local: команда graphiten-md-viewer + пункт меню
./build/deb_build/build_deb.sh   # собрать graphiten-md-viewer_1.0.0_all.deb
sudo apt install ./graphiten-md-viewer_1.0.0_all.deb
```

Идентификатор приложения — `io.graphiten.mdviewer`, ярлык —
`io.graphiten.mdviewer.desktop`, иконка — `io.graphiten.mdviewer.svg`,
команда — `graphiten-md-viewer`. Пути данных не пересекаются с Graphiten.

## Внутреннее устройство

| файл | роль |
|---|---|
| `src/info.py` | константы: id, версия, `ZOOM_STEPS`, лимиты, цвета |
| `src/mdparse.py` | Markdown → список блоков + инлайн-разметка → Pango markup |
| `src/mdrender.py` | блоки → `MarkupDocument` (строки, теги `md-*`, ссылки) |
| `src/style.py` | один CSS-провайдер: midnight-палитра и масштаб |
| `src/main.py` | `ViewerApplication`, окно, кнопка масштаба, открытие файлов |

Код держится готовым к переносу на C: таблицы `STYLES`, `ZOOM_STEPS`,
`ZOOM_ACTIONS`, `FONTS`; никаких словарей состояния; сигналы — методы.

## Тесты (headless)

```bash
tests/run_all.sh            # все
tests/run_all.sh step3      # только шаги, в имени которых есть step3
```

Раннер сам поднимает собственный `gtk4-broadwayd` на свободном порту,
перенаправляет `HOME`/`XDG_*` в `/tmp` и после прогона всё убирает.
Каждый step-тест отказывается работать без `GDK_BACKEND=broadway`, поэтому
окна на экране пользователя не появляются.

| файл | что проверяет |
|---|---|
| `step1_markdown.py` | разбор блоков/инлайна, валидность Pango, лимиты, стресс |
| `step2_lines.py` | раскладка по строкам и тегам для каждого вида блока |
| `step3_zoom.py` | CSS, палитра, шрифты, кнопка/попавер, лимиты шагов, F11, CSD |
| `step4_file.py` | открытие файла (CLI/do_open), ошибки, кодировки, лимит, ссылки |

## Известные ограничения

- Ссылки показываются адресом (`<u>url</u>`), а не подписью: в `Gtk.TextView`
  нет тега `<a>`, клик открывает URL из `MarkupDocument.line_links`.
- Вложенная разметка в цитатах ограничена (цитата — построчный текст с полосой).
- Правка, поиск, печать, экспорт и настройки намеренно отсутствуют.

## Лицензия

GPL-3.0-only, см. [LICENSE](LICENSE).
