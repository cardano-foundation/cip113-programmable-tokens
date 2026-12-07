# Official Deployments

CIP-113 has two layers. The **core framework** in this repository is
deployed **once per network**, and every programmable token on that network
shares it: one custody address, one registry, one set of protocol parameters.
**Modules**, the rules a particular token obeys (denylist, KYC, freeze and
seize, and so on), are deployed separately by each issuer and registered
against the core. This page records the official core deployments. It does
not cover modules.

All three deployments run core **`0.0.1`**, commit
[`6b75ba3`](https://github.com/cardano-foundation/cip113-programmable-tokens/commit/6b75ba3286b4692ca23059ff51285db357fb09c6)
(tag [`v0.0.1`](https://github.com/cardano-foundation/cip113-programmable-tokens/releases/tag/v0.0.1)),
built with Aiken `v1.1.23+8949565`. The blueprint `plutus.json` at that commit
has sha256 `b6c8cb096a15e02f1b9c719fb8c617b624c1aa7719f2258d45faa3e8f144e7b9`.

| Network | Bootstrap transaction | Deployed | Registry policy | Upgrade authority |
|---|---|---|---|---|
| Mainnet | [`bfefbd22…650cdb72`](https://cexplorer.io/tx/bfefbd222e40d88f5d4454e92b24062533070f41a3e25c0a23383264650cdb72) | 2026-10-02 | [`484e733d…d60e3075`](https://cexplorer.io/policy/484e733d122af44e6101988bcc47ed261a7af5c43c797e89d60e3075) | 2-of-2 multisig |
| Preprod | [`f4118e53…88f5c896`](https://preprod.cexplorer.io/tx/f4118e53fc0fac1dddf96c6dcc3b4670265f25558d9943feb4ee564488f5c896) | 2026-10-02 | [`3083d387…d409222a`](https://preprod.cexplorer.io/policy/3083d387537f9318b6ff5aeab7de5f5629d26495319b8fafd409222a) | 2-of-3 multisig |
| Preview | [`8e9668a6…c83d00f9`](https://preview.cexplorer.io/tx/8e9668a6432ea4567bb1deba919c0f76adcce8373d6d89d1a06faee2c83d00f9) | 2026-10-02 | [`e5b339ef…e0fec09a`](https://preview.cexplorer.io/policy/e5b339ef5b16d6c460759aca1d60e5e045a6f01da4a11b4ee0fec09a) | 1-of-2 multisig |

The full records are committed under [`deployments/`](../deployments/). Each
one is byte-identical to the record the reference platform
([cip113-programmable-tokens-platform](https://github.com/cardano-foundation/cip113-programmable-tokens-platform))
ships and serves.

## Table of Contents

1. [How these records are verified](#how-these-records-are-verified)
2. [Deployment configuration](#deployment-configuration)
3. [Who can change a deployment](#who-can-change-a-deployment)
4. [Mainnet](#mainnet)
5. [Preprod](#preprod)
6. [Preview](#preview)
7. [Verify it yourself](#verify-it-yourself)
8. [Building against a deployment](#building-against-a-deployment)

---

## How these records are verified

Every core validator is **parameterised**, mostly on the transaction inputs
its one-shot policies consumed and on the hashes of the validators deployed
before it. So no deployed hash can be compared directly with `plutus.json`.
Each record was checked in three independent ways, as of 2026-12-04:

| Check | Mainnet | Preprod | Preview |
|---|---|---|---|
| **Recomputed from source.** [`verify-deployment.py`](../.github/scripts/verify-deployment.py) applies the recorded parameters to `plutus.json` at `6b75ba3` and compares every hash. CI runs it on every build. | ✅ all | ✅ all | ✅ all |
| **uplc.link** ([mainnet](https://uplc.link/registry), [preprod](https://preprod.uplc.link/registry), [preview](https://preview.uplc.link/registry)). The source-verification registry built every script from this repository at `6b75ba3` and matched the on-chain hashes, recorded on chain under metadata label 1984. | ✅ all 11 core scripts | ✅ all 11 core scripts | ✅ all 11 core scripts |
| **On chain.** The protocol-params datum names exactly the recorded dispatcher, `issuance_logic`, `transfer`, `third_party` and upgrade authority, with no pending handover. Every reference-script UTxO is unspent and carries the recorded script. | ✅ | ✅ | ✅ |

Each deployment registered itself with uplc.link **inside its own bootstrap
transaction**. That registration is also where the `always_fail` nonce comes
from: the bootstrap record stores only the resulting hash, so the nonces are
copied into [`deployments/manifest.json`](../deployments/manifest.json).

Each network has its own uplc.link instance. Look up a script by hash at
`https://api.uplc.link`, `https://preprod-api.uplc.link` or
`https://preview-api.uplc.link`, under `/api/v1/scripts/by-hash/<hash>` (the
links in the per-network tables below).

> **A "VERIFIED" entry on uplc.link is not by itself the official deployment.**
> Many test and development deployments of the same code are registered too,
> especially on the testnets, and every one of them verifies. The official
> deployment is the entry whose transaction is the **bootstrap transaction**
> listed on this page.

## Deployment configuration

Three settings are chosen at deployment time and are the same on all three
networks:

- **Unfracking is disabled.** The `unfracking` validator is built, deployed
  and published as a reference script, but the dispatcher
  `programmable_logic_global` was compiled with the 28-byte all-zero hash in
  its `unfracking_hash` parameter (the record's
  `programmableLogicGlobal.unfrackingParameter`) instead of the unfracking
  script's real hash. An `UnfrackingAct` redeemer requires a withdrawal from
  that credential (`validators/programmable_logic_global.ak:71-77`). No known
  script has that hash, and producing one would mean breaking blake2b-224.
  So no holder-driven restructuring transaction can succeed on these
  deployments; ordinary transfers and third-party actions are unaffected. Turning unfracking on later is a protocol upgrade: a new
  dispatcher instance compiled with the real hash, written into
  `programmable_logic_global_cred` by the upgrade authority. No token
  address moves, because the custody script never changes.
- **`max_inline_datum_bytes` is `1024`.** It is baked into `transfer`,
  `third_party`, `unfracking` and `issuance_logic`. See
  [The `max_inline_datum_bytes` deployment invariant](./02-ARCHITECTURE.md#the-max_inline_datum_bytes-deployment-invariant).
- **The reference scripts are locked permanently.** They sit at the
  `always_fail` address, which no transaction can spend from, so the
  reference inputs listed below cannot be moved or removed by anyone.

## Who can change a deployment

There are two independent authorities, with very different reach.

**1. The protocol upgrade authority** (one per network, held by
`upgrade_multisig`). It can rewrite the mutable fields of the
protocol-params datum: the dispatcher, the `issuance_logic`, `transfer` and
`third_party` credentials. That is how a fix or a new feature, such as enabling
unfracking, reaches every token at once. It can also hand authority over to a
new credential in two phases: nominate, then the nominee activates itself.

Its reach is deliberately wide. By pointing the protocol at a new dispatcher it
can install **any** rules for the shared machinery, and the code says so
directly: "The upgrade authority could already drain every token by installing
a permissive dispatcher" (`validators/issuance_logic.ak:14-16`). What it cannot
do, whoever holds it, is move a token address, change the shape of an output
that already exists, or edit any single token's own hooks in the registry. See
[What an upgrade can reach](./02-ARCHITECTURE.md#what-an-upgrade-can-reach)
and [What no authority can do](./02-ARCHITECTURE.md#what-no-authority-can-do).
Trust in a deployment is therefore trust in this approval tree.

The tree lives in a config UTxO. Changing signers is an update to that UTxO,
and must be approved by the **current** tree.

| Network | Approval tree | Rotations / upgrades since deployment (as of 2026-12-04) |
|---|---|---|
| Mainnet | `AtLeast 2` of 2 key signatures, no time lock or recovery branch | none |
| Preprod | `AtLeast 2` of 3 key signatures | none |
| Preview | `AtLeast 1` of 2 key signatures | none |

The testnet signer sets are separate from mainnet's. On mainnet both keys must
sign every upgrade and every signer rotation, so losing either key freezes the
protocol configuration as it stands. Tokens keep working; only further
upgrades become impossible.

**2. Each token's own lifecycle authority** (one per token, chosen by its
issuer). This is the module's `minting_logic_script` credential. It can update
the token's registry node in place, swapping its transfer, third-party and
unfracking logic and its global-state reference. It is what decides whether
a token's rules can change after launch. See
[Registry-node update authority](./03-CONTROL-SCOPE-AND-THIRD-PARTY-ACTIONS.md#32-registry-node-update-authority).
The protocol upgrade authority has no code path into a registry node, so it
cannot change these per-token hooks. It can only change the shared machinery
every token is checked against.

---

## Mainnet

Record: [`deployments/mainnet.json`](../deployments/mainnet.json) · live: `https://mainnet-indexer.programmabletokens.xyz/api/v1/protocol/bootstrap`

### Identity

| | |
|---|---|
| Core version | `0.0.1` — commit [`6b75ba3`](https://github.com/cardano-foundation/cip113-programmable-tokens/commit/6b75ba3286b4692ca23059ff51285db357fb09c6) |
| Bootstrap transaction | [`bfefbd222e40d88f5d4454e92b24062533070f41a3e25c0a23383264650cdb72`](https://cexplorer.io/tx/bfefbd222e40d88f5d4454e92b24062533070f41a3e25c0a23383264650cdb72) |
| Deployed | 2026-10-02 14:17 UTC |
| Protocol-params policy | [`3a511ec25af655c1aef31d0d9c0c6154eae7321045b1fa46fac55ecd`](https://cexplorer.io/policy/3a511ec25af655c1aef31d0d9c0c6154eae7321045b1fa46fac55ecd) |
| Protocol-params UTxO | [`bfefbd222e40d88f5d4454e92b24062533070f41a3e25c0a23383264650cdb72#0`](https://cexplorer.io/tx/bfefbd222e40d88f5d4454e92b24062533070f41a3e25c0a23383264650cdb72) at [`addr1wya9z8kzttm9tsdw7vwsm8qvv92w4eejzpzmr7jxltz4angjdhxsc`](https://cexplorer.io/address/addr1wya9z8kzttm9tsdw7vwsm8qvv92w4eejzpzmr7jxltz4angjdhxsc) |
| Registry policy (`registry_node_cs`) | [`484e733d122af44e6101988bcc47ed261a7af5c43c797e89d60e3075`](https://cexplorer.io/policy/484e733d122af44e6101988bcc47ed261a7af5c43c797e89d60e3075) |
| Issuance template policy (`IssuanceCborHex`) | [`8151b7a3d4c17bfd1d3779c2726e76a06db47e36ba6c160d9a2d60f6`](https://cexplorer.io/policy/8151b7a3d4c17bfd1d3779c2726e76a06db47e36ba6c160d9a2d60f6) |
| `max_inline_datum_bytes` | `1024` |

### Scripts

| Validator | Script hash | Reference script UTxO |
|---|---|---|
| `programmable_logic_base` (custody — every holder's payment credential) | [`d91d08e381f8ef95ffbb3f8048f020d7361ded8f3abfdf66c25fa838`](https://cexplorer.io/script/d91d08e381f8ef95ffbb3f8048f020d7361ded8f3abfdf66c25fa838) · [uplc.link](https://api.uplc.link/api/v1/scripts/by-hash/d91d08e381f8ef95ffbb3f8048f020d7361ded8f3abfdf66c25fa838) | [`6f25126164d14e6675f5ec09e8e2a0addfe303d8f49879d74eeeccf9c7d52d37#0`](https://cexplorer.io/tx/6f25126164d14e6675f5ec09e8e2a0addfe303d8f49879d74eeeccf9c7d52d37) |
| `programmable_logic_global` (dispatcher) | [`46b61f0584f21481b22ea18f945e48ac4148f50fc3ade494a7762440`](https://cexplorer.io/script/46b61f0584f21481b22ea18f945e48ac4148f50fc3ade494a7762440) · [uplc.link](https://api.uplc.link/api/v1/scripts/by-hash/46b61f0584f21481b22ea18f945e48ac4148f50fc3ade494a7762440) | [`6f25126164d14e6675f5ec09e8e2a0addfe303d8f49879d74eeeccf9c7d52d37#1`](https://cexplorer.io/tx/6f25126164d14e6675f5ec09e8e2a0addfe303d8f49879d74eeeccf9c7d52d37) |
| `transfer` | [`cb418959c00d6779e176fcf6227824a6ac3b5bea7a672ef66a216dae`](https://cexplorer.io/script/cb418959c00d6779e176fcf6227824a6ac3b5bea7a672ef66a216dae) · [uplc.link](https://api.uplc.link/api/v1/scripts/by-hash/cb418959c00d6779e176fcf6227824a6ac3b5bea7a672ef66a216dae) | [`6f25126164d14e6675f5ec09e8e2a0addfe303d8f49879d74eeeccf9c7d52d37#2`](https://cexplorer.io/tx/6f25126164d14e6675f5ec09e8e2a0addfe303d8f49879d74eeeccf9c7d52d37) |
| `third_party` | [`92e307862c5374ee78f3cfdaaa45447f7f0db6776d54fa5f8df1a85c`](https://cexplorer.io/script/92e307862c5374ee78f3cfdaaa45447f7f0db6776d54fa5f8df1a85c) · [uplc.link](https://api.uplc.link/api/v1/scripts/by-hash/92e307862c5374ee78f3cfdaaa45447f7f0db6776d54fa5f8df1a85c) | [`6f25126164d14e6675f5ec09e8e2a0addfe303d8f49879d74eeeccf9c7d52d37#3`](https://cexplorer.io/tx/6f25126164d14e6675f5ec09e8e2a0addfe303d8f49879d74eeeccf9c7d52d37) |
| `unfracking` (deployed, not reachable — see below) | [`d431d4cba00d664acb127bb391c211086ca72fe570fd85f139af578e`](https://cexplorer.io/script/d431d4cba00d664acb127bb391c211086ca72fe570fd85f139af578e) · [uplc.link](https://api.uplc.link/api/v1/scripts/by-hash/d431d4cba00d664acb127bb391c211086ca72fe570fd85f139af578e) | [`6f25126164d14e6675f5ec09e8e2a0addfe303d8f49879d74eeeccf9c7d52d37#4`](https://cexplorer.io/tx/6f25126164d14e6675f5ec09e8e2a0addfe303d8f49879d74eeeccf9c7d52d37) |
| `issuance_logic` | [`ed3fb7e046b4f3387e0749fb46847dbc15e85e61aaa76558f968136d`](https://cexplorer.io/script/ed3fb7e046b4f3387e0749fb46847dbc15e85e61aaa76558f968136d) · [uplc.link](https://api.uplc.link/api/v1/scripts/by-hash/ed3fb7e046b4f3387e0749fb46847dbc15e85e61aaa76558f968136d) | [`6f25126164d14e6675f5ec09e8e2a0addfe303d8f49879d74eeeccf9c7d52d37#5`](https://cexplorer.io/tx/6f25126164d14e6675f5ec09e8e2a0addfe303d8f49879d74eeeccf9c7d52d37) |
| `upgrade_multisig` (upgrade authority) | [`2ab871806b01d07fe7d93bf45ff4ce97bd156d168d7a08078ac8a517`](https://cexplorer.io/script/2ab871806b01d07fe7d93bf45ff4ce97bd156d168d7a08078ac8a517) · [uplc.link](https://api.uplc.link/api/v1/scripts/by-hash/2ab871806b01d07fe7d93bf45ff4ce97bd156d168d7a08078ac8a517) | [`6f25126164d14e6675f5ec09e8e2a0addfe303d8f49879d74eeeccf9c7d52d37#6`](https://cexplorer.io/tx/6f25126164d14e6675f5ec09e8e2a0addfe303d8f49879d74eeeccf9c7d52d37) |
| `registry` (mint + spend) | [`484e733d122af44e6101988bcc47ed261a7af5c43c797e89d60e3075`](https://cexplorer.io/script/484e733d122af44e6101988bcc47ed261a7af5c43c797e89d60e3075) · [uplc.link](https://api.uplc.link/api/v1/scripts/by-hash/484e733d122af44e6101988bcc47ed261a7af5c43c797e89d60e3075) | — |
| `protocol_params` (mint + spend) | [`3a511ec25af655c1aef31d0d9c0c6154eae7321045b1fa46fac55ecd`](https://cexplorer.io/script/3a511ec25af655c1aef31d0d9c0c6154eae7321045b1fa46fac55ecd) · [uplc.link](https://api.uplc.link/api/v1/scripts/by-hash/3a511ec25af655c1aef31d0d9c0c6154eae7321045b1fa46fac55ecd) | — |
| `issuance_cbor_hex_mint` | [`8151b7a3d4c17bfd1d3779c2726e76a06db47e36ba6c160d9a2d60f6`](https://cexplorer.io/script/8151b7a3d4c17bfd1d3779c2726e76a06db47e36ba6c160d9a2d60f6) · [uplc.link](https://api.uplc.link/api/v1/scripts/by-hash/8151b7a3d4c17bfd1d3779c2726e76a06db47e36ba6c160d9a2d60f6) | — |
| `always_fail` (holds the reference scripts) | [`75ca74b539789793532627e82c9a2368a9ebad577d797597a9f9a0d5`](https://cexplorer.io/script/75ca74b539789793532627e82c9a2368a9ebad577d797597a9f9a0d5) · [uplc.link](https://api.uplc.link/api/v1/scripts/by-hash/75ca74b539789793532627e82c9a2368a9ebad577d797597a9f9a0d5) | — |

The reference scripts all sit at the `always_fail` address [`addr1w96u5a9489uf0y6nycn7sty6yd52n6ad2a7hjavh48u6p4gg4vvnm`](https://cexplorer.io/address/addr1w96u5a9489uf0y6nycn7sty6yd52n6ad2a7hjavh48u6p4gg4vvnm), which no transaction can spend from, so they can never be removed.

### Upgrade authority

| | |
|---|---|
| `upgrade_cred` | `upgrade_multisig` [`2ab871806b01d07fe7d93bf45ff4ce97bd156d168d7a08078ac8a517`](https://cexplorer.io/script/2ab871806b01d07fe7d93bf45ff4ce97bd156d168d7a08078ac8a517) · [uplc.link](https://api.uplc.link/api/v1/scripts/by-hash/2ab871806b01d07fe7d93bf45ff4ce97bd156d168d7a08078ac8a517) |
| Config UTxO | [`2223d4bbb46ae0cda5758df7612ee8615503a1b2fc528277ba6ee13904b3fff5#0`](https://cexplorer.io/tx/2223d4bbb46ae0cda5758df7612ee8615503a1b2fc528277ba6ee13904b3fff5) at [`addr1wy4tsuvqdvqaqll8myalghl5e6tm69tdz6xh5zq83ty229cnpcevx`](https://cexplorer.io/address/addr1wy4tsuvqdvqaqll8myalghl5e6tm69tdz6xh5zq83ty229cnpcevx) |
| Approval tree | `AtLeast 2` of 2 key signatures |
| Signer 1 (key hash) | `ffcae599349ef174c2fdfc1d884b8e9a4e13b1cf15747d71d4ecb867` |
| Signer 2 (key hash) | `d6c5fc7363c6eca28d5eba0cd8157161d3f473e3d2f57cbcdfcb2ade` |

## Preprod

Record: [`deployments/preprod.json`](../deployments/preprod.json) · live: `https://preprod-indexer.programmabletokens.xyz/api/v1/protocol/bootstrap` · app: <https://preprod.programmabletokens.xyz>

### Identity

| | |
|---|---|
| Core version | `0.0.1` — commit [`6b75ba3`](https://github.com/cardano-foundation/cip113-programmable-tokens/commit/6b75ba3286b4692ca23059ff51285db357fb09c6) |
| Bootstrap transaction | [`f4118e53fc0fac1dddf96c6dcc3b4670265f25558d9943feb4ee564488f5c896`](https://preprod.cexplorer.io/tx/f4118e53fc0fac1dddf96c6dcc3b4670265f25558d9943feb4ee564488f5c896) |
| Deployed | 2026-10-02 11:56 UTC |
| Protocol-params policy | [`b4a18f212ea3415750f709f3516357b1a72bd30346d194e563af3b00`](https://preprod.cexplorer.io/policy/b4a18f212ea3415750f709f3516357b1a72bd30346d194e563af3b00) |
| Protocol-params UTxO | [`f4118e53fc0fac1dddf96c6dcc3b4670265f25558d9943feb4ee564488f5c896#0`](https://preprod.cexplorer.io/tx/f4118e53fc0fac1dddf96c6dcc3b4670265f25558d9943feb4ee564488f5c896) at [`addr_test1wz62rrep9635z46s7uylx5tr27c6w27nqdrdr989vwhnkqqvhlg0n`](https://preprod.cexplorer.io/address/addr_test1wz62rrep9635z46s7uylx5tr27c6w27nqdrdr989vwhnkqqvhlg0n) |
| Registry policy (`registry_node_cs`) | [`3083d387537f9318b6ff5aeab7de5f5629d26495319b8fafd409222a`](https://preprod.cexplorer.io/policy/3083d387537f9318b6ff5aeab7de5f5629d26495319b8fafd409222a) |
| Issuance template policy (`IssuanceCborHex`) | [`aeb9c3fbfa1150f128f5806e797c84294cfb4936a061fcf5d3975ca7`](https://preprod.cexplorer.io/policy/aeb9c3fbfa1150f128f5806e797c84294cfb4936a061fcf5d3975ca7) |
| `max_inline_datum_bytes` | `1024` |

### Scripts

| Validator | Script hash | Reference script UTxO |
|---|---|---|
| `programmable_logic_base` (custody — every holder's payment credential) | [`be59f7750a5d947bb649e70d574d066791ec34a1dfee2a087c8511e3`](https://preprod.cexplorer.io/script/be59f7750a5d947bb649e70d574d066791ec34a1dfee2a087c8511e3) · [uplc.link](https://preprod-api.uplc.link/api/v1/scripts/by-hash/be59f7750a5d947bb649e70d574d066791ec34a1dfee2a087c8511e3) | [`e24679be141c1b99a49f47fcdc3e46ad09571baf0f8fa0d5b0d6094d55267b59#0`](https://preprod.cexplorer.io/tx/e24679be141c1b99a49f47fcdc3e46ad09571baf0f8fa0d5b0d6094d55267b59) |
| `programmable_logic_global` (dispatcher) | [`b4e81fa9a3291025cd279067daf4e43578d4c3f759e5490958f58cf6`](https://preprod.cexplorer.io/script/b4e81fa9a3291025cd279067daf4e43578d4c3f759e5490958f58cf6) · [uplc.link](https://preprod-api.uplc.link/api/v1/scripts/by-hash/b4e81fa9a3291025cd279067daf4e43578d4c3f759e5490958f58cf6) | [`e24679be141c1b99a49f47fcdc3e46ad09571baf0f8fa0d5b0d6094d55267b59#1`](https://preprod.cexplorer.io/tx/e24679be141c1b99a49f47fcdc3e46ad09571baf0f8fa0d5b0d6094d55267b59) |
| `transfer` | [`5ff03dd084ec86a164dbf9bfe890605fe9fcba8d6657328eab8bb350`](https://preprod.cexplorer.io/script/5ff03dd084ec86a164dbf9bfe890605fe9fcba8d6657328eab8bb350) · [uplc.link](https://preprod-api.uplc.link/api/v1/scripts/by-hash/5ff03dd084ec86a164dbf9bfe890605fe9fcba8d6657328eab8bb350) | [`e24679be141c1b99a49f47fcdc3e46ad09571baf0f8fa0d5b0d6094d55267b59#2`](https://preprod.cexplorer.io/tx/e24679be141c1b99a49f47fcdc3e46ad09571baf0f8fa0d5b0d6094d55267b59) |
| `third_party` | [`4bd96a9082194ff43ddd10d3092167f5856375959ff0ca1e1478ef6a`](https://preprod.cexplorer.io/script/4bd96a9082194ff43ddd10d3092167f5856375959ff0ca1e1478ef6a) · [uplc.link](https://preprod-api.uplc.link/api/v1/scripts/by-hash/4bd96a9082194ff43ddd10d3092167f5856375959ff0ca1e1478ef6a) | [`e24679be141c1b99a49f47fcdc3e46ad09571baf0f8fa0d5b0d6094d55267b59#3`](https://preprod.cexplorer.io/tx/e24679be141c1b99a49f47fcdc3e46ad09571baf0f8fa0d5b0d6094d55267b59) |
| `unfracking` (deployed, not reachable — see below) | [`e0a7938719cf21dfb39454c6dfb180207c52b006c02293b9cce37f18`](https://preprod.cexplorer.io/script/e0a7938719cf21dfb39454c6dfb180207c52b006c02293b9cce37f18) · [uplc.link](https://preprod-api.uplc.link/api/v1/scripts/by-hash/e0a7938719cf21dfb39454c6dfb180207c52b006c02293b9cce37f18) | [`e24679be141c1b99a49f47fcdc3e46ad09571baf0f8fa0d5b0d6094d55267b59#4`](https://preprod.cexplorer.io/tx/e24679be141c1b99a49f47fcdc3e46ad09571baf0f8fa0d5b0d6094d55267b59) |
| `issuance_logic` | [`23b58b985141fe5ffd2eb93c5ee4fa0e11d46a934c2837c0230071fd`](https://preprod.cexplorer.io/script/23b58b985141fe5ffd2eb93c5ee4fa0e11d46a934c2837c0230071fd) · [uplc.link](https://preprod-api.uplc.link/api/v1/scripts/by-hash/23b58b985141fe5ffd2eb93c5ee4fa0e11d46a934c2837c0230071fd) | [`e24679be141c1b99a49f47fcdc3e46ad09571baf0f8fa0d5b0d6094d55267b59#5`](https://preprod.cexplorer.io/tx/e24679be141c1b99a49f47fcdc3e46ad09571baf0f8fa0d5b0d6094d55267b59) |
| `upgrade_multisig` (upgrade authority) | [`2bb086c379276cbdd8571eecbc16c33512a93068d6a2359ab63b2e1b`](https://preprod.cexplorer.io/script/2bb086c379276cbdd8571eecbc16c33512a93068d6a2359ab63b2e1b) · [uplc.link](https://preprod-api.uplc.link/api/v1/scripts/by-hash/2bb086c379276cbdd8571eecbc16c33512a93068d6a2359ab63b2e1b) | [`e24679be141c1b99a49f47fcdc3e46ad09571baf0f8fa0d5b0d6094d55267b59#6`](https://preprod.cexplorer.io/tx/e24679be141c1b99a49f47fcdc3e46ad09571baf0f8fa0d5b0d6094d55267b59) |
| `registry` (mint + spend) | [`3083d387537f9318b6ff5aeab7de5f5629d26495319b8fafd409222a`](https://preprod.cexplorer.io/script/3083d387537f9318b6ff5aeab7de5f5629d26495319b8fafd409222a) · [uplc.link](https://preprod-api.uplc.link/api/v1/scripts/by-hash/3083d387537f9318b6ff5aeab7de5f5629d26495319b8fafd409222a) | — |
| `protocol_params` (mint + spend) | [`b4a18f212ea3415750f709f3516357b1a72bd30346d194e563af3b00`](https://preprod.cexplorer.io/script/b4a18f212ea3415750f709f3516357b1a72bd30346d194e563af3b00) · [uplc.link](https://preprod-api.uplc.link/api/v1/scripts/by-hash/b4a18f212ea3415750f709f3516357b1a72bd30346d194e563af3b00) | — |
| `issuance_cbor_hex_mint` | [`aeb9c3fbfa1150f128f5806e797c84294cfb4936a061fcf5d3975ca7`](https://preprod.cexplorer.io/script/aeb9c3fbfa1150f128f5806e797c84294cfb4936a061fcf5d3975ca7) · [uplc.link](https://preprod-api.uplc.link/api/v1/scripts/by-hash/aeb9c3fbfa1150f128f5806e797c84294cfb4936a061fcf5d3975ca7) | — |
| `always_fail` (holds the reference scripts) | [`4bbe11a924a833ea06b488439409365ec41e270046fd9bef59c8b02d`](https://preprod.cexplorer.io/script/4bbe11a924a833ea06b488439409365ec41e270046fd9bef59c8b02d) · [uplc.link](https://preprod-api.uplc.link/api/v1/scripts/by-hash/4bbe11a924a833ea06b488439409365ec41e270046fd9bef59c8b02d) | — |

The reference scripts all sit at the `always_fail` address [`addr_test1wp9muydfyj5r86sxkjyy89qfxe0vg838qpr0mxl0t8ytqtgm35xpj`](https://preprod.cexplorer.io/address/addr_test1wp9muydfyj5r86sxkjyy89qfxe0vg838qpr0mxl0t8ytqtgm35xpj), which no transaction can spend from, so they can never be removed.

### Upgrade authority

| | |
|---|---|
| `upgrade_cred` | `upgrade_multisig` [`2bb086c379276cbdd8571eecbc16c33512a93068d6a2359ab63b2e1b`](https://preprod.cexplorer.io/script/2bb086c379276cbdd8571eecbc16c33512a93068d6a2359ab63b2e1b) · [uplc.link](https://preprod-api.uplc.link/api/v1/scripts/by-hash/2bb086c379276cbdd8571eecbc16c33512a93068d6a2359ab63b2e1b) |
| Config UTxO | [`62e79b133ea52fd57488bb22d6e0a16035fb721da4379374e91b74cb2290b2c7#0`](https://preprod.cexplorer.io/tx/62e79b133ea52fd57488bb22d6e0a16035fb721da4379374e91b74cb2290b2c7) at [`addr_test1wq4mppkr0ynke0wc2u0we0qkcv6392fsdrt2ydv6kcajuxctckvxu`](https://preprod.cexplorer.io/address/addr_test1wq4mppkr0ynke0wc2u0we0qkcv6392fsdrt2ydv6kcajuxctckvxu) |
| Approval tree | `AtLeast 2` of 3 key signatures |
| Signer 1 (key hash) | `09d50e34d5d8976e5b9f455b92d6c72a9e7184d7eb242bbb07fffe44` |
| Signer 2 (key hash) | `501752daf1f96f14d9ab97a02e9df3492dc92dbb042a83db29434aac` |
| Signer 3 (key hash) | `4d4e7a126eae5203909b39b4099587209639c5a713ff80fc6258e744` |

## Preview

Record: [`deployments/preview.json`](../deployments/preview.json) · live: `https://preview-indexer.programmabletokens.xyz/api/v1/protocol/bootstrap` · app: <https://preview.programmabletokens.xyz>

### Identity

| | |
|---|---|
| Core version | `0.0.1` — commit [`6b75ba3`](https://github.com/cardano-foundation/cip113-programmable-tokens/commit/6b75ba3286b4692ca23059ff51285db357fb09c6) |
| Bootstrap transaction | [`8e9668a6432ea4567bb1deba919c0f76adcce8373d6d89d1a06faee2c83d00f9`](https://preview.cexplorer.io/tx/8e9668a6432ea4567bb1deba919c0f76adcce8373d6d89d1a06faee2c83d00f9) |
| Deployed | 2026-10-02 11:29 UTC |
| Protocol-params policy | [`1d2026310c70f07ac25e39d591055723f5f8a84ac0de229eb0525720`](https://preview.cexplorer.io/policy/1d2026310c70f07ac25e39d591055723f5f8a84ac0de229eb0525720) |
| Protocol-params UTxO | [`8e9668a6432ea4567bb1deba919c0f76adcce8373d6d89d1a06faee2c83d00f9#0`](https://preview.cexplorer.io/tx/8e9668a6432ea4567bb1deba919c0f76adcce8373d6d89d1a06faee2c83d00f9) at [`addr_test1wqwjqf33p3c0q7kztcuatyg92u3lt79gftqdug57kpf9wgqcmhu3w`](https://preview.cexplorer.io/address/addr_test1wqwjqf33p3c0q7kztcuatyg92u3lt79gftqdug57kpf9wgqcmhu3w) |
| Registry policy (`registry_node_cs`) | [`e5b339ef5b16d6c460759aca1d60e5e045a6f01da4a11b4ee0fec09a`](https://preview.cexplorer.io/policy/e5b339ef5b16d6c460759aca1d60e5e045a6f01da4a11b4ee0fec09a) |
| Issuance template policy (`IssuanceCborHex`) | [`aed824ff0432c6e40c4cc7381890496dd5bcb9e2fa39af7c8abd88c3`](https://preview.cexplorer.io/policy/aed824ff0432c6e40c4cc7381890496dd5bcb9e2fa39af7c8abd88c3) |
| `max_inline_datum_bytes` | `1024` |

### Scripts

| Validator | Script hash | Reference script UTxO |
|---|---|---|
| `programmable_logic_base` (custody — every holder's payment credential) | [`35622813d81ba2d6e068c7d52f6fdad5aa2a5d84b212ec3e28716c16`](https://preview.cexplorer.io/script/35622813d81ba2d6e068c7d52f6fdad5aa2a5d84b212ec3e28716c16) · [uplc.link](https://preview-api.uplc.link/api/v1/scripts/by-hash/35622813d81ba2d6e068c7d52f6fdad5aa2a5d84b212ec3e28716c16) | [`f543e7b8126102afa7bae9e790d5616d8eff0671635900d9bf33c21a72ccb6dd#0`](https://preview.cexplorer.io/tx/f543e7b8126102afa7bae9e790d5616d8eff0671635900d9bf33c21a72ccb6dd) |
| `programmable_logic_global` (dispatcher) | [`3b212b37b1a1fb334539c42e7473376a7fc15b60c26ae0fd4d06279e`](https://preview.cexplorer.io/script/3b212b37b1a1fb334539c42e7473376a7fc15b60c26ae0fd4d06279e) · [uplc.link](https://preview-api.uplc.link/api/v1/scripts/by-hash/3b212b37b1a1fb334539c42e7473376a7fc15b60c26ae0fd4d06279e) | [`f543e7b8126102afa7bae9e790d5616d8eff0671635900d9bf33c21a72ccb6dd#1`](https://preview.cexplorer.io/tx/f543e7b8126102afa7bae9e790d5616d8eff0671635900d9bf33c21a72ccb6dd) |
| `transfer` | [`5fe7c82a32a69e5839e9da77e1e9992c1e55f7d372c3d58d8f744ef7`](https://preview.cexplorer.io/script/5fe7c82a32a69e5839e9da77e1e9992c1e55f7d372c3d58d8f744ef7) · [uplc.link](https://preview-api.uplc.link/api/v1/scripts/by-hash/5fe7c82a32a69e5839e9da77e1e9992c1e55f7d372c3d58d8f744ef7) | [`f543e7b8126102afa7bae9e790d5616d8eff0671635900d9bf33c21a72ccb6dd#2`](https://preview.cexplorer.io/tx/f543e7b8126102afa7bae9e790d5616d8eff0671635900d9bf33c21a72ccb6dd) |
| `third_party` | [`4c601638f4ee5ad3ba71d4d1b8a0b24b9117b7b3a679c66a96dfb7c6`](https://preview.cexplorer.io/script/4c601638f4ee5ad3ba71d4d1b8a0b24b9117b7b3a679c66a96dfb7c6) · [uplc.link](https://preview-api.uplc.link/api/v1/scripts/by-hash/4c601638f4ee5ad3ba71d4d1b8a0b24b9117b7b3a679c66a96dfb7c6) | [`f543e7b8126102afa7bae9e790d5616d8eff0671635900d9bf33c21a72ccb6dd#3`](https://preview.cexplorer.io/tx/f543e7b8126102afa7bae9e790d5616d8eff0671635900d9bf33c21a72ccb6dd) |
| `unfracking` (deployed, not reachable — see below) | [`2798c1fcdc5f2b2b4ab9a72ce68add485d81915c5430e4ac79afc87b`](https://preview.cexplorer.io/script/2798c1fcdc5f2b2b4ab9a72ce68add485d81915c5430e4ac79afc87b) · [uplc.link](https://preview-api.uplc.link/api/v1/scripts/by-hash/2798c1fcdc5f2b2b4ab9a72ce68add485d81915c5430e4ac79afc87b) | [`f543e7b8126102afa7bae9e790d5616d8eff0671635900d9bf33c21a72ccb6dd#4`](https://preview.cexplorer.io/tx/f543e7b8126102afa7bae9e790d5616d8eff0671635900d9bf33c21a72ccb6dd) |
| `issuance_logic` | [`621131d2df1acfdad5928a34572834cde904502441d6d41c642a10f6`](https://preview.cexplorer.io/script/621131d2df1acfdad5928a34572834cde904502441d6d41c642a10f6) · [uplc.link](https://preview-api.uplc.link/api/v1/scripts/by-hash/621131d2df1acfdad5928a34572834cde904502441d6d41c642a10f6) | [`f543e7b8126102afa7bae9e790d5616d8eff0671635900d9bf33c21a72ccb6dd#5`](https://preview.cexplorer.io/tx/f543e7b8126102afa7bae9e790d5616d8eff0671635900d9bf33c21a72ccb6dd) |
| `upgrade_multisig` (upgrade authority) | [`03322dd0912f1c36b67cce2aa5cebe8ff1dde6c7dbf365206b07e2fd`](https://preview.cexplorer.io/script/03322dd0912f1c36b67cce2aa5cebe8ff1dde6c7dbf365206b07e2fd) · [uplc.link](https://preview-api.uplc.link/api/v1/scripts/by-hash/03322dd0912f1c36b67cce2aa5cebe8ff1dde6c7dbf365206b07e2fd) | [`f543e7b8126102afa7bae9e790d5616d8eff0671635900d9bf33c21a72ccb6dd#6`](https://preview.cexplorer.io/tx/f543e7b8126102afa7bae9e790d5616d8eff0671635900d9bf33c21a72ccb6dd) |
| `registry` (mint + spend) | [`e5b339ef5b16d6c460759aca1d60e5e045a6f01da4a11b4ee0fec09a`](https://preview.cexplorer.io/script/e5b339ef5b16d6c460759aca1d60e5e045a6f01da4a11b4ee0fec09a) · [uplc.link](https://preview-api.uplc.link/api/v1/scripts/by-hash/e5b339ef5b16d6c460759aca1d60e5e045a6f01da4a11b4ee0fec09a) | — |
| `protocol_params` (mint + spend) | [`1d2026310c70f07ac25e39d591055723f5f8a84ac0de229eb0525720`](https://preview.cexplorer.io/script/1d2026310c70f07ac25e39d591055723f5f8a84ac0de229eb0525720) · [uplc.link](https://preview-api.uplc.link/api/v1/scripts/by-hash/1d2026310c70f07ac25e39d591055723f5f8a84ac0de229eb0525720) | — |
| `issuance_cbor_hex_mint` | [`aed824ff0432c6e40c4cc7381890496dd5bcb9e2fa39af7c8abd88c3`](https://preview.cexplorer.io/script/aed824ff0432c6e40c4cc7381890496dd5bcb9e2fa39af7c8abd88c3) · [uplc.link](https://preview-api.uplc.link/api/v1/scripts/by-hash/aed824ff0432c6e40c4cc7381890496dd5bcb9e2fa39af7c8abd88c3) | — |
| `always_fail` (holds the reference scripts) | [`f56ecc476fe566d166e9f9cbf3eb935f2f939247abe44bf746a8d16a`](https://preview.cexplorer.io/script/f56ecc476fe566d166e9f9cbf3eb935f2f939247abe44bf746a8d16a) · [uplc.link](https://preview-api.uplc.link/api/v1/scripts/by-hash/f56ecc476fe566d166e9f9cbf3eb935f2f939247abe44bf746a8d16a) | — |

The reference scripts all sit at the `always_fail` address [`addr_test1wr6kanz8dljkd5txa8uuhultjd0jlyujg747gjlhg65dz6sng9jsy`](https://preview.cexplorer.io/address/addr_test1wr6kanz8dljkd5txa8uuhultjd0jlyujg747gjlhg65dz6sng9jsy), which no transaction can spend from, so they can never be removed.

### Upgrade authority

| | |
|---|---|
| `upgrade_cred` | `upgrade_multisig` [`03322dd0912f1c36b67cce2aa5cebe8ff1dde6c7dbf365206b07e2fd`](https://preview.cexplorer.io/script/03322dd0912f1c36b67cce2aa5cebe8ff1dde6c7dbf365206b07e2fd) · [uplc.link](https://preview-api.uplc.link/api/v1/scripts/by-hash/03322dd0912f1c36b67cce2aa5cebe8ff1dde6c7dbf365206b07e2fd) |
| Config UTxO | [`1b8b96d4e95d5d0a4bd43bbc6859e4d56bf029b0e12ac0e2b5e954d7296f15bd#0`](https://preview.cexplorer.io/tx/1b8b96d4e95d5d0a4bd43bbc6859e4d56bf029b0e12ac0e2b5e954d7296f15bd) at [`addr_test1wqpnytwsjyh3cd4k0n8z4fwwh68lrh0xcldlxefqdvr79lgz2c996`](https://preview.cexplorer.io/address/addr_test1wqpnytwsjyh3cd4k0n8z4fwwh68lrh0xcldlxefqdvr79lgz2c996) |
| Approval tree | `AtLeast 1` of 2 key signatures |
| Signer 1 (key hash) | `ebdf05dcd3e11ed3a35818eb548fb0afa7dcabe77f8c9d896671de8a` |
| Signer 2 (key hash) | `b0f1bcdce09d3b4dd3e3086fa96ae2a574f4d11ff864127779f8b8c0` |


---

## Verify it yourself

**Recompute every hash from source** (needs `aiken` and a full clone):

```bash
python3 .github/scripts/verify-deployment.py            # all networks
python3 .github/scripts/verify-deployment.py mainnet    # one network
python3 .github/scripts/verify-deployment.py --live     # also compare each record
                                                        # with the one the platform serves
```

**Check the chain matches the record.** Any chain index works. With
[Koios](https://koios.rest), this reads the live protocol-params datum and
the upgrade authority's approval tree (mainnet shown; use
`preprod.koios.rest` or `preview.koios.rest` for the testnets):

```bash
# Protocol-params NFT: policy + hex("ProtocolParams")
curl -s -X POST https://api.koios.rest/api/v1/asset_utxos \
  -H 'content-type: application/json' \
  -d '{"_asset_list":[["3a511ec25af655c1aef31d0d9c0c6154eae7321045b1fa46fac55ecd","50726f746f636f6c506172616d73"]],"_extended":true}'

# Upgrade-authority config NFT: policy + hex("UpgradeMultisig")
curl -s -X POST https://api.koios.rest/api/v1/asset_utxos \
  -H 'content-type: application/json' \
  -d '{"_asset_list":[["2ab871806b01d07fe7d93bf45ff4ce97bd156d168d7a08078ac8a517","557067726164654d756c7469736967"]],"_extended":true}'
```

The first returns the `ProtocolParams` datum (fields in the order of
[ProtocolParams](./02-ARCHITECTURE.md#protocolparams)). The second returns the
`MultisigScript` tree (see [MultisigScript](./02-ARCHITECTURE.md#multisigscript)).
If either UTxO is no longer the one listed above, the configuration has
changed since this page was written.

**Check the source on uplc.link.** Open <https://uplc.link/verify> (or the
[preprod](https://preprod.uplc.link/verify) or
[preview](https://preview.uplc.link/verify) instance) with
repository `https://github.com/cardano-foundation/cip113-programmable-tokens`,
commit `6b75ba3286b4692ca23059ff51285db357fb09c6` and compiler
`v1.1.23+8949565`, then apply the parameters from the record.

## Building against a deployment

An off-chain builder needs, per network:

- the **protocol-params policy**, to find the protocol-params UTxO and read
  the current credentials from its datum. Always read them from the datum,
  never hard-code them: an upgrade changes them without changing any address;
- the **registry policy** (`registry_node_cs`), to find registry nodes for
  membership proofs;
- the **`programmable_logic_base` hash**, the payment credential of every
  holder address (each holder adds their own stake credential);
- the **reference-script UTxOs**, so transactions reference the scripts
  rather than carrying them.

The bootstrap record carries all of these. The same record is served at
`https://<network>-indexer.programmabletokens.xyz/api/v1/protocol/bootstrap`.
See the [Integration Guides](./08-INTEGRATION-GUIDES.md) for transaction
shapes, and [Deriving Protocol and Registry Identifiers](./08-INTEGRATION-GUIDES.md#deriving-protocol-and-registry-identifiers)
for how these values relate to one another.
