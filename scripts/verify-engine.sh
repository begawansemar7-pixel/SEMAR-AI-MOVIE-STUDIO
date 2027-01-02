#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
command -v ffmpeg >/dev/null
command -v ffprobe >/dev/null
node --check apps/studio-web/engine.js
node scripts/verify-studio.mjs
mkdir -p .test-results
export PYTHONPATH="$PWD/apps/engine"
export SEMAR_TEST_OUTPUT="$PWD/.test-results/SEMAR_Engine_2.1_Render_Proof.mp4"
python -m unittest discover -s apps/engine/tests -v
ffprobe -v error -show_entries stream=codec_name,width,height,avg_frame_rate:format=duration,size -of json "$SEMAR_TEST_OUTPUT"
