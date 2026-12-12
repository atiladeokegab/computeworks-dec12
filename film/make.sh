#!/usr/bin/env bash
# Backup demo film in one command: records the arena, deck and Explorer, then joins them into one MP4.
#   film/make.sh [name]   -> $OUT/<name>.mp4 (default backup-<UTC time>), frames every 10 s in $OUT/<name>-frames/
# env: OUT (default ~/hub/projects/computeworks-dec12/film), ARENA, DECK, EXPLORER_URLS, STEP_MS
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
OUT=${OUT:-$HOME/hub/projects/computeworks-dec12/film}
NAME=${1:-backup-$(date -u +%H%M)}
export DECK=${DECK:-file://$HOME/work/computeworks-dec12/paidmodel-docs/docs/deck/index.html}
# playwright from the npx cache, the newest headless shell from the ms-playwright cache (never delete that cache)
export PW=${PW:-$(ls -d "$HOME"/.npm/_npx/*/node_modules/playwright-core | while read -r d; do echo "$(node -p "require('$d/package.json').version") $d"; done | sort -V | tail -1 | cut -d' ' -f2)/index.mjs}
export CHROME=${CHROME:-$(ls -d "$HOME"/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell | sort -V | tail -1)}
work=$(mktemp -d "${TMPDIR:-/tmp}/film.XXXXXX"); trap 'rm -rf "$work"' EXIT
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
mkdir -p "$OUT"
ffmpeg -nostdin -loglevel error -y -f concat -safe 0 -i "$work/list.txt" -c copy -movflags +faststart "$OUT/$NAME.mp4"
rm -rf "$OUT/$NAME-frames"; mkdir -p "$OUT/$NAME-frames"
ffmpeg -nostdin -loglevel error -y -i "$OUT/$NAME.mp4" -vf fps=1/10 "$OUT/$NAME-frames/f%03d.png"
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT/$NAME.mp4")
echo "$OUT/$NAME.mp4 $(ffprobe -v error -select_streams v -show_entries stream=width,height -of csv=p=0:s=x "$OUT/$NAME.mp4") ${dur}s"
