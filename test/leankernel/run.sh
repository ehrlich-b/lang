#!/usr/bin/env bash
# Rebuild the independent checker and its inputs. Run from the repository root.
set -euo pipefail
if [[ $(hostname) == forge || $(id -u) == 0 ]]; then
    echo 'Use an unprivileged test host other than forge.' >&2
    exit 2
fi
ulimit -v 16777216
ulimit -s 65536
mode=${1:-all}
case "$mode" in all|modules|mutations) ;; *) echo 'expected all, modules or mutations' >&2; exit 2;; esac
work=${LEANKERNEL_WORK:-$(mktemp -d)}
mkdir -p "$work"
work=$(cd "$work" && pwd)
export TMPDIR="$work" LEAN_NUM_THREADS=2
echo "artifacts $work"
src="$work/lean4export"
remote=${EXPORT_REPO:-https://github.com/leanprover/lean4export.git}
rev=cd26dd8cde59abdaac66874e05bbfd4131d8452b
toolchain=leanprover--lean4---v4.38.0-rc2
leanbin="${ELAN_HOME:-$HOME/.elan}/toolchains/$toolchain/bin"
if [[ ! -d "$src/.git" ]]; then
    timeout 120 git clone -q --no-checkout "$remote" "$src"
    timeout 15 git -C "$src" checkout -q --detach "$rev"
fi
test "$(git -C "$src" rev-parse HEAD)" = "$rev"
test -z "$(git -C "$src" status --porcelain)"
echo "leanprover/lean4export $rev"
(cd "$src" && export PATH="$leanbin:$PATH" && timeout 20 lean --version && timeout 180 lake build)

timeout 240 env JOBS=2 make build
timeout 60 env LANGBE=llvm LANGOS=linux out/lang_next example/leankernel/main.lang -o "$work/leankernel.ll"
timeout 60 clang -O2 "$work/leankernel.ll" -o "$work/leankernel"

check_export() {
    local module=$1
    local dest="$work/$module.ndjson"
    echo "exporting $*"
    (cd "$src" && PATH="$leanbin:$PATH" timeout 240 lake env .lake/build/bin/lean4export "$@") > "$dest"
    (ulimit -v 4194304; timeout 300 python3 test/leankernel/measure.py "$work/leankernel" "$dest")
}
if [[ "$mode" != mutations ]]; then
    for module in Init.Prelude Init.Notation Init.Core Init.Data.Nat.Basic Init; do
        check_export "$module"
    done
fi
if [[ "$mode" != modules ]]; then
    timeout 60 env LANGBE=llvm LANGOS=linux out/lang_next test/leankernel/terms.lang -o "$work/terms.ll"
    timeout 60 clang -O2 "$work/terms.ll" -o "$work/terms"
    (ulimit -v 4194304; timeout 10 "$work/terms")
    PATH="$leanbin:$PATH" timeout 60 lean --root=test/leankernel -o "$work/Fixtures.olean" test/leankernel/Fixtures.lean
    mapfile -t constants < test/leankernel/constants.txt
    LEAN_PATH="$work" check_export Fixtures -- "${constants[@]}"
    ulimit -v 4194304
    timeout 180 python3 test/leankernel/mutate.py "$work/Fixtures.ndjson" "$work/mutations" \
        --check "$work/leankernel"
fi
