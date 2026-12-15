#!/bin/sh
# pwf-compact size hook (UserPromptSubmit). Silent unless a planning-with-files file
# (task_plan.md, findings.md, progress.md) is over PWF_COMPACT_LIMIT_KB (default 30).
# Advisory only: always exits 0, never blocks a prompt.
DIR="$(dirname "$0")"
OUT="$(python3 "$DIR/pwf_compact.py" check 2>/dev/null)"
[ $? -eq 3 ] || exit 0
OVER="$(printf '%s\n' "$OUT" | awk '/OVER/{printf "%s%s (%s kB)", sep, $1, $2; sep=", "}')"
echo "[pwf-compact] Planning files over the size limit: $OVER. Use the pwf-compact skill to move closed sections to plan_ref/: now if no step is half-done, else as soon as the current step is finished."
exit 0
