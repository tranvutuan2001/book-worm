#!/usr/bin/env bash
# Run every automated check for the services a change touches.
# Usage: verify.sh [--base REF] [backend|llm-server|frontend|all]...
# With no service named, the services are taken from the files changed since REF (default: main).
set -u

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(git -C "$here" rev-parse --show-toplevel)" || exit 2
base="main"
services=""

while [ $# -gt 0 ]; do
  case "$1" in
    --base) [ $# -ge 2 ] || { echo "--base needs a ref" >&2; exit 2; }; base="$2"; shift 2 ;;
    all) services="backend llm-server frontend"; shift ;;
    backend|llm-server|frontend) services="$services $1"; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [ -z "$services" ]; then
  merge_base="$(git -C "$root" merge-base HEAD "$base")" || exit 2
  changed="$(git -C "$root" diff --name-only "$merge_base"; git -C "$root" ls-files --others --exclude-standard)"
  for service in backend llm-server frontend; do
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

python_services=""
for service in $services; do
  case "$service" in backend|llm-server) python_services="$python_services $service" ;; esac
done

python_checked=0
for service in $services; do
  case "$service" in
    backend|llm-server)
      if [ "$python_checked" -eq 0 ]; then
        # shellcheck disable=SC2086  # the service list is meant to split
        check "python conventions" . python3 "$here/check_conventions.py" --base "$base" $python_services
        python_checked=1
      fi
      check "$service unit tests" "$service" pipenv run pytest app -q --disable-warnings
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
