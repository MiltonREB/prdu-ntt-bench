#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
[[ $# == 3 || $# == 4 ]] || { echo 'usage: run_g6d.sh BENCH_REPO NEW_OUTPUT_DIR smoke|full [EXISTING_M09B_BUILD]' >&2; exit 64; }
repo=$(realpath "$1"); out=$(realpath -m "$2"); mode=$3
[[ "$mode" == smoke || "$mode" == full ]] || exit 64
[[ ! -e "$out" ]] || { echo 'output directory already exists' >&2; exit 2; }
ref=fbbadc3d57fb318eaa7a6f39647ab58ffda184b2
(cd "$here"; sha256sum -c SHA256SUMS)
git -C "$repo" cat-file -e "$ref^{commit}"
sha256sum "$here/g6d_native.py" "$here/run_g6d.sh" "$here/prepare_g6d.py"
py=$(command -v python3)
"$py" "$here/g6d_native.py" --selftest
# Fail before compiling if the host has no real memory limit support.
sudo bash -c 'set -e; grep -qw memory /sys/fs/cgroup/cgroup.subtree_control; p=/sys/fs/cgroup/prdu-g6d-preflight-$$; mkdir "$p"; trap '\''rmdir "$p"'\'' EXIT; echo 134217728 > "$p/memory.max"; echo 0 > "$p/memory.swap.max"; test "$(cat "$p/memory.max")" = 134217728; test "$(cat "$p/memory.swap.max")" = 0; test -f "$p/memory.peak"; test -f "$p/memory.events.local"'
mkdir -p "$out"
"$py" "$here/prepare_g6d.py" "$repo" "$out/drivers" 2>&1 | tee "$out/driver-build.log"
if [[ $# == 4 ]]; then
 build=$(realpath "$4")
else
 build="$out/build"
 tmp=$(mktemp -d)
 trap 'git -C "$repo" worktree remove --force "$tmp/bench" 2>/dev/null || true; rm -rf "$tmp"' EXIT
 git -C "$repo" worktree add --detach "$tmp/bench" "$ref"
 # Reuse exact public build procedure, but remove only the final benchmark invocation.
 # Source blob checked before editing this detached, temporary copy.
 script="$tmp/bench/ib10/run_m09b.sh"
 [[ $(git hash-object "$script") == 09330a1177e277265a2ff081fc187347c2f67d75 ]]
 "$py" - "$script" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text();anchor='limit="${2:?usage: run_m09b.sh NEW_OUTPUT_DIR 2_or_4}"'
assert s.count(anchor)==1
p.with_name('run_g6b_build_only.sh').write_text(s[:s.index(anchor)])
PY
 (cd "$tmp/bench"; bash ib10/run_g6b_build_only.sh "$build") 2>&1 | tee "$out/native-build.log"
fi
sudo "$py" "$here/g6d_native.py" --build "$build" --drivers "$out/drivers" --out "$out/evidence" --mode "$mode" 2>&1 | tee "$out/benchmark.log"
