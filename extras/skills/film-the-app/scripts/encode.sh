#!/bin/bash
# encode.sh <frames folder> <out.mp4> <expected frame count> [music file]    FPS=30 by default
set -euo pipefail
[ $# -ge 3 ] || { echo "usage: encode.sh <frames folder> <out.mp4> <expected frame count> [music file]" >&2; exit 2; }
frames=$1 out=$2 expected=$3 music=${4:-} fps=${FPS:-30}
[ ! -e "$out" ] || { echo "$out exists already. Choose another name." >&2; exit 1; }
found=$(find "$frames" -name '*.jpg' | wc -l | tr -d ' ')
[ "$found" -eq "$expected" ] || { echo "Expected $expected frames in $frames but found $found. Nothing was encoded." >&2; exit 1; }
sound=()
[ -z "$music" ] || sound=(-i "$music" -c:a aac -b:a 224k -shortest)
# Browser JPEGs are bt601 full range. Players assume bt709 limited range for HD.
ffmpeg -v error -framerate "$fps" -i "$frames/%05d.jpg" ${sound[@]+"${sound[@]}"} \
  -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2:in_color_matrix=bt601:in_range=pc:out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p" \
  -c:v libx264 -preset medium -crf 20 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -movflags +faststart "$out"
ffprobe -v error -select_streams v -count_packets -show_entries stream=nb_read_packets,duration,width,height -of default=nw=1 "$out"
