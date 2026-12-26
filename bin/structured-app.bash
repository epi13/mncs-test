# Shared transport for the structured native applications. Each launcher
# pins its own descriptor and grants. The caller has already enabled -euo.
if [[ $# -ne "$arity" ]]; then
    echo "usage: ${0##*/} $usage" >&2
    exit 2
fi
for path in "$@"; do
    case "$path" in
        /*|*..*)
            echo "error: artifact paths must be relative without '..': $path" >&2
            exit 2
            ;;
    esac
done

MNCS_BIN="${MNCS:-mncs}"
if ! command -v "$MNCS_BIN" >/dev/null 2>&1 && [[ ! -x "$MNCS_BIN" ]]; then
    echo "error: native mncs compiler/runtime not found; set MNCS to the trusted bootstrap executable" >&2
    exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DESCRIPTOR="$SCRIPT_DIR/../native-applications/$descriptor.json"
if [[ ! -f "$DESCRIPTOR" ]]; then
    echo "error: application descriptor is unavailable: $DESCRIPTOR" >&2
    exit 3
fi

# Toolchain-scoped artifact cache: debug and release builds of the same
# source produce mutually unvalidating artifacts, so each toolchain binary
# gets its own cache namespace. An explicit
# MNCS_NATIVE_APPLICATION_CACHE_DIR still wins when set.
CACHE_ARGS=()
if [[ -z "${MNCS_NATIVE_APPLICATION_CACHE_DIR:-}" ]]; then
    if command -v sha256sum >/dev/null 2>&1; then
        _MNCS_RESOLVED="$(command -v "$MNCS_BIN" 2>/dev/null || printf '%s' "$MNCS_BIN")"
        _MNCS_CANON="$(realpath -m "$_MNCS_RESOLVED" 2>/dev/null || printf '%s' "$_MNCS_RESOLVED")"
        _MNCS_SCOPE="$(printf '%s' "$_MNCS_CANON" | sha256sum | cut -c1-16)"
        common=$(git -C "$SCRIPT_DIR/.." rev-parse --path-format=absolute --git-common-dir 2>/dev/null || true)
        root="$SCRIPT_DIR/../native-applications/.mncs/toolchains"
        if [[ "$common" == /* && -d "$common" && -w "$common" ]]; then
            root="$common/mncs-native-application-cache"
        fi
        CACHE_ARGS=(--cache-dir "$root/$_MNCS_SCOPE")
    fi
fi

exec "$MNCS_BIN" run-app "$DESCRIPTOR" "${CACHE_ARGS[@]}" \
    "${grants[@]}" --step-budget 1048576 -- "$@"
