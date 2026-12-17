# Stack use in the portable stateless SHRINCS verifier

On the measured Linux x86-64 build, a rolling SHA-256 schedule reduced the deepest observed stack write from **3,584 to 2,184 bytes** (39.1%). Compared with the earlier 2,296-byte implementation, it saved 112 bytes and used 4.95% less paired thread CPU time. The linear schedule still used less direct CPU time. Three-worker latency at the 95th percentile increased on the shared VM.

This is a verifier experiment on synthetic inputs. It makes no change to the draft, the signature format or consensus rules.

## Reproduce the measurements

From the repository root, run `python3 -B compact-stack/results.py` to reconstruct the timing statistics using the included numerical observations. No build or download is needed for this step.

For a fresh stack check, download [SHRINCS-native-verifier.zip from v.1.1](https://github.com/bruce-104/shrincs-p2mr-benchmark/releases/tag/v.1.1). Pass its path to the following command.

```sh
bash compact-stack/replay.sh /path/to/SHRINCS-native-verifier.zip
```

Use Linux x86-64, GCC and G++ 14.2 (Debian 14.2.0-19), GNU binutils 2.44, glibc 2.41, Python 3.12, Bash, Git, GNU patch, coreutils, tar, gzip, unzip and an executable temporary directory. The script verifies the ZIP against SHA-256 `3df560dbf318e139c4338c34a4183f1569717e997187281970313ef0cef69808`, checks its manifest, builds offline in a fresh directory and checks [source and binary pins](builds.sha256). Different toolchains may fail the binary checks. The script prints the working directory and keeps its outputs there.

The [last patch](04-compact.patch) is the change under test. The preceding patches recreate the byte-index four-lane baseline, the earlier schedule-reuse implementation and the linear speed comparator from the public release. The replay applies them in order. It tests the portable build only. There is no dependency on a private checkout. The public stack subset contains the 22 positive stateless cases already in v.1.1, including empty and long messages. The pinned Python reference verifies each before the C entry points run.

## What changes

The linear implementation keeps 64 four-lane words. The compact implementation keeps the latest 16 in 256 bytes. It reads all four inputs to a new schedule word before overwriting the oldest one. Once compression finishes, the beginning of the schedule holds the result.

For WOTS, the common prefix state is stored once as eight scalar words. Word four is temporarily zero during prefix calculation. Its chain-specific contribution is restored in the two affected state words, and the original word remains in the schedule. FORS runs all 64 rounds. Keeping the compressor separate limits simultaneous register use. For size builds, inlining the inner round helper avoids a separate frame and extra spills. No state persists across calls.

## Stack in bytes

| Variant | Backend | GCC WOTS frame | GCC FORS frame | Forced portable high-water | Automatic wrapper high-water |
| --- | --- | ---: | ---: | ---: | ---: |
| Four lanes, byte indices | -O3 | 928 | 464 | 2,360 | — |
| Reuse | -O3 | 864 | 464 | 2,296 | — |
| Linear | -O3 | 2,040 | 968 | 3,584 | — |
| Compact | -O3 | 752 | 272 | 2,184 | 2,216 |
| Compact | -O2 | 752 | 272 | 2,184 | 2,216 |
| Compact | -Os | 632 | 272 | 2,072 | 2,104 |

The C objects were fixed at `-O3`. The C++20 backend used `-fPIC -fno-lto -ffunction-sections -fdata-sections -fopenmp-simd -fstack-usage -fvisibility=hidden` with `SV_PORTABLE_FOUR`, `SV_EXPLICIT_SSE2` and `SV_FORS_FOUR`. No SHA-NI code was selected. The compiler's per-function figures in the generated `.su` files exclude callees. The `-Os` WOTS frame is dynamic and bounded.

The probe calls `shrincs_verify_ex` in portable mode and separately `shrincs_verify` in automatic mode. It measures the deepest changed byte on a warm alternate stack between guard pages, taking the maximum over eight fill patterns. Measurements include call overhead and possible red-zone writes. This is an observation for these binaries and inputs, with no general worst-case guarantee. In a separate fresh-page observation all five timed or compact builds brought one 4 KiB stack page into residency. Committed memory was not measured.

## Recorded timings

| Test | Build | CPU median | CPU p95 | Wall median | Wall p95 |
| --- | --- | ---: | ---: | ---: | ---: |
| Direct, µs per call | Reuse | 236.35 | 363.31 | 236.44 | 366.34 |
| Direct, µs per call | Linear | 220.90 | 348.52 | 221.08 | 361.29 |
| Direct, µs per call | Compact | 223.69 | 336.78 | 224.17 | 341.03 |
| Stateless, 3 workers, ms per block | Reuse | 201.89 | 340.69 | 71.40 | 127.96 |
| Stateless, 3 workers, ms per block | Linear | 180.59 | 330.44 | 66.19 | 114.50 |
| Stateless, 3 workers, ms per block | Compact | 176.40 | 426.65 | 63.65 | 136.71 |

Direct measurements use thread CPU and wall time from `time_shrincs` on one logical CPU. Each observation averages ten calls. The 648 groups use 18 held-out signatures over six passes, for 38,880 verifications. Block measurements use process CPU and elapsed time around offline `ProcessNewBlock` validation with the caller participating alongside the indicated workers. Each block has 623 inputs. The main three-worker comparison has 36 matched groups and 72 runs per build. The other cells have 18 groups each. P95 is the nearest rank of the pooled observations.

### Paired time reductions for compact

Positive values mean lower time. Each group contains two labels per binary. Sum each pair, compute the relative reduction within the group, then take the median. This differs from dividing the pooled medians.

| Workload | CPU vs reuse | Wall vs reuse | CPU vs linear | Wall vs linear |
| --- | ---: | ---: | ---: | ---: |
| Direct | +4.95% | +4.89% | −2.33% | −2.14% |
| Stateless, 3 workers | +9.96% | +11.74% | +1.05% | +1.34% |
| Stateless, 1 worker | +3.88% | +3.33% | −3.91% | −3.49% |
| Mixed, 3 workers | +4.74% | +5.62% | −4.24% | −3.30% |
| Schnorr control, 3 workers | +0.61% | −0.05% | +6.40% | +5.12% |

The mixed case assigns 312 inputs to SHRINCS and 311 different inputs to Schnorr. Each input has one scheme. The Schnorr control bypasses the changed code. Its wall result moved by 5.12% against linear, and the two labels of the same compact binary differed by 2.80% in the three-worker stateless comparison. The 1.34% paired wall difference against linear is inconclusive. The measured 22.21 ms p95 increase deserves a repeat on a dedicated host. Timing used a shared virtualised Xeon Platinum 8370C with serialized benchmark jobs.

### Evidence and scope

[Samples](samples.csv) records each group in label order, with CPU and wall nanoseconds for each label. The order column gives the actual run sequence using indices 0–5. The first two labels are reuse, then linear, then compact. Direct rows specify a fixture index and record offset. Block rows use a workload and worker count. [The analysis](results.py) checks sequence balance and reports duplicate-label controls.

The original study checked 1,869 block signatures and 22 conformance records against an independent Python implementation. All 54 offline audits and 540 timed block validations passed. The experimental block driver SHA-256 was `c225a2195efad3b115a8e6c82fff9445ac23d363196a412f5e47d9922a530748`. The length-prefixed input stream SHA-256 was `033234cb03eb6032c565539962ca0916ecbedad35a40cbfd12c750906667a48a` (message, signature, context, public key, each preceded by an eight-byte big-endian length). The public replay recalculates timing statistics and reruns the 22-case stack check. It does not reproduce fresh block timings or ship the driver, block corpus or executables.

The release pins [the SHRINCS draft](https://github.com/SHRINCS/shrincs-bip/tree/aba7b302fbd97059a52f06c3feb2acde9d3f56e0) and carries the original Bitcoin Core and libsecp256k1 notices. The patches use its SHA-256 primitives. See [NOTICE](NOTICE). This experimental code and analysis were prepared with AI assistance.
