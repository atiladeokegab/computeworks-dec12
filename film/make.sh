#!/usr/bin/env bash
# Backup demo film in one command: records the arena, deck and Explorer, then joins them into one MP4.
#   film/make.sh [name]   -> $OUT/<name>.mp4 (default backup-<UTC time>), frames every 10 s in $OUT/<name>-frames/
# env: OUT (default ~/hub/projects/computeworks-dec12/film), ARENA, VERIFYJS, RUN, TRICK, DECK, EXPLORER_URLS, STEP_MS (see record.mjs)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
OUT=${OUT:-$HOME/hub/projects/computeworks-dec12/film}
NAME=${1:-backup-$(date -u +%H%M)}
# playwright from the npx cache, the newest headless shell from the ms-playwright cache (never delete that cache)
export PW=${PW:-$(ls -d "$HOME"/.npm/_npx/*/node_modules/playwright-core | while read -r d; do echo "$(node -p "require('$d/package.json').version") $d"; done | sort -V | tail -1 | cut -d' ' -f2)/index.mjs}
export CHROME=${CHROME:-$(ls -d "$HOME"/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell | sort -V | tail -1)}
work=$(mktemp -d "${TMPDIR:-/tmp}/film.XXXXXX"); srv=; trap 'rm -rf "$work"; [ -z "$srv" ] || kill "$srv"' EXIT
# Serve committed snapshots of the arena and the verify page on 127.0.0.1:8873, the origin our validator's CORS allows,
# so both pages read the chain live. ARENA_REF / VERIFY_REF pick the commits (default: each worktree's HEAD).
ARENA_REPO=${ARENA_REPO:-$HOME/work/computeworks-dec12/intentlock-arena}; VERIFYJS=${VERIFYJS:-$HOME/work/computeworks-dec12/verifyjs}
mkdir -p "$work/www/arena" "$work/www/verify"
git -C "$ARENA_REPO" archive "${ARENA_REF:-HEAD}" web | tar -x -C "$work/www/arena"
git -C "$VERIFYJS" archive "${VERIFY_REF:-HEAD}" web records | tar -x -C "$work/www/verify"
echo "arena $(git -C "$ARENA_REPO" rev-parse --short "${ARENA_REF:-HEAD}"), verify $(git -C "$VERIFYJS" rev-parse --short "${VERIFY_REF:-HEAD}")"
python3 -m http.server 8873 --bind 127.0.0.1 --directory "$work/www" >/dev/null 2>&1 & srv=$!; sleep 1
export ARENA=${ARENA:-http://127.0.0.1:8873/arena/web/arena.html?rpc=http://127.0.0.1:8899}
export VERIFY_BASE=http://127.0.0.1:8873/verify
node "$here/record.mjs" "$work/raw"
# one normalised mp4 per segment, then a stream-copy concat
enc=(-c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -r 30 -threads 2 -an)
i=0; : > "$work/list.txt"
while IFS=$'\t' read -r type file secs trim; do
  i=$((i + 1)); seg="$work/seg-$(printf %02d $i).mp4"
  if [ "$type" = card ]; then
    ffmpeg -nostdin -loglevel error -y -loop 1 -t "$secs" -i "$file" -vf "scale=1920:1080,fade=in:d=0.4,fade=out:st=$(echo "$secs - 0.4" | bc):d=0.4" "${enc[@]}" "$seg"
  else
    ffmpeg -nostdin -loglevel error -y -ss "$trim" -i "$file" -t "$secs" -vf "scale=1920:1080,fps=30" "${enc[@]}" "$seg"
  fi
  echo "file '$seg'" >> "$work/list.txt"
done < <(node -e 'for (const s of require(process.argv[1])) console.log([s.type, s.file, s.secs.toFixed(2), (s.trim || 0).toFixed(2)].join("\t"))' "$work/raw/plan.json")
# The story plays in wall-clock time, so a loaded box films it slower. If the cut runs past FIT seconds (default 180),
# speed up the longest clip to fit, at most 1.5x, and say so.
FIT=${FIT:-180}
total=0; long=; ld=0
while read -r line; do s=${line#file \'}; s=${s%\'}; d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$s"); total=$(echo "$total + $d" | bc); if [ "$(echo "$d > $ld" | bc)" = 1 ]; then ld=$d; long=$s; fi; done < "$work/list.txt"
if [ "$(echo "$total > $FIT" | bc)" = 1 ]; then
  f=$(echo "scale=4; $ld / ($ld - ($total - $FIT))" | bc); [ "$(echo "$f > 1.5 || $f <= 0" | bc)" = 1 ] && f=1.5
  echo "cut ${total}s > ${FIT}s: speeding $(basename "$long") (${ld}s) by ${f}x"
  ffmpeg -nostdin -loglevel error -y -i "$long" -vf "setpts=PTS/$f" "${enc[@]}" "$long.fit.mp4" && mv "$long.fit.mp4" "$long"
fi
mkdir -p "$OUT"
ffmpeg -nostdin -loglevel error -y -f concat -safe 0 -i "$work/list.txt" -c copy -movflags +faststart "$OUT/$NAME.mp4"
rm -rf "$OUT/$NAME-frames"; mkdir -p "$OUT/$NAME-frames"
ffmpeg -nostdin -loglevel error -y -i "$OUT/$NAME.mp4" -vf fps=1/10 "$OUT/$NAME-frames/f%03d.png"
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT/$NAME.mp4")
echo "$OUT/$NAME.mp4 $(ffprobe -v error -select_streams v -show_entries stream=width,height -of csv=p=0:s=x "$OUT/$NAME.mp4") ${dur}s"
