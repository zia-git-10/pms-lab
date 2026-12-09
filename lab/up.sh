#!/usr/bin/env bash
# Start a QloApps container and install it headlessly (CLI installer).
# Re-runnable: if the container already exists and is installed, it only
# makes sure it is running and that lab/.env is valid.
#   RESET=1 lab/up.sh   -> destroy container + volume and start from scratch
set -euo pipefail

LAB_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_DIR="$(dirname "$LAB_DIR")"
ENV_FILE="$LAB_DIR/.env"
IMAGE="${QLO_IMAGE:-webkul/qloapps_docker:latest}"
NAME="${QLO_CONTAINER:-qloapps-lab}"
PORT="${QLO_PORT:-8080}"
DOCROOT=/home/qloapps/www/QloApps

log() { printf '[up] %s\n' "$*" >&2; }
rand() { python3 -c "import secrets,string,sys;a=string.ascii_uppercase+string.digits;print(''.join(secrets.choice(a) for _ in range(int(sys.argv[1]))))" "$1"; }

# --- .gitignore -------------------------------------------------------------
touch "$REPO_DIR/.gitignore"
grep -qxF 'lab/.env' "$REPO_DIR/.gitignore" || echo 'lab/.env' >> "$REPO_DIR/.gitignore"

# --- docker daemon (ephemeral VMs often don't start it) -------------------------
if ! docker info >/dev/null 2>&1; then
  log "docker daemon not reachable, trying to start dockerd"
  (nohup dockerd >/tmp/dockerd.log 2>&1 &)
  for _ in $(seq 1 30); do docker info >/dev/null 2>&1 && break; sleep 1; done
  docker info >/dev/null 2>&1 || { log "dockerd failed to start, see /tmp/dockerd.log"; exit 1; }
fi

if [ "${RESET:-0}" = "1" ]; then
  log "RESET=1: removing container $NAME and its volume"
  docker rm -f -v "$NAME" >/dev/null 2>&1 || true
  rm -f "$ENV_FILE"
fi

# --- secrets (kept in lab/.env, never echoed) ---------------------------------
# shellcheck disable=SC1090
[ -f "$ENV_FILE" ] && . "$ENV_FILE"
QLO_DB_PASSWORD="${QLO_DB_PASSWORD:-$(rand 20)}"
QLO_ADMIN_PASSWORD="${QLO_ADMIN_PASSWORD:-$(rand 16)}"
QLO_ADMIN_EMAIL="${QLO_ADMIN_EMAIL:-admin@example.com}"
QLO_KEY="${QLO_KEY:-$(rand 32)}"
QLO_URL="http://localhost:${PORT}"
umask 077
cat > "$ENV_FILE" <<ENV
QLO_URL=$QLO_URL
QLO_KEY=$QLO_KEY
QLO_CONTAINER=$NAME
QLO_DB_PASSWORD=$QLO_DB_PASSWORD
QLO_ADMIN_EMAIL=$QLO_ADMIN_EMAIL
QLO_ADMIN_PASSWORD=$QLO_ADMIN_PASSWORD
ENV
umask 022

# --- container ---------------------------------------------------------------
if ! docker inspect "$NAME" >/dev/null 2>&1; then
  docker image inspect "$IMAGE" >/dev/null 2>&1 || docker pull "$IMAGE"
  log "starting container $NAME on port $PORT"
  docker run -d --name "$NAME" -p "${PORT}:80" \
    -e MYSQL_ROOT_PASSWORD="$QLO_DB_PASSWORD" -e USER_PASSWORD="$(rand 16)" \
    -e TZ=Asia/Kolkata "$IMAGE" >/dev/null
else
  docker start "$NAME" >/dev/null
fi
for _ in $(seq 1 90); do
  docker logs "$NAME" 2>&1 | grep -q "QloApps is up" && break; sleep 2
done
docker logs "$NAME" 2>&1 | grep -q "QloApps is up" || { log "container did not come up"; docker logs "$NAME" | tail -30; exit 1; }

# After an unclean stop (VM recycled), a stale apache2.pid makes the image's
# entrypoint believe Apache is running when it is not. Detect and restart it.
if ! docker exec "$NAME" pgrep -x apache2 >/dev/null; then
  log "apache not running (stale pid file?), restarting it"
  docker exec "$NAME" bash -c 'rm -f /var/run/apache2/apache2.pid; service apache2 start' >/dev/null
fi

dx() { docker exec -u qloapps -w "$DOCROOT" "$@"; }

# --- install (CLI) ---------------------------------------------------------------
if ! docker exec "$NAME" test -f "$DOCROOT/config/settings.inc.php"; then
  log "running CLI installer (takes a few minutes)"
  dx "$NAME" php install/index_cli.php \
      --step=all --language=en --timezone=Asia/Kolkata \
      --domain="localhost:${PORT}" --base_uri=/ \
      --db_server=127.0.0.1 --db_user=root --db_password="$QLO_DB_PASSWORD" \
      --db_name=qloapps --db_clear=1 --db_create=1 --prefix=qlo_ \
      --name="Grandview Test" --country=in \
      --firstname=Lab --lastname=Admin --email="$QLO_ADMIN_EMAIL" --password="$QLO_ADMIN_PASSWORD" \
      --newsletter=0 2>&1 | grep -v -i password | tail -20
  docker exec "$NAME" test -f "$DOCROOT/config/settings.inc.php" || { log "install failed"; exit 1; }
else
  log "QloApps already installed"
fi

# --- remove install folder ----------------------------------------------------
docker exec "$NAME" rm -rf "$DOCROOT/install"

# --- lab mail catcher (QloApps mails go here, never to real guests) -----------
MAIL_HOST="$(docker network inspect bridge --format '{{(index .IPAM.Config 0).Gateway}}' 2>/dev/null || true)"
if ! (exec 3<>/dev/tcp/127.0.0.1/1025) 2>/dev/null; then
  if python3 -c "import aiosmtpd" 2>/dev/null; then
    log "starting lab/mailcatcher.py on :1025"
    (nohup python3 "$LAB_DIR/mailcatcher.py" >/tmp/mailcatcher.log 2>&1 &)
    sleep 1
  else
    log "aiosmtpd not installed: QloApps mail disabled (pip install -r lab/requirements.txt)"
    MAIL_HOST=""
  fi
fi

# --- post-install config: INR default, TZ, mail, webservice + key -----------
docker cp "$LAB_DIR/php/post_install.php" "$NAME:/tmp/post_install.php"
docker exec "$NAME" chown qloapps /tmp/post_install.php
dx -e QLO_KEY="$QLO_KEY" -e QLO_MAIL_HOST="$MAIL_HOST" "$NAME" php /tmp/post_install.php
docker exec "$NAME" rm -f /tmp/post_install.php

# --- smoke test (key is sent via header, never printed) ------------------------
# Right after a container (re)start MySQL can still be recovering and the API
# answers 500 for a few seconds, so retry for up to a minute.
for _ in $(seq 1 30); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -u "${QLO_KEY}:" "$QLO_URL/api/?output_format=JSON")
  [ "$code" = "200" ] && break
  sleep 2
done
log "API smoke test: HTTP $code"
[ "$code" = "200" ] || { log "webservice not answering"; exit 1; }
log "ready: QLO_URL=$QLO_URL (key in lab/.env)"
