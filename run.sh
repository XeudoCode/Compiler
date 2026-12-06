#!/usr/bin/env bash
# Run from any working directory. Leave the input path relative to the caller.
set -u
root="$(cd -- "$(dirname -- "$0")" && pwd)"
export PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1
python_candidates() {
    if [[ -n "${HANOK_PYTHON:-}" ]]; then
        printf '%s\n' "$HANOK_PYTHON"
    else
        # Search all PATH matches, including interpreters behind a Windows Store alias.
        type -aP python python3 2>/dev/null
    fi
}

python_bin=""
while IFS= read -r candidate; do
    if probe=$("$candidate" -I -c 'import sys; print(sys.version_info >= (3, 10))' 2>/dev/null) &&
       [[ "${probe%$'\r'}" == True ]]; then
        python_bin="$candidate"
        break
    fi
done < <(python_candidates)

if [[ -z "$python_bin" ]]; then
    printf 'run.sh:1:1: error[RUN001]: Python 3.10+ runtime unavailable\n' >&2
    exit 1
fi
case "${1:-}" in
    build|merge) ;;
    *) set -- phase "$@" ;;
esac
exec "$python_bin" -B "$root/miniusd/__main__.py" "$@"
