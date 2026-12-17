# SHRINCS depth-one P2MR benchmark

Synthetic fixtures, recorded timings and an offline replay for a depth-one pay-to-Merkle-root (P2MR) sizing model and a native SHRINCS verifier comparison.

## Run the replay

1. Open the [native verifier release v.1.1](https://github.com/bruce-104/shrincs-p2mr-benchmark/releases/tag/v.1.1) and download `SHRINCS-native-verifier.zip`.
2. Check the ZIP against the SHA-256 shown on the release page.
3. Extract it and run `bash replay.sh` from the extracted directory. This reruns the checks and regenerates timing tables from the recorded samples. Follow the included README for a fresh timing run.

## What it measures

The benchmark compares native C verification of stateful and stateless SHRINCS with BIP340 Schnorr verification using libsecp256k1. The published figures are verifier CPU time on one x86 host, not Bitcoin Core script execution or block throughput. All fixtures are synthetic.

For the separate block-level experiment, see the [serial regtest replay](https://github.com/bruce-104/shrincs-full-block-benchmark-replay).

## Portable verifier stack experiment

The [compact stack replay](compact-stack/) compares three four-lane implementations, including the measured stack reduction, CPU trade-off and three-worker latency.
