#!/bin/bash
# Linux x86-64, GCC 14.2. No network calls.
set -euo pipefail
umask 077
export LC_ALL=C
unset PYTHONOPTIMIZE SANITIZE CC CXX
kit=$(cd -- "$(dirname "$0")" && pwd)
release=$(realpath "${1:?Pass the path to the v.1.1 SHRINCS-native-verifier.zip}")
(cd "$kit"; sha256sum -c --quiet SHA256SUMS; python3 -B results.py)
test "$(sha256sum < "$release" | cut -d' ' -f1)" = 3df560dbf318e139c4338c34a4183f1569717e997187281970313ef0cef69808
out=$(mktemp -d)
echo "Work directory $out"
cd "$out"
unzip -q "$release"
cd shrincs-native
sha256sum -c --quiet SHA256SUMS
python3 -B "$kit/select.py"
echo '4f8e077457843cfc217c124ae01588535dad13ed57cc33064ecdb844b238fe41  positive.dat' | sha256sum -c -
PORTABLE_ONLY=1 OUT=original bash build.sh benchmark
patch -p1 --batch --fuzz=0 < "$kit/01-four-lanes.patch"
flags=(-fPIC -fno-lto -ffunction-sections -fdata-sections -Isrc -Ideps/core/src
       -DSV_PORTABLE_FOUR -fopenmp-simd -DSV_EXPLICIT_SSE2 -DSV_FORS_FOUR)
gcc -std=c11 -O3 "${flags[@]}" -c src/shrincs.c -o fixed.o
build() {
    local name=$1 level=$2
    mkdir -p "$name"
    cp src/backend.cpp "$name/simple-order.cpp"
    g++ -std=c++20 "-$level" "${flags[@]}" -fstack-usage -fvisibility=hidden \
        -c "$name/simple-order.cpp" -o "$name/$level.o"
    g++ -shared -Wl,-z,defs,--gc-sections original/bench.o fixed.o \
        original/{secp256k1,precomputed_ecmult,precomputed_ecmult_gen}.o \
        "$name/$level.o" -o "$name/$level.so"
}
build accepted O3
patch --batch --fuzz=0 src/backend.cpp < "$kit/02-reuse.patch"
build reuse O3
patch --batch --fuzz=0 src/backend.cpp < "$kit/03-linear.patch"
build linear O3
patch --batch --fuzz=0 src/backend.cpp < "$kit/04-compact.patch"
for level in O3 O2 Os; do build compact "$level"; done
sha256sum -c "$kit/builds.sha256"
gcc -std=gnu11 -O2 "$kit/stack.c" -ldl -o probe
gcc -std=gnu11 -O2 -DPUBLIC_DEFAULT "$kit/stack.c" -ldl -o wrapper
LD_BIND_NOW=1 ./probe positive.dat {accepted,reuse,linear}/O3.so compact/{O3,O2,Os}.so > depth.csv
LD_BIND_NOW=1 ./wrapper positive.dat compact/{O3,O2,Os}.so >> depth.csv
cut -d, -f1,2,4 depth.csv | sort | uniq -c
python3 -B - <<'PY'
import csv
expected = {'accepted/O3': 2360, 'reuse/O3': 2296, 'linear/O3': 3584,
            'compact/O3': 2184, 'compact/O2': 2184, 'compact/Os': 2072}
rows = list(csv.reader(open('depth.csv')))
assert __debug__ and len(rows) == 9 * 22
for name, target in expected.items():
    for api, extra in [('shrincs_verify_ex', 0), ('shrincs_verify', 32)]:
        if extra and not name.startswith('compact/'):
            continue
        obs = [(int(i), int(n)) for p, a, i, n in rows if (p, a) == (name+'.so', api)]
        assert obs == [(i, target+extra) for i in range(22)], (name, api, obs)
print('All 198 stack observations matched.')
PY
