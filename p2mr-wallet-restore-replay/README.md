# P2MR mixed-policy recovery on a second wallet

This offline synthetic regtest replay asks whether a second Bitcoin Core-derived wallet can reproduce the **exact same six funded outputs** from native P2MR tree descriptors. It uses Ark-0's provisional `tmr()` parser from the unmodified Ark-0 M5 release. The original experiment used a different Bitcoin Core-derived research build, not stock Bitcoin Core. This is not a proposed backup format or a post-quantum signing test.

| Test at height 102 | Exact outpoints | Amount |
|---|---:|---:|
| Native `tmr()`, both candidate policies | 3 of 6 | 2,880,025 sat |
| Same after unload/reload and SQLite backup restore | 3 of 6 | 2,880,025 sat |
| Separate fixed-script `raw()` watch-only control | 6 of 6 | 6,950,560 sat |

The older two-leaf Schnorr policy reproduced all 20 catalogued scripts and addresses, including its three funded outputs (two distinct scripts). For the newer three-leaf policy, a syntactically accepted Miniscript rendering compiled the delayed leaf with `CSV VERIFY`; the exact funded leaf uses `CSV DROP`. Recomputing both trees from the public fixture keys showed precisely the two different output commitments returned by the descriptor test at each index. The tested nested `raw()` expression could have described the exact leaf bytes, but this parser only allows `raw()` at the top level. This is a compatibility boundary of the tested descriptor syntax, not a consensus bug or a claim that no P2MR tree descriptor could ever support these scripts.

No spend was submitted. There are no private keys, binaries, peer connections, real funds, test-network state or third-party configuration in this replay. The original funding transaction is `e957c44ae76f4bc4036541590a9b266f6a6f681c07cc167f2bdb7c03ffa567e0`. Every output is independently queried and checked against the pinned fixture by transaction ID, output index, scriptPubKey and integer satoshis. The original fixture was made on bitcoin-hashcover/bitcoin at `4c336d64cf471d601f71f3a977fc706adaaaac28` using the BIP 360 reference at bitcoin-hashcover/bips `d8af116806fadf8092167b71ec69bda1fa772659`; the replay itself does not need those builds.

## Replay

1. Obtain the Linux x86-64 archive from [Ark-0 release ark0-node-m5](https://github.com/duncan0k/bitcoin-p2mr-patches/releases/tag/ark0-node-m5), published at source revision `cbe7601`. Verify the signed release manifest using the [upstream verification instructions](https://github.com/duncan0k/bitcoin-p2mr-patches/blob/ark0-node-m5/ark0/JOIN.md). The examined archive SHA-256 is `216488877a857d9880a5a214061b06d52ce4317abbf2961e06039beb48c98e35` and the driver separately requires the exact signed-manifest bitcoind SHA-256 `3927523aa69ba6b7ee7a14f31fdef21632acffc7a66938ed9ba1ebf894105988`.
2. Use Python 3.10+ and a compatible Linux runtime with glibc 2.39+, libevent core/extra/pthreads and SQLite. Verified on Debian 13 using libevent 2.1.13-stable-1~deb13u1. The executable runs only on a disposable, P2P-disabled regtest data directory.
3. From this directory run:

```sh
sha256sum -c SHA256SUMS
python3 -IB replay.py --ark0-bitcoind /path/to/ark0-node-m5/bin/bitcoind --output fresh-result.json
cmp evidence.json fresh-result.json
```

A new output path is required. `fixture.json` contains the synthetic scripts and expected outpoints, `funding-blocks.hex` is the exact 102-block history ending with funding, and `evidence.json` records the expected and actual RPC results. The replay does not assert native descriptor signing, map a raw script import into a spendable descriptor, test hardware or test deployed Bitcoin.
