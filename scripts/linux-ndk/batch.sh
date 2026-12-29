set -euo pipefail
source "$(dirname "$0")/env.sh"
export PYTHONPATH="$(cd "$(dirname "$0")/../.." && pwd)${PYTHONPATH:+:$PYTHONPATH}"
(( $# >= 2 )) || { echo 'batch.sh OUTPUT SOURCE...' >&2; exit 2; }
exec 9>"$FCA_DEPS/batch.lock"
flock -n 9 || { echo 'FCA busy' >&2; exit 1; }
mkdir -- "$1"
out=$(realpath "$1")
shift
status=0
i=0
for src in "$@"; do
    i=$((i+1))
    if python3 -m fca apk "$src" --trust --jobs 2 --output "$out/$i" >"$out/$i.log" 2>&1; then
        code=0
    else
        code=$?
        status=1
    fi
    printf '%s\t%s\t%s\n' "$i" "$code" "$src" | tee -a "$out/results.tsv"
done
exit "$status"
