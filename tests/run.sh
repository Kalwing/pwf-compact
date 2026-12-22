#!/bin/sh
# Self-contained tests for pwf_compact.py and size-hook.sh. Run: sh tests/run.sh
# Builds throwaway planning files in a temp dir; touches nothing else.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PC="$ROOT/skills/compact-pwf/scripts/pwf_compact.py"
HOOK="$ROOT/skills/compact-pwf/scripts/size-hook.sh"
T="$(mktemp -d)"
trap 'command rm -rf "$T"' EXIT
FAILS=0
ok()   { echo "ok   $1"; }
fail() { echo "FAIL $1"; FAILS=$((FAILS + 1)); }
pc()   { python3 "$PC" "$@"; }

cd "$T" && git init -q .
cat > task_plan.md <<'EOF'
# Task Plan: demo

## Goal
Ship the demo.

## Phase 2 — Parser (done)
**Status:** complete
- [x] tokenizer
### Notes on Phase 2
- edge case: empty input

```markdown
## Not a heading (inside a fence)
```

## Phase 3 — Output (done)
**Status:** complete

## Phase 4 — Docs
**Status:** in_progress
EOF
printf '# Findings\n\n## Tokenizer speed\n- 3 ms per file.\n' > findings.md
printf '# Progress\n\n## Session 1\n- started.\n' > progress.md
cp task_plan.md orig.md

# 1. an ambiguous match moves nothing
if pc archive task_plan.md "Phase" >/dev/null 2>&1; then fail "ambiguous match accepted"
elif cmp -s task_plan.md orig.md; then ok "ambiguous match refused, file untouched"
else fail "ambiguous match changed the file"; fi

# 2. a section holding another one cannot be moved twice in one call
if pc archive task_plan.md "Phase 2 —" "Notes on Phase 2" 2>&1 | grep -q "overlap"; then ok "overlapping matches refused"
else fail "overlap not refused"; fi

# 3. archive: verbatim, ids in file order, children tagged, fence ignored, gitignore added
OUT="$(pc archive task_plan.md "Phase 3" "Phase 2 —")"
echo "$OUT" | grep -q "^P01  Phase 2" && echo "$OUT" | grep -q "^P02  Notes on Phase 2" \
  && echo "$OUT" | grep -q "^P03  Phase 3" && ok "ids in file order, child heading tagged" \
  || fail "unexpected ids: $OUT"
grep -q "^## Not a heading" plan_ref/plan.md && ! grep -q "\[P0.\] Not a heading" plan_ref/plan.md \
  && ok "heading inside a code fence left alone" || fail "fenced heading tagged"
grep -q "Phase 4" task_plan.md && ! grep -q "Phase 2\|Phase 3" task_plan.md \
  && ok "moved sections gone, live phase kept" || fail "wrong sections left in task_plan.md"
python3 - "$T" <<'EOF' && ok "archived text identical to the original" || fail "archive not verbatim"
import re, sys
t = open(sys.argv[1] + "/plan_ref/plan.md").read()
body = re.sub(r"^(#{2,3}) \[P\d+\] ", r"\1 ", t[t.find("\n---\n") + 5:], flags=re.M)
orig = open(sys.argv[1] + "/orig.md").read()
blocks = [b for b in re.split(r"\n\n(?=## )", body.strip("\n"))]
sys.exit(0 if all(b in orig for b in blocks) and len(blocks) == 2 else 1)
EOF
git check-ignore -q plan_ref/plan.md && ok ".gitignore covers plan_ref/" || fail "plan_ref/ not ignored"

# 4. an archived heading cannot be archived again; ids keep counting
printf '\n## Phase 5 — Release (done)\n**Status:** complete\n' >> task_plan.md
pc archive task_plan.md "Phase 5" | grep -q "^P04  Phase 5" && ok "ids continue (P04)" || fail "ids did not continue"

# 5. show and note
pc show p01 | grep -q "edge case: empty input" && ok "show prints a section with its children" || fail "show"
pc show P99 >/dev/null 2>&1 && fail "show accepted an unknown id" || ok "show refuses an unknown id"
pc note P03 "superseded by P04" >/dev/null && pc show P03 | sed -n 3p | grep -q "pwf-compact note" \
  && ok "note added under the heading" || fail "note"

# 6. verify
printf '\n## Closed phases\n| 2 | parser | P01 |\n' >> task_plan.md
pc verify >/dev/null && ok "verify: cited ids exist" || fail "verify rejected a known id"
printf -- '- see P77\n' >> task_plan.md
pc verify >/dev/null 2>&1 && fail "verify missed an unknown id" || ok "verify reports an unknown id"

# 7. findings and progress use their own prefixes
pc archive findings.md "Tokenizer" | grep -q "^F01" && pc archive progress.md "Session 1" | grep -q "^S01" \
  && ok "F and S ids" || fail "F/S ids"

# 8. check and the hook
pc check >/dev/null; [ $? -eq 0 ] && ok "check: under the limit" || fail "check under the limit"
[ -z "$(sh "$HOOK")" ] && ok "hook silent under the limit" || fail "hook spoke under the limit"
PWF_COMPACT_LIMIT_KB=0 sh "$HOOK" | grep -q "over the size limit" && ok "hook warns over the limit" \
  || fail "hook silent over the limit"
(cd / && [ -z "$(sh "$HOOK")" ]) && ok "hook silent without a plan" || fail "hook spoke without a plan"

echo
[ "$FAILS" -eq 0 ] && echo "all tests passed" || echo "$FAILS test(s) failed"
exit "$FAILS"
