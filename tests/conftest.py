"""
conftest.py — Fixtures compartidos para los tests de PesoToken.

Los tests asumen Ganache corriendo en modo DETERMINISTA:
    ganache --deterministic

Esto garantiza cuentas y llaves privadas conocidas (derivadas del mnemónico
estándar "test test test test test test test test test test test junk").

Cuentas disponibles:
    Cuenta 0 (TREASURY): 0x90F8bf6A479f320ead074411a4B0e7944Ea8c9C1
    Cuenta 1 (USER_A):   0xFFcf8FDEE72ac11b5c542428B35EEF5769C409f0
    Cuenta 2 (USER_B):   0x22d491Bde2303f2f43325b2108D26f1eAbA1e32b
"""

import json
from pathlib import Path

import pytest
from web3 import Web3

from scripts.compile import compile_contract

PROJECT_ROOT = Path(__file__).parent.parent

# ─── Llaves privadas de Ganache determinista ──────────────────────────────────
# Derivadas del mnemónico: "myth like bonus scare over problem client lizard pioneer submit female collect"
# (mnemónico por defecto de ganache --deterministic)
# NUNCA usar en producción o testnets reales.

TREASURY_PRIVATE_KEY = "0x4f3edf983ac636a65a842ce7c78d9aa706d3b113bce9c46f30d7d21715b23b1d"
USER_A_PRIVATE_KEY   = "0x6cbed15c793ce57650b9877cf6fa156fbef513c4e6134f022a85b1ffdd59b2a1"
USER_B_PRIVATE_KEY   = "0x6370fd033278c143179d81c5526140625662b8daa446c22ee2d73db3707e620c"

GANACHE_URL = "http://127.0.0.1:8545"  # Puerto por defecto de ganache CLI


# ─── Fixture de conexión (sesión) ─────────────────────────────────────────────

@pytest.fixture(scope="session")
def w3():
    web3 = Web3(Web3.HTTPProvider(GANACHE_URL))
    if not web3.is_connected():
        pytest.skip(
            f"Ganache no está corriendo en {GANACHE_URL}. "
            "Ejecuta: ganache --deterministic"
        )
    return web3


@pytest.fixture(scope="session")
def accounts(w3):
    return {
        "treasury": w3.eth.account.from_key(TREASURY_PRIVATE_KEY),
        "user_a":   w3.eth.account.from_key(USER_A_PRIVATE_KEY),
        "user_b":   w3.eth.account.from_key(USER_B_PRIVATE_KEY),
    }


# ─── Fixture de contrato (función — estado limpio por test) ───────────────────

@pytest.fixture
def contract(w3, accounts):
    """Despliega una instancia nueva de PesoToken para cada test."""
    artifact = compile_contract()
    treasury = accounts["treasury"]

    Contract = w3.eth.contract(
        abi=artifact["abi"],
        bytecode=artifact["bytecode"]
    )

    deploy_tx = Contract.constructor(treasury.address).build_transaction({
        "from":     treasury.address,
        "nonce":    w3.eth.get_transaction_count(treasury.address),
        "gas":      3_000_000,
        "gasPrice": w3.eth.gas_price,
    })

    signed  = treasury.sign_transaction(deploy_tx)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

    return w3.eth.contract(
        address=receipt["contractAddress"],
        abi=artifact["abi"]
    )


# ─── Helper para enviar transacciones firmadas ────────────────────────────────

def send(w3: Web3, account, tx_dict: dict) -> dict:
    """Firma y envía una transacción; retorna el receipt."""
    tx_dict.setdefault("nonce", w3.eth.get_transaction_count(account.address))
    tx_dict.setdefault("gas",   200_000)

    signed  = account.sign_transaction(tx_dict)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    return w3.eth.wait_for_transaction_receipt(tx_hash)
