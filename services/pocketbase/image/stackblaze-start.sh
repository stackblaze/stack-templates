#!/bin/sh
# StackBlaze start script: one PocketBase per data directory.
#
# PocketBase keeps its data in SQLite (WAL mode) on the app volume. On the
# platform that volume is JuiceFS (ReadWriteMany) and a redeploy is a rolling
# update: the new pod starts while the old one still serves. SQLite's WAL
# index (pb_data/*-shm) is shared memory and only coherent within one host, so
# when the two pods land on different nodes the new server overwrote writes the
# old one had just acknowledged (measured on dev, 2026-11-13). The pods hand
# the volume over instead:
#
# 1. A pod's first start writes its name to pb_data/.takeover. The marker in
#    /tmp (an emptyDir, kept across container restarts) makes sure a container
#    restart never claims the volume back.
# 2. A running server whose pod no longer owns .takeover is stopped cleanly
#    (SIGTERM: PocketBase finishes its requests and closes the database).
# 3. PocketBase only starts while this script holds an exclusive flock on
#    pb_data/.instance.lock (JuiceFS locks are cluster wide), and the lock is
#    released only after the PocketBase process has exited and closed every
#    database file. Two servers never have the database open at once.
#
# When the platform's Recreate rollout is live the old pod is gone before the
# new one starts, and all of this is a no-op.
set -eu

data=/pb/pb_data
me=$(hostname)
marker=/tmp/.stackblaze-takeover-sent

if [ ! -e "$marker" ]; then
  echo "$me" > "$data/.takeover.$me"
  mv -f "$data/.takeover.$me" "$data/.takeover"
  : > "$marker"
fi

exec 9>"$data/.instance.lock"
echo "[stackblaze] waiting for the data lock"
flock -x 9
echo "[stackblaze] data lock held: starting PocketBase"

# The server must not inherit the lock fd: the lock is released when this
# script exits, after the server is gone.
/pb/pocketbase "$@" 9>&- &
pb=$!
trap 'kill -TERM "$pb" 2>/dev/null || true' TERM INT

(
  while sleep 2; do
    owner=$(cat "$data/.takeover" 2>/dev/null || true)
    if [ -n "$owner" ] && [ "$owner" != "$me" ]; then
      echo "[stackblaze] $owner takes over the data volume: stopping this server"
      kill -TERM "$pb" 2>/dev/null || true
      exit 0
    fi
  done
) 9>&- &
watcher=$!

set +e
wait "$pb"
rc=$?
# wait returns early when a trapped signal arrives; wait for the real exit.
while kill -0 "$pb" 2>/dev/null; do
  wait "$pb"
  rc=$?
done
kill "$watcher" 2>/dev/null
exit "$rc"
