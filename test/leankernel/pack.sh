#!/usr/bin/env bash
# Run from the checkout root. No Lean installation or exported fixtures needed.
set -euo pipefail
pack=$PWD/example/leankernel/pack
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"

# Two theorems with the same proof. Only the last may be requested.
cat > input <<'END'
{"meta":{"format":{"version":"3.2.0"}}}
{"in":1,"str":{"pre":0,"str":"P"}}
{"ie":0,"sort":0}
{"axiom":{"name":1,"levelParams":[],"type":0,"isUnsafe":false}}
{"in":2,"str":{"pre":0,"str":"h"}}
{"const":{"name":1,"us":[]},"ie":1}
{"axiom":{"name":2,"levelParams":[],"type":1,"isUnsafe":false}}
{"const":{"name":2,"us":[]},"ie":2}
{"bvar":0,"ie":3}
{"ie":4,"lam":{"binderInfo":"default","body":3,"name":0,"type":1}}
{"app":{"arg":2,"fn":4},"ie":5}
{"in":3,"str":{"pre":1,"str":"first"}}
{"thm":{"name":3,"levelParams":[],"type":1,"value":5}}
{"in":4,"str":{"pre":1,"str":"last"}}
{"thm":{"name":4,"levelParams":[],"type":1,"value":5}}
END

reject() {
    local reason=$1
    shift
    if "$@" >log 2>&1 || grep -Eq '^(checked |theorem |packed )' log; then
        cat log
        echo "expected rejection: $*" >&2
        exit 1
    fi
    grep -F "$reason" log || { cat log; exit 1; }
}

"$pack" input P.last a.tar.xz
"$pack" input P.last b.tar.xz
cmp a.tar.xz b.tar.xz
env -i PATH=/usr/bin:/bin LC_ALL=C /bin/sh -c 'tar -xJf a.tar.xz && proof/replay' >log
cat log
cmp input proof/proof.ndjson
grep -Fx "sha256 $(sha256sum input | cut -d' ' -f1)" log
grep -Fx 'theorem P.last' log
grep -Fx 'checked 4 declarations in 4 records' log
grep -Fx 'axiom P' log
grep -Fx 'axiom h' log
reject 'wrong terminal theorem' "$pack" input P.first wrong.tar.xz
test ! -e wrong.tar.xz
reject 'wrong terminal theorem' proof/check input --expect P.first
sed '$d' input >prefix
proof/check prefix
reject 'wrong terminal theorem' proof/check prefix --expect P.first
sed '$s/,"value":5//' input >missing
reject 'missing field' proof/check missing --expect P.last
sed '/"name":3,/s/"value":5/"value":0/' input >bad
reject 'theorem proof' proof/check bad --expect P.last
sed '$s/"thm"/"axiom"/; $s/"value":5/"isUnsafe":false/' input >axiom
proof/check axiom
reject 'wrong terminal theorem' proof/check axiom --expect P.last
printf 'P.first\n' >proof/expected
reject 'wrong terminal theorem' proof/replay
printf 'P.last\n' >proof/expected
printf '%064d\n' 0 >proof/input.sha256
reject 'incorrect input digest' proof/replay
printf 'extra' >>proof/proof.use
reject 'decoder:' proof/replay
echo "pack tests passed"
