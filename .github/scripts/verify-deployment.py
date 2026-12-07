#!/usr/bin/env python3
"""Recompute every hash of an official CIP-113 core deployment from source.

A deployment record (deployments/<network>.json) lists script hashes, policy
ids and the transaction inputs the one-shot policies were parameterised on.
Every one of those hashes is a PARAMETERISED validator, so none can be compared
to plutus.json directly. This script takes the blueprint at the commit the
deployment was built from, applies the recorded parameters with
`aiken blueprint apply` in dependency order, and checks that each resulting
hash equals the one in the record:

    protocol_params(utxo)                         -> params policy
    upgrade_multisig(utxo)                        -> upgrade authority
    always_fail(nonce)                            -> always_fail hash
    issuance_cbor_hex_mint(utxo, always_fail)     -> issuance template policy
    registry(utxo, issuance template policy)      -> registry policy
    programmable_logic_base(params policy)        -> PLB (the custody address)
    transfer / third_party / unfracking(PLB, registry, max_inline_datum_bytes)
    programmable_logic_global(transfer, third_party, unfracking parameter)
    issuance_logic(PLB, registry, params policy, max_inline_datum_bytes)

Every check flows from the blueprint and the recorded transaction inputs, so a
pass means the deployed scripts ARE this repository's code at that commit.

What it does not check: that the record matches the chain. For that, look up
the listed UTxOs on an explorer or a chain index (documentation/DEPLOYMENTS.md
shows how).

Run from the repo root (needs `aiken` and the full git history):

    python3 .github/scripts/verify-deployment.py              # every network
    python3 .github/scripts/verify-deployment.py mainnet      # one network
    python3 .github/scripts/verify-deployment.py --live       # also compare
        # each committed record with the one the reference platform serves
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.request

MANIFEST = "deployments/manifest.json"
LIVE_URL = "https://{network}-indexer.programmabletokens.xyz/api/v1/protocol/bootstrap"


# --- Plutus Data, hex-encoded CBOR --------------------------------------------

def cbor_bytes28(h):
    assert len(h) == 56, h
    return "581c" + h


def cbor_int(n):
    if n < 24:
        return format(n, "02x")
    if n < 0x100:
        return "18" + format(n, "02x")
    if n < 0x10000:
        return "19" + format(n, "04x")
    raise ValueError(n)


def cbor_output_reference(i):
    # Constr 0 [tx_id: bytes32, output_index: int]
    return "d8799f5820" + i["txHash"] + cbor_int(i["outputIndex"]) + "ff"


def cbor_script_credential(h):
    # Constr 1 [script_hash]
    return "d87a9f" + cbor_bytes28(h) + "ff"


# --- Applying parameters -------------------------------------------------------

def apply(blueprint, workdir, module, params):
    """Apply `params` in order to `module`.`module` and return the final hash."""
    current = blueprint
    for k, param in enumerate(params):
        out = os.path.join(workdir, f"{module}.{k}.json")
        run = subprocess.run(
            ["aiken", "blueprint", "apply", "-i", current, "-o", out,
             "-m", module, "-v", module, param],
            capture_output=True, text=True,
        )
        if run.returncode != 0:
            sys.exit(f"aiken blueprint apply failed for {module}:\n{run.stderr}")
        current = out
    with open(current) as f:
        validators = json.load(f)["validators"]
    hashes = {v["hash"] for v in validators if v["title"].startswith(f"{module}.{module}.")}
    assert len(hashes) == 1, (module, hashes)
    return hashes.pop()


# --- One network ---------------------------------------------------------------

def verify(network, entry):
    with open(os.path.join("deployments", entry["record"])) as f:
        records = json.load(f)
    assert len(records) == 1, f"{network}: expected one bootstrap record"
    rec = records[0]

    workdir = tempfile.mkdtemp()
    blueprint = os.path.join(workdir, "plutus.json")
    blob = subprocess.run(
        ["git", "show", f"{entry['core_commit']}:plutus.json"],
        capture_output=True, check=True,
    ).stdout
    with open(blueprint, "wb") as f:
        f.write(blob)

    results = []

    def check(name, got, want):
        results.append((name, got, got == want, want))

    check("plutus.json sha256 @ core_commit",
          hashlib.sha256(blob).hexdigest(), entry["blueprint_sha256"])

    mi = rec["maxInlineDatumBytes"]

    pp = apply(blueprint, workdir, "protocol_params",
               [cbor_output_reference(rec["protocolParams"]["txInput"])])
    check("protocol_params policy", pp, rec["protocolParams"]["policyId"])

    um = apply(blueprint, workdir, "upgrade_multisig",
               [cbor_output_reference(rec["upgradeMultisig"]["txInput"])])
    check("upgrade_multisig", um, rec["upgradeMultisig"]["scriptHash"])
    check("upgradeAuthority is upgrade_multisig", rec["upgradeAuthority"]["hash"], um)

    af = rec["issuance"]["alwaysFailScriptHash"]
    if entry.get("always_fail_nonce"):
        check("always_fail",
              apply(blueprint, workdir, "always_fail", [cbor_bytes28(entry["always_fail_nonce"])]),
              af)
    else:
        results.append(("always_fail (nonce unrecorded: taken as given)", af, None, af))

    icm = apply(blueprint, workdir, "issuance_cbor_hex_mint",
                [cbor_output_reference(rec["issuance"]["txInput"]), cbor_bytes28(af)])
    check("issuance_cbor_hex_mint policy", icm, rec["issuance"]["policyId"])
    check("registry.issuanceScriptHash", rec["registry"]["issuanceScriptHash"], icm)

    reg = apply(blueprint, workdir, "registry",
                [cbor_output_reference(rec["registry"]["txInput"]), cbor_bytes28(icm)])
    check("registry policy", reg, rec["registry"]["scriptHash"])

    plb = apply(blueprint, workdir, "programmable_logic_base", [cbor_bytes28(pp)])
    check("programmable_logic_base", plb, rec["programmableLogicBase"]["scriptHash"])

    delegate_params = [cbor_script_credential(plb), cbor_bytes28(reg), cbor_int(mi)]
    tr = apply(blueprint, workdir, "transfer", delegate_params)
    check("transfer", tr, rec["transfer"]["scriptHash"])
    tp = apply(blueprint, workdir, "third_party", delegate_params)
    check("third_party", tp, rec["thirdParty"]["scriptHash"])
    un = apply(blueprint, workdir, "unfracking", delegate_params)
    check("unfracking", un, rec["unfracking"]["scriptHash"])

    unfracking_param = rec["programmableLogicGlobal"].get("unfrackingParameter", un)
    plg = apply(blueprint, workdir, "programmable_logic_global",
                [cbor_bytes28(tr), cbor_bytes28(tp), cbor_bytes28(unfracking_param)])
    check("programmable_logic_global", plg, rec["programmableLogicGlobal"]["scriptHash"])

    il = apply(blueprint, workdir, "issuance_logic",
               [cbor_script_credential(plb), cbor_bytes28(reg), cbor_bytes28(pp), cbor_int(mi)])
    check("issuance_logic", il, rec["issuanceLogic"]["scriptHash"])

    disabled = set(unfracking_param) == {"0"}
    print(f"{network}: bootstrap tx {rec['txHash']}")
    print(f"  core {entry['core_version']} @ {entry['core_commit'][:10]}, "
          f"max_inline_datum_bytes={mi}, unfracking in dispatcher: "
          f"{'DISABLED' if disabled else 'enabled'}")
    failed = 0
    for name, got, ok, want in results:
        tag = "ok  " if ok else ("--  " if ok is None else "FAIL")
        line = f"  {tag} {name:<48} {got}"
        if ok is False:
            line += f"\n       expected {want}"
            failed += 1
        print(line)
    return failed


def compare_live(network, entry):
    url = LIVE_URL.format(network=network)
    try:
        # The indexer refuses Python's default User-Agent, so name the client.
        req = urllib.request.Request(url, headers={"User-Agent": "cip113-verify-deployment"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            live = json.load(resp)
    except Exception as e:  # network or HTTP failure: report, never pass silently
        print(f"  live {url}: UNAVAILABLE ({e})")
        return 0
    with open(os.path.join("deployments", entry["record"])) as f:
        committed = json.load(f)[0]
    same = live == committed
    print(f"  live {url}: {'matches committed record' if same else 'DIFFERS from committed record'}")
    return 0 if same else 1


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    live = "--live" in sys.argv[1:]
    with open(MANIFEST) as f:
        networks = json.load(f)["networks"]
    selected = args or list(networks)
    failed = 0
    for network in selected:
        if network not in networks:
            sys.exit(f"unknown network {network!r}; known: {', '.join(networks)}")
        failed += verify(network, networks[network])
        if live:
            failed += compare_live(network, networks[network])
    if failed:
        sys.exit(f"{failed} check(s) failed")
    print("all deployment checks passed")


if __name__ == "__main__":
    main()
