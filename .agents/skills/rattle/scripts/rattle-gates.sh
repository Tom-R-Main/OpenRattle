#!/usr/bin/env bash
# Shim: the hygiene and preflight gates live in check_rattle_hygiene.py.
# Uses only bash builtins so it works even with a minimal PATH.
dir="${BASH_SOURCE[0]%/*}"
[[ "$dir" == "${BASH_SOURCE[0]}" ]] && dir=.
for py in python3 /usr/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if command -v "$py" >/dev/null 2>&1; then
    exec "$py" "$dir/check_rattle_hygiene.py" "$@"
  fi
done
printf '[rattle-gates] error: python3 not found\n' >&2
exit 127
