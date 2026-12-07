#!/usr/bin/env bash
# Sprawdza paczkę gracza snake-linux-x64.zip na czystym Ubuntu 24.04 bez .NET.
# Użycie: scripts/clean_linux_package_test.sh snake-linux-x64.zip WYNIKI
# Wymaga Dockera. Kontener dostaje tylko pakiety pulpitu X11 i narzędzia testu.
set -euo pipefail
zip_path=$(realpath "$1")
out=$(realpath -m "$2")
repo=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$out"
proxy_args=()
if [ -n "${HTTPS_PROXY:-}" ]; then
  proxy_args=(--network host -e HTTPS_PROXY -e https_proxy -e PIP_CERT=/ca.crt
              -v "${CA_BUNDLE:-/etc/ssl/certs/ca-certificates.crt}:/ca.crt:ro")
fi
docker run --rm "${proxy_args[@]}" \
  -v "$zip_path:/in/snake-linux-x64.zip:ro" -v "$repo/scripts:/scripts:ro" -v "$out:/out" \
  ubuntu:24.04 bash -euo pipefail -c '
    if [ -e /ca.crt ]; then
      echo "Acquire::https::CaInfo \"/ca.crt\";" > /etc/apt/apt.conf.d/99ca
      sed -i s/http:/https:/g /etc/apt/sources.list.d/ubuntu.sources
    fi
    apt-get update -qq
    DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
      unzip xvfb xauth xdotool libice6 libsm6 libfontconfig1 fonts-dejavu-core \
      python3-venv ca-certificates >/dev/null
    if command -v dotnet; then echo "To nie jest czyste środowisko: jest dotnet"; exit 1; fi
    python3 -m venv /venv && /venv/bin/pip install -q "Pillow>=12.1"
    useradd -m player
    su player -c "cd ~ && unzip -q /in/snake-linux-x64.zip && ls -l linux-x64"
    su player -c "cd ~ && xvfb-run -a /venv/bin/python /scripts/smoke_gui.py --app ~/linux-x64/Snake --output ~/wyniki"
    cp -r /home/player/wyniki/. /out/
  '
