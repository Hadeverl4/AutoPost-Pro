#!/usr/bin/env bash
set -euo pipefail
# Run from an interactive SSH terminal: sudo bash setup_autopost_tunnel.sh
# The Cloudflare token is entered at a hidden prompt; never pass it as argv.
if [[ ! -t 0 ]]; then
  echo "Interactive terminal required." >&2; exit 1
fi
if [[ ${EUID} -ne 0 ]]; then
  echo "Run with sudo." >&2; exit 1
fi
if [[ -e /etc/systemd/system/autopost-auth-tunnel.service ]]; then
  echo "Unit already exists; refusing to overwrite." >&2; exit 1
fi
if [[ ! -x /usr/local/bin/cloudflared && ! -x /usr/bin/cloudflared ]]; then
  echo "cloudflared not installed." >&2; exit 1
fi
CF_BIN=$(command -v cloudflared)
install -d -m 700 -o root -g root /etc/autopost-auth-tunnel
printf "Paste AutoPost tunnel token (input hidden): "
IFS= read -rs TOKEN
printf '\n'
if [[ -z "$TOKEN" ]]; then echo "Empty token rejected" >&2; exit 1; fi
(umask 077; printf '%s' "$TOKEN" > /etc/autopost-auth-tunnel/token)
unset TOKEN
chmod 600 /etc/autopost-auth-tunnel/token
cat > /etc/systemd/system/autopost-auth-tunnel.service <<EOF
[Unit]
Description=AutoPost Authentication Cloudflare Tunnel
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart=$CF_BIN --no-autoupdate tunnel run --token-file /etc/autopost-auth-tunnel/token
User=root
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=true
PrivateTmp=yes
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
chmod 644 /etc/systemd/system/autopost-auth-tunnel.service
systemctl daemon-reload
echo "Created isolated unit. Leave manual tunnel running until ready to switch."
echo "For cutover: stop manual cloudflared with Ctrl+C, then:"
echo "sudo systemctl enable --now autopost-auth-tunnel.service"
