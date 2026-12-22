#!/usr/bin/env python3
"""Ledgerfall flag/info service for ledgerfall-expert-oraclemanip."""
import json
import os
import re
import sys
import time

from flask import Flask, jsonify
from web3 import Web3

sys.path.insert(0, "/opt")
from generate_flags import flag_for  # noqa: E402

CTF_SECRET = os.environ["CTF_SECRET"]
RPC_URL = "http://127.0.0.1:8545"
ANVIL_LOG = "/opt/anvil.log"


def read_anvil_accounts():
    for _ in range(60):
        if os.path.exists(ANVIL_LOG):
            text = open(ANVIL_LOG).read()
            addrs = re.findall(r"\(\d+\)\s+(0x[0-9a-fA-F]{40})", text)
            keys = re.findall(r"\(\d+\)\s+(0x[0-9a-fA-F]{64})", text)
            if len(addrs) >= 10 and len(keys) >= 10:
                return list(zip(addrs[:10], keys[:10]))
        time.sleep(1)
    raise RuntimeError("never found 10 accounts + keys in anvil's log")


ACCOUNTS = read_anvil_accounts()
DEPLOYER = ACCOUNTS[0]
PLAYER_ACCOUNTS = ACCOUNTS[1:]
PLAYER_ADDRS = {Web3.to_checksum_address(a) for a, _ in PLAYER_ACCOUNTS}

ARTIFACT_DIR = "/opt/out/LendingVault.sol"
SOURCE_PATH = "/opt/src/LendingVault.sol"

app = Flask(__name__)
w3 = Web3(Web3.HTTPProvider(RPC_URL))
state = {}
GAS_PRICE = None


def wait_for_anvil():
    global GAS_PRICE
    for _ in range(60):
        try:
            if w3.is_connected():
                GAS_PRICE = w3.to_wei(1, "gwei")
                return
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError("anvil never came up")


def _artifact(name):
    with open(os.path.join(ARTIFACT_DIR, f"{name}.json")) as f:
        return json.load(f)


def _send(deployer_addr, nonce_holder, fn_call, value=0, gas=2_000_000):
    tx = fn_call.build_transaction({
        "from": deployer_addr, "nonce": nonce_holder[0], "value": value,
        "gas": gas, "gasPrice": GAS_PRICE,
    })
    signed = w3.eth.account.sign_transaction(tx, private_key=DEPLOYER[1])
    receipt = w3.eth.wait_for_transaction_receipt(w3.eth.send_raw_transaction(signed.raw_transaction))
    nonce_holder[0] += 1
    return receipt


def _deploy(deployer_addr, nonce_holder, abi, bytecode, constructor_args=(), value=0):
    Contract = w3.eth.contract(abi=abi, bytecode=bytecode)
    receipt = _send(deployer_addr, nonce_holder, Contract.constructor(*constructor_args), value=value, gas=3_000_000)
    return receipt["contractAddress"]


def deploy():
    deployer_addr = Web3.to_checksum_address(DEPLOYER[0])
    nonce = [w3.eth.get_transaction_count(deployer_addr)]

    token_art = _artifact("GovToken")
    token_addr = _deploy(deployer_addr, nonce, token_art["abi"], token_art["bytecode"]["object"])
    token = w3.eth.contract(address=token_addr, abi=token_art["abi"])

    _send(deployer_addr, nonce, token.functions.mint(deployer_addr, 1_000_000))

    amm_art = _artifact("MiniAMM")
    amm_addr = _deploy(deployer_addr, nonce, amm_art["abi"], amm_art["bytecode"]["object"], constructor_args=(token_addr,))
    amm = w3.eth.contract(address=amm_addr, abi=amm_art["abi"])

    _send(deployer_addr, nonce, token.functions.approve(amm_addr, 500_000))
    _send(deployer_addr, nonce, amm.functions.seed(500_000), value=w3.to_wei(10, "ether"))

    vault_art = _artifact("LendingVault")
    vault_addr = _deploy(
        deployer_addr, nonce, vault_art["abi"], vault_art["bytecode"]["object"],
        constructor_args=(token_addr, amm_addr), value=w3.to_wei(20, "ether"),
    )
    vault = w3.eth.contract(address=vault_addr, abi=vault_art["abi"])

    state["token_address"] = token_addr
    state["amm_address"] = amm_addr
    state["address"] = vault_addr
    state["token"] = token
    state["amm"] = amm
    state["contract"] = vault
    print(f"[flagd] GovToken={token_addr} MiniAMM={amm_addr} LendingVault={vault_addr}", flush=True)


def flag_n(n):
    return flag_for(n, CTF_SECRET)


@app.route("/")
def banner():
    with open(SOURCE_PATH) as f:
        source = f.read()
    accounts_txt = "\n".join(
        f"  [{i}] {addr}  (private key: {pk})" for i, (addr, pk) in enumerate(ACCOUNTS)
    )
    return (
        "== Ledgerfall Labs -- Case 6: LendingVault ==\n\n"
        "RPC endpoint: this box's published RPC port, JSON-RPC / Anvil-compatible.\n"
        f"GovToken address: {state.get('token_address', '(deploying...)')}\n"
        f"MiniAMM address:  {state.get('amm_address', '(deploying...)')}\n"
        f"LendingVault address: {state.get('address', '(deploying...)')}\n"
        "MiniAMM seeded with 10 ETH / 500000 GovToken. LendingVault funded with 20 ETH.\n\n"
        "Dev accounts (fixed test mnemonic, no real value -- use any of [1]-[9] "
        "as your own wallet; [0] is reserved for the box's own deployer):\n"
        f"{accounts_txt}\n\n"
        "Contract source (GovToken, MiniAMM, LendingVault):\n"
        f"{source}\n\n"
        "Check GET /flags for your current progress.\n"
    ), 200, {"Content-Type": "text/plain"}


@app.route("/flags")
def flags():
    out = {}
    out["1"] = flag_n(1)
    out["2"] = flag_n(2)

    amm = state["amm"]
    swap_logs = amm.events.Swap().get_logs(from_block=0)
    player_swapped = any(Web3.to_checksum_address(log["args"]["who"]) in PLAYER_ADDRS for log in swap_logs)
    out["3"] = flag_n(3) if player_swapped else "locked -- swap ETH for GovToken from a player account first"

    vault = state["contract"]
    player_borrowed = any(vault.functions.borrowed(a).call() > 0 for a in PLAYER_ADDRS)
    out["4"] = flag_n(4) if player_borrowed else "locked -- borrow() against your manipulated collateral value first"

    solved = vault.functions.isSolved().call()
    out["5"] = flag_n(5) if solved else "locked -- drain the vault's real ETH balance to zero"

    return jsonify(out)


if __name__ == "__main__":
    wait_for_anvil()
    deploy()
    app.run(host="0.0.0.0", port=8547)
