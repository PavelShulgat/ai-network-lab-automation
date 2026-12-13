#!/usr/bin/env bash
# One-time setup for the dev container: Containerlab, Python deps, SR Linux image.
set -euo pipefail

bash -c "$(curl -sL https://get.containerlab.dev)"
sudo usermod -aG clab_admins "$(whoami)" || true

pip install --user -r requirements.txt

# Pull images up front so the first deploy is fast (docker may need a moment to start).
for i in $(seq 1 30); do docker info >/dev/null 2>&1 && break; sleep 2; done
docker pull ghcr.io/nokia/srlinux:latest
docker pull ghcr.io/hellt/network-multitool
