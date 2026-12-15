#!/usr/bin/env bash
# Run every automated check for the services a change touches.
# Usage: verify.sh [--base REF] [backend|frontend|all]...
# With no service named, the services are taken from the files changed since REF (default: main).
set -u

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(git -C "$here" rev-parse --show-toplevel)" || exit 2
base="main"
services=""

while [ $# -gt 0 ]; do
  case "$1" in
    --base) [ $# -ge 2 ] || { echo "--base needs a ref" >&2; exit 2; }; base="$2"; shift 2 ;;
    all) services="backend frontend"; shift ;;
    backend|frontend) services="$services $1"; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [ -z "$services" ]; then
  merge_base="$(git -C "$root" merge-base HEAD "$base")" || exit 2
  changed="$(git -C "$root" diff --name-only "$merge_base"; git -C "$root" ls-files --others --exclude-standard)"
  for service in backend frontend; do
    if grep -q "^$service/" <<<"$changed"; then services="$services $service"; fi
  done
  if [ -z "$services" ]; then
    echo "No service files changed since $base; nothing to verify."
    exit 0
  fi
fi

results=""
failed=0
check() { # name, directory, command...
  local name="$1" dir="$2"; shift 2
  echo "=== $name"
  if (cd "$root/$dir" && "$@"); then
    results="$results
PASS  $name"
  else
    results="$results
FAIL  $name"
    failed=1
  fi
}

for service in $services; do
  case "$service" in
    backend)
      check "python conventions" . python3 "$here/check_conventions.py" --base "$base" backend
      check "backend unit tests" backend pipenv run pytest app -q --disable-warnings
      ;;
    frontend)
      check "frontend types" frontend npx --no-install tsc --noEmit --incremental false
      check "frontend lint" frontend npx --no-install eslint
      ;;
  esac
done

echo
echo "=== summary$results"
echo "NOT RUN  api_test/ suites (they need running servers and a loaded model)"
exit "$failed"
