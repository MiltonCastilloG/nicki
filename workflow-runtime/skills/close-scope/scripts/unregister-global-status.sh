#!/usr/bin/env bash
# Unregister task from global-status.json. Only sheep-close should call this.
# Usage: unregister-global-status.sh <workspace_root> <task_id>
# task_id is the full registry key <project>:<id> (e.g. project-jung:1), never the bare id.
# Exits 1 without writing when task_id is not a key in .tasks.
set -euo pipefail

ROOT="${1:?workspace root}"
TASK_ID="${2:?task id}"
GLOBAL="${ROOT}/global-status.json"

[[ -f "$GLOBAL" ]] || { echo "skip: no global-status.json"; exit 0; }

if ! jq -e --arg id "$TASK_ID" '.tasks | has($id)' "$GLOBAL" >/dev/null; then
  echo "error: task id '$TASK_ID' not found in $GLOBAL (expected full key <project>:<id>; known: $(jq -r '.tasks | keys | join(", ")' "$GLOBAL"))" >&2
  exit 1
fi

jq --arg id "$TASK_ID" 'del(.tasks[$id]) | if .active_task == $id then .active_task = ( .tasks | keys | .[0] // null) else . end' \
  "$GLOBAL" > "${GLOBAL}.tmp" && mv "${GLOBAL}.tmp" "$GLOBAL"

echo "unregistered: task $TASK_ID"
