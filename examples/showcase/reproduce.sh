#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
demo="${1:-}"
output="${2:-work/showcase-$demo}"
inputs=examples/showcase
export AMV_BROWSER_EXECUTABLE="${AMV_BROWSER_EXECUTABLE:-}"
mkdir -- "$output"
case "$demo" in
  motion|type|documentary|three)
    artwork="$inputs/$demo"
    script="$inputs/$demo.txt"
    ratio=9:16
    duration=2
    options=()
    case "$demo" in
      motion) duration=3 ;;
      documentary) ratio=16:9 ;;
      three)
        artwork=examples/release/three
        script=examples/release/script.txt
        ratio=16:9
        duration=1
        options=(--three)
        ;;
    esac
    python scripts/author_motion.py --script-file "$script" --artwork "$artwork" \
      --strict-native --ratio "$ratio" --round-seconds "$duration" \
      --out-dir "$output/project" "${options[@]}"
    ;;
  talking-head)
    python "$inputs/plate.py" "$output/plate.mp4"
    python scripts/fast_produce.py --input-video "$output/plate.mp4" --style TH-05 \
      --ratio 16:9 --tracking none --captions "$inputs/captions.json" \
      --offline --out-dir "$output/project"
    ;;
  brand)
    node scripts/brand_motion.js --brief "$inputs/brand/relay-prism.json" --width 960 --fps 30 --out "$output/master.mp4"
    ;;
  *)
    printf 'Usage: %s {motion|three|type|documentary|talking-head|brand} [fresh-directory]\n' "$0" >&2
    rmdir -- "$output"
    exit 2
    ;;
esac
if [[ "$demo" != brand ]]; then
  node scripts/verify_and_render.js --html "$output/project/index.html" --render --out "$output/master.mp4"
fi
ffprobe -v error -count_frames -show_entries stream=codec_type,width,height,avg_frame_rate,nb_read_frames \
  -of json "$output/master.mp4" > "$output/probe.json"
ffmpeg -nostdin -v error -xerror -i "$output/master.mp4" -f null -
