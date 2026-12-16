#!/usr/bin/env bash
# Headerless regression run: no window may appear on the user's screen.
#
#   tests/run_all.sh            — all tests against a copy of src/ in /tmp
#   tests/run_all.sh step2      — only tests whose name contains "step2"
#
# HOME/XDG are redirected into /tmp; GRAPHITEN_MD_UNIQUE=0 and
# GSETTINGS_BACKEND=memory are set; a private gtk4-broadwayd is started on a
# free port and stopped afterwards. Every step test refuses to run unless
# GDK_BACKEND=broadway, so tests can never touch the real display.
set -u

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
FILTER="${1:-}"
WORK="$(mktemp -d /tmp/graphiten-md-tests.XXXXXX)" || exit 1
BROADWAY_PID=""
cleanup() {
    if [ -n "$BROADWAY_PID" ]; then
        kill "$BROADWAY_PID" 2>/dev/null
        wait "$BROADWAY_PID" 2>/dev/null
    fi
    rm -rf "$WORK"
}
trap cleanup EXIT
trap 'cleanup; exit 130' INT 2>/dev/null || true
trap 'cleanup; exit 143' TERM 2>/dev/null || true

cp -r "$REPO_DIR/src" "$WORK/src"
rm -rf "$WORK/src/__pycache__"
export GRAPHITEN_MD_TEST_SRC="$WORK/src"
export GRAPHITEN_MD_TEST_REPO="$REPO_DIR"
export GRAPHITEN_MD_UNIQUE=0
export GSETTINGS_BACKEND=memory
export GTK_A11Y=none

command -v gtk4-broadwayd >/dev/null 2>&1 || {
    echo "ОШИБКА: не найден gtk4-broadwayd; на реальном дисплее тесты не запускаются." >&2
    echo "  Установите: sudo apt install libgtk-4-1" >&2
    exit 2
}
for _try in 1 2 3 4 5 6 7 8 9 10; do
    PORT=$(( 20000 + RANDOM % 4000 ))
    if ! (exec 3<>/dev/tcp/127.0.0.1/"$PORT") 2>/dev/null; then
        break
    fi
    PORT=""
done
[ -n "$PORT" ] || { echo "ОШИБКА: не найден свободный порт для broadway" >&2; exit 2; }
gtk4-broadwayd --port="$PORT" ":$PORT" >"$WORK/broadwayd.log" 2>&1 &
BROADWAY_PID=$!
for _i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
    (exec 3<>/dev/tcp/127.0.0.1/"$PORT") 2>/dev/null && break
    sleep 0.2
done
export GDK_BACKEND=broadway BROADWAY_DISPLAY=":$PORT"

TOTAL=0
FAILED=0
run_one() {
    local file="$1" name home out rc summary
    name="$(basename "$file" .py)"
    home="$WORK/home_$name"
    mkdir -p "$home"
    out="$(HOME="$home" XDG_DATA_HOME="$home/.local/share" XDG_CONFIG_HOME="$home/.config" \
        XDG_CACHE_HOME="$home/.cache" XDG_STATE_HOME="$home/.local/state" \
        timeout 180 python3 "$file" 2>&1)"
    rc=$?
    summary="$(printf '%s\n' "$out" | tail -1)"
    TOTAL=$((TOTAL + 1))
    if [ $rc -eq 0 ]; then
        echo "PASS  $name — $summary"
    else
        FAILED=$((FAILED + 1))
        echo "FAIL  $name (rc=$rc) — $summary"
        printf '%s\n' "$out" | grep -E "^FAIL|Traceback|Error|ОТКАЗ" | head -10 | sed 's/^/      /'
    fi
}

for f in "$REPO_DIR"/tests/step*.py; do
    [ -f "$f" ] || continue
    case "$(basename "$f")" in
        *"$FILTER"*) run_one "$f" ;;
    esac
done

echo "----"
echo "Итого: $((TOTAL - FAILED))/$TOTAL PASS"
[ "$FAILED" -eq 0 ]
