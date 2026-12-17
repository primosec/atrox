#!/usr/bin/env bash
set -euo pipefail

readonly PYTHON_CANDIDATES=(python3.14 python3.13 python3.12 python3.11 python3)
readonly VERSION_CHECK='import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
readonly SCRIPT_DIR

fail() {
    printf '[erro] %s\n' "$1" >&2
    shift
    local line
    for line in "$@"; do
        printf '       %s\n' "$line" >&2
    done
    exit 1
}

print_python_hints() {
    printf '       %s\n' \
        "Arch Linux:      sudo pacman -S --needed python" \
        "Debian/Ubuntu:   sudo apt install python3 python3-venv" \
        "Fedora:          sudo dnf install python3" >&2
}

is_supported_python() {
    "$1" -c "$VERSION_CHECK" >/dev/null 2>&1
}

find_python() {
    local candidate
    for candidate in "${PYTHON_CANDIDATES[@]}"; do
        if command -v "$candidate" >/dev/null 2>&1 && is_supported_python "$candidate"; then
            command -v "$candidate"
            return 0
        fi
    done
    return 1
}

refuse_root() {
    if [[ "$(id -u)" -eq 0 ]]; then
        fail "O ATROX nunca é executado como root." "Execute ./run.sh como usuário comum."
    fi
}

require_venv_support() {
    local python="$1"
    local modules="import venv"
    if [[ ! -d "$SCRIPT_DIR/.venv" ]]; then
        modules="import venv, ensurepip"
    fi
    if ! "$python" -c "$modules" >/dev/null 2>&1; then
        printf '[erro] %s\n' "O módulo venv do Python não está disponível em $python." >&2
        print_python_hints
        exit 1
    fi
}

main() {
    refuse_root
    local python
    if [[ -n "${ATROX_PYTHON:-}" ]]; then
        is_supported_python "$ATROX_PYTHON" ||
            fail "ATROX_PYTHON aponta para um interpretador inválido ou anterior ao Python 3.11: $ATROX_PYTHON"
        python="$ATROX_PYTHON"
    elif ! python="$(find_python)"; then
        printf '[erro] %s\n' "Python 3.11 ou superior não encontrado no PATH." >&2
        print_python_hints
        exit 1
    fi
    require_venv_support "$python"
    ATROX_INVOCATION_DIR="$(pwd -P)"
    export ATROX_INVOCATION_DIR
    cd -- "$SCRIPT_DIR"
    exec "$python" -m installer "$@"
}

main "$@"
