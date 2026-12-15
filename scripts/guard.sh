#!/bin/sh
# Blocks commits and pushes that contain private names or likely secrets.
# Usage: guard.sh staged   (checks what is about to be committed)
#        guard.sh history  (checks every commit on every branch)
set -eu
cd "$(git rev-parse --show-toplevel)"
mode="${1:-staged}"
fail=0

secrets='AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|[?&]sig=[A-Za-z0-9%+/]{20,}|AccountKey=[A-Za-z0-9+/=]{20,}|(api[_-]?key|secret|token|password)[^A-Za-z0-9]{1,6}[A-Za-z0-9_+/-]{24,}'

deny=""
if [ -s .guard/denylist.txt ]; then
  deny=$(mktemp)
  grep -v '^[[:space:]]*$' .guard/denylist.txt > "$deny"
else
  echo "guard: .guard/denylist.txt is missing, so the private-name check is skipped" >&2
fi

if [ "$mode" = "history" ]; then
  content=$(mktemp)
  git log --all -p --no-color > "$content" 2>/dev/null || true
  if [ -n "$deny" ] && grep -n -i -F -f "$deny" "$content" | head -20 | grep .; then
    echo "guard: a private name appears in the commit history" >&2; fail=1
  fi
  if grep -n -E "$secrets" "$content" | grep -v 'scripts/guard.sh' | head -20 | grep .; then
    echo "guard: a likely secret appears in the commit history" >&2; fail=1
  fi
  rm -f "$content"
else
  if [ -n "$deny" ] && git grep --cached -n -I -i -F -f "$deny" -- . ; then
    echo "guard: a private name appears in the staged files" >&2; fail=1
  fi
  if git grep --cached -n -I -E -e "$secrets" -- . ':!scripts/guard.sh'; then
    echo "guard: a likely secret appears in the staged files" >&2; fail=1
  fi
fi

[ -n "$deny" ] && rm -f "$deny"
[ "$fail" -eq 0 ] || { echo "guard: blocked. Remove the lines above, or move them to local.toml." >&2; exit 1; }
