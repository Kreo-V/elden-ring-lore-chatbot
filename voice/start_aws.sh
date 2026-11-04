#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
APP_CONTAINER="${APP_CONTAINER:-elden-ring-chatbot}"
sudo docker inspect "$APP_CONTAINER" >/dev/null
sudo docker image inspect elden-ring-voice >/dev/null
for character in ranni melina; do
  sudo test -s "data/voices/$character/model.pth"
  sudo test -s "data/voices/$character/model.index"
done
mkdir -p data/voice-cache
sudo chown -R 10001:10001 data/voices data/voice-cache
if sudo docker container inspect elden-ring-voice >/dev/null 2>&1; then
  echo 'Voice container already exists. Inspect it before replacing it.' >&2
  exit 1
fi
# Shares the web container's loopback namespace; port 8010 is never published.
sudo docker run -d --name elden-ring-voice --restart unless-stopped \
  --network "container:$APP_CONTAINER" --cpus=1.5 --memory="${VOICE_MEMORY:-1750m}" --memory-swap="${VOICE_MEMORY_SWAP:-3g}" --pids-limit=256 \
  -e "VOICE_MAX_TEXT=${VOICE_MAX_TEXT:-160}" \
  -e "VOICE_MAX_SECONDS=${VOICE_MAX_SECONDS:-4}" \
  -e NUMBA_CACHE_DIR=/tmp/numba -e MPLCONFIGDIR=/tmp/matplotlib \
  -v "$PWD/voice:/app/voice:ro" \
  -v "$PWD/data/voices:/app/data/voices:ro" \
  -v "$PWD/data/voice-cache:/app/data/voice-cache" \
  elden-ring-voice
