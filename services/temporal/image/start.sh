#!/bin/bash
# Start Temporal for the StackBlaze catalog: schema setup, server, default
# namespace, Web UI, and Caddy (basic auth) in front of the UI.
#
# Database: the platform injects PGHOST/PGPORT/PGUSER/PGPASSWORD/PGDATABASE
# for the template's Postgres add-on. The main store uses PGDATABASE; the
# visibility store gets its own database (VISIBILITY_DBNAME), created here as
# the app user (the add-on grants it CREATEDB).
set -euo pipefail

log() { echo "[start] $*"; }
die() { echo "[start] ERROR: $*" >&2; exit 1; }

: "${PGHOST:?PGHOST is not set (no Postgres add-on?)}"
: "${PGUSER:?}" "${PGPASSWORD:?}" "${PGDATABASE:?}"
PGPORT="${PGPORT:-5432}"
VISIBILITY_DBNAME="${VISIBILITY_DBNAME:-temporal_visibility}"
DEFAULT_NAMESPACE="${DEFAULT_NAMESPACE:-default}"
DEFAULT_NAMESPACE_RETENTION="${DEFAULT_NAMESPACE_RETENTION:-72h}"
UI_BASIC_AUTH_USER="${UI_BASIC_AUTH_USER:-admin}"
UI_BASIC_AUTH_PASSWORD="${UI_BASIC_AUTH_PASSWORD:-}"

# Never serve the UI without a login.
if [ "${#UI_BASIC_AUTH_PASSWORD}" -lt 12 ]; then
  die "UI_BASIC_AUTH_PASSWORD must be set (12+ characters); refusing to start the Web UI without a login"
fi

# Server config comes from the server's embedded template (env driven).
export DB=postgres12
export POSTGRES_SEEDS="$PGHOST" DB_PORT="$PGPORT"
export POSTGRES_USER="$PGUSER" POSTGRES_PWD="$PGPASSWORD"
export DBNAME="$PGDATABASE" VISIBILITY_DBNAME
export BIND_ON_IP="${BIND_ON_IP:-0.0.0.0}"
if [ -z "${TEMPORAL_BROADCAST_ADDRESS:-}" ]; then
  TEMPORAL_BROADCAST_ADDRESS="$(getent hosts "$(hostname)" | awk '{print $1; exit}')"
fi
export TEMPORAL_BROADCAST_ADDRESS
export DYNAMIC_CONFIG_FILE_PATH="${DYNAMIC_CONFIG_FILE_PATH:-/etc/temporal/config/dynamicconfig/docker.yaml}"

sqltool() { temporal-sql-tool --plugin postgres12 --ep "$PGHOST" -p "$PGPORT" -u "$PGUSER" --pw "$PGPASSWORD" "$@"; }

# 1. Wait for a real login (not just an open port). setup-schema -v 0.0 only
#    creates the version tables if missing, so it is safe on every start.
log "waiting for Postgres at $PGHOST:$PGPORT"
start=$(date +%s)
until sqltool --db "$PGDATABASE" setup-schema -v 0.0 >/tmp/sqltool.log 2>&1; do
  if [ $(( $(date +%s) - start )) -ge 300 ]; then
    cat /tmp/sqltool.log >&2
    die "Postgres not usable after 300s"
  fi
  sleep 3
done
log "Postgres up after $(( $(date +%s) - start ))s"

# 2. Schemas (idempotent: update-schema applies only missing versions).
sqltool --db "$PGDATABASE" update-schema -d /etc/temporal/schema/postgresql/v12/temporal/versioned
if ! sqltool --db "$VISIBILITY_DBNAME" setup-schema -v 0.0 >/tmp/sqltool.log 2>&1; then
  log "creating database $VISIBILITY_DBNAME"
  sqltool --db "$VISIBILITY_DBNAME" create
  sqltool --db "$VISIBILITY_DBNAME" setup-schema -v 0.0
fi
sqltool --db "$VISIBILITY_DBNAME" update-schema -d /etc/temporal/schema/postgresql/v12/visibility/versioned
log "schemas up to date"

pids=()
cleanup() { kill -TERM "${pids[@]}" 2>/dev/null || true; wait || true; }
trap cleanup TERM INT

# 3. Server (frontend, history, matching, worker roles in one process).
temporal-server start &
pids+=($!)

log "waiting for the Temporal frontend"
start=$(date +%s)
until temporal operator cluster health --address 127.0.0.1:7233 >/dev/null 2>&1; do
  kill -0 "${pids[0]}" 2>/dev/null || die "temporal-server exited"
  [ $(( $(date +%s) - start )) -ge 240 ] && die "Temporal not healthy after 240s"
  sleep 2
done
log "Temporal healthy after $(( $(date +%s) - start ))s"

# 4. Default namespace (only when missing; never changes an existing one).
if ! temporal operator namespace describe -n "$DEFAULT_NAMESPACE" --address 127.0.0.1:7233 >/dev/null 2>&1; then
  for i in $(seq 1 30); do
    if temporal operator namespace create -n "$DEFAULT_NAMESPACE" --retention "$DEFAULT_NAMESPACE_RETENTION" --address 127.0.0.1:7233; then
      break
    fi
    [ "$i" = 30 ] && die "could not create namespace $DEFAULT_NAMESPACE"
    sleep 2
  done
fi

# 5. Web UI on 127.0.0.1-only port 8081 behind Caddy.
(
  cd /home/ui-server
  export TEMPORAL_ADDRESS=127.0.0.1:7233 TEMPORAL_UI_PORT=8081
  export TEMPORAL_DEFAULT_NAMESPACE="$DEFAULT_NAMESPACE"
  exec ./ui-server --env docker start
) &
pids+=($!)

# 6. Caddy: basic auth in front of the UI on $PORT (8080).
UI_BASIC_AUTH_HASH="$(caddy hash-password --plaintext "$UI_BASIC_AUTH_PASSWORD")"
export UI_BASIC_AUTH_USER UI_BASIC_AUTH_HASH
unset UI_BASIC_AUTH_PASSWORD
caddy run --config /etc/caddy/Caddyfile --adapter caddyfile &
pids+=($!)

log "ready: UI on :${PORT:-8080} (basic auth user $UI_BASIC_AUTH_USER), gRPC on :7233"
# Any process exiting stops the container, so the platform restarts it.
set +e
wait -n "${pids[@]}"
rc=$?
log "a process exited (rc=$rc); stopping"
cleanup
exit "$rc"
