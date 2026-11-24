#!/bin/sh
set -eu
ENV_FILE=/etc/autopost-accounts-stage.env
UNIT_FILE=/etc/systemd/system/autopost-accounts-stage.service
if [ ! -e "$ENV_FILE" ]; then
    ( umask 077
      secret=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')
      cat > "$ENV_FILE" <<EOF
AUTH_SESSION_SECRET=$secret
AUTH_ENFORCE=true
AUTH_COOKIE_SECURE=true
GUEST_TOOL_ACCESS_ENABLED=false
PUBLISH_RUNTIME_ENABLED=false
PUBLISH_EXECUTION_ENABLED=false
DATABASE_URL=postgresql+psycopg:///autopost_accounts_stage?host=/var/run/postgresql
ACCOUNTS_PUBLIC_ORIGIN=https://accounts.invalid
EOF
    )
fi
chmod 600 "$ENV_FILE"
chown root:root "$ENV_FILE"
cat > "$UNIT_FILE" <<'EOF'
[Unit]
Description=AutoPost Accounts Staging (local-only)
Wants=postgresql.service
After=network.target postgresql.service

[Service]
Type=simple
User=autopoststage
Group=autopoststage
WorkingDirectory=/opt/autopost-accounts
EnvironmentFile=/etc/autopost-accounts-stage.env
ExecStart=/opt/autopost-accounts/.venv/bin/uvicorn accounts_staging:create_app --factory --host 127.0.0.1 --port 18082 --no-access-log --no-server-header
Restart=on-failure
RestartSec=4
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=true
PrivateTmp=yes
ReadWritePaths=/opt/autopost-accounts
MemoryMax=768M
CPUQuota=60%

[Install]
WantedBy=multi-user.target
EOF
chmod 644 "$UNIT_FILE"
systemctl daemon-reload
systemctl enable --now autopost-accounts-stage.service
