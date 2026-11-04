#!/usr/bin/env bash
set -euo pipefail
# A bounded disk-backed allowance for the 2 GiB demo instance; no instance resize.
if [ "$(awk '/SwapTotal/ {print $2}' /proc/meminfo)" -gt 0 ]; then
  echo 'Host already has swap; leaving its configuration unchanged.'
  exit 0
fi
if [ -e /swap-voice ]; then
  echo '/swap-voice already exists; inspect it before using it.' >&2
  exit 1
fi
sudo fallocate -l 2G /swap-voice
sudo chmod 600 /swap-voice
sudo mkswap /swap-voice
sudo swapon /swap-voice
if ! grep -q '^/swap-voice ' /etc/fstab; then
  printf '/swap-voice none swap sw 0 0\n' | sudo tee -a /etc/fstab >/dev/null
fi
free -h
