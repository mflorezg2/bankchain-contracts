"""
interact.py — Demuestra las operaciones básicas del contrato PesoToken.

Uso:
    python scripts/interact.py

Este script simula el flujo básico de BankChain:
    1. Consultar estado inicial del token.
    2. La tesorería acuña tokens para un usuario (mint).
    3. El usuario transfiere tokens a otra cuenta.
    4. La tesorería quema tokens del usuario (burn / conversión a saldo).

Variables .env requeridas:
    GANACHE_URL          URL RPC de Ganache
    TREASURY_PRIVATE_KEY Llave privada de la tesorería
    USER_ADDRESS         Dirección de prueba del "usuario" (cuenta Ganache)
    USER_PRIVATE_KEY     Llave privada del usuario de prueba
"""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from web3 import Web3

load_dotenv()

PROJECT_ROOT    = Path(__file__).parent.parent
ARTIFACTS_DIR   = PROJECT_ROOT / "artifacts"
DEPLOYMENTS_DIR = PROJECT_ROOT / "deployments"
CONTRACT_NAME   = "PesoToken"

GANACHE_URL          = os.getenv("GANACHE_URL", "http://127.0.0.1:8545")
TREASURY_PRIVATE_KEY = os.getenv("GANACHE_TREASURY_PRIVATE_KEY")
USER_ADDRESS         = os.getenv("GANACHE_USER_ADDRESS")
USER_PRIVATE_KEY     = os.getenv("GANACHE_USER_PRIVATE_KEY")


# ─── Helpers ─────────────────────────────────────────────────────────────────

def to_wei(amount: float) -> int:
    """Convierte una cantidad de tokens (legible) a unidades base (18 dec.)."""
    return int(amount * 10 ** 18)


def from_wei(amount_wei: int) -> str:
    """Convierte unidades base a cantidad legible."""
    return f"{amount_wei / 10**18:,.2f}"


def send_tx(w3: Web3, account, tx) -> str:
    """Firma y envía una transacción, retorna el hash."""
    signed  = account.sign_transaction(tx)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    w3.eth.wait_for_transaction_receipt(tx_hash)
    return tx_hash.hex()


def load_contract(w3: Web3):
    """Carga el contrato desplegado desde los artefactos guardados."""
    artifact   = json.loads((ARTIFACTS_DIR   / f"{CONTRACT_NAME}.json").read_text())
    deployment = json.loads((DEPLOYMENTS_DIR / f"{CONTRACT_NAME}.json").read_text())
    return w3.eth.contract(
        address=Web3.to_checksum_address(deployment["address"]),
        abi=artifact["abi"],
    )


# ─── Flujo principal ─────────────────────────────────────────────────────────

def main():
    for var in ("GANACHE_TREASURY_PRIVATE_KEY", "GANACHE_USER_ADDRESS", "GANACHE_USER_PRIVATE_KEY"):
        if not os.getenv(var):
            print(f"ERROR: {var} no definido en .env")
            sys.exit(1)

    w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
    if not w3.is_connected():
        print(f"ERROR: No se pudo conectar a Ganache en {GANACHE_URL}")
        sys.exit(1)

    treasury = w3.eth.account.from_key(TREASURY_PRIVATE_KEY)
    user_addr = Web3.to_checksum_address(USER_ADDRESS)
    user      = w3.eth.account.from_key(USER_PRIVATE_KEY)
    contract  = load_contract(w3)

    def nonce(account):
        return w3.eth.get_transaction_count(account.address)

    def base_tx(account):
        return {"from": account.address, "gas": 200_000}

    sep = "─" * 55

    # ── 1. Estado inicial ────────────────────────────────────────────────────
    print(f"\n{sep}")
    print(" BankChain — Interacción con PesoToken")
    print(sep)
    print(f"Contrato:  {contract.address}")
    print(f"Token:     {contract.functions.name().call()} ({contract.functions.symbol().call()})")
    print(f"Decimales: {contract.functions.decimals().call()}")
    print(f"Supply:    {from_wei(contract.functions.totalSupply().call())} PESOT")
    print(f"Tesorería: {treasury.address}")
    print(f"Usuario:   {user_addr}")

    # ── 2. Mint (tesorería → usuario) ────────────────────────────────────────
    mint_amount = to_wei(1_000)
    print(f"\n{sep}")
    print(f" MINT: 1.000 PESOT → {user_addr[:10]}...")
    print(sep)

    tx = contract.functions.mint(user_addr, mint_amount).build_transaction(
        {**base_tx(treasury), "nonce": nonce(treasury)}
    )
    tx_hash = send_tx(w3, treasury, tx)

    balance_user = contract.functions.balanceOf(user_addr).call()
    supply       = contract.functions.totalSupply().call()
    print(f"  TX:            {tx_hash[:20]}...")
    print(f"  Balance user:  {from_wei(balance_user)} PESOT")
    print(f"  Total supply:  {from_wei(supply)} PESOT")

    # ── 3. Transferencia (usuario → otra cuenta) ─────────────────────────────
    # Usamos la cuenta de la tesorería como "otra cuenta" solo para el demo
    transfer_amount = to_wei(100)
    recipient = treasury.address
    print(f"\n{sep}")
    print(f" TRANSFER: 100 PESOT → {recipient[:10]}...")
    print(sep)

    tx = contract.functions.transfer(recipient, transfer_amount).build_transaction(
        {**base_tx(user), "nonce": nonce(user)}
    )
    tx_hash = send_tx(w3, user, tx)

    balance_user      = contract.functions.balanceOf(user_addr).call()
    balance_recipient = contract.functions.balanceOf(recipient).call()
    print(f"  TX:                {tx_hash[:20]}...")
    print(f"  Balance usuario:   {from_wei(balance_user)} PESOT")
    print(f"  Balance receptor:  {from_wei(balance_recipient)} PESOT")

    # ── 4. Burn (tesorería quema del usuario) ────────────────────────────────
    burn_amount = to_wei(200)
    print(f"\n{sep}")
    print(f" BURN: 200 PESOT de {user_addr[:10]}...")
    print(sep)

    tx = contract.functions.burn(user_addr, burn_amount).build_transaction(
        {**base_tx(treasury), "nonce": nonce(treasury)}
    )
    tx_hash = send_tx(w3, treasury, tx)

    balance_user = contract.functions.balanceOf(user_addr).call()
    supply       = contract.functions.totalSupply().call()
    print(f"  TX:            {tx_hash[:20]}...")
    print(f"  Balance user:  {from_wei(balance_user)} PESOT")
    print(f"  Total supply:  {from_wei(supply)} PESOT")

    # ── 5. Verificar TREASURY_ROLE ───────────────────────────────────────────
    TREASURY_ROLE = contract.functions.TREASURY_ROLE().call()
    has_role = contract.functions.hasRole(TREASURY_ROLE, treasury.address).call()
    print(f"\n{sep}")
    print(f" Tesorería tiene TREASURY_ROLE: {has_role}")
    print(sep)


if __name__ == "__main__":
    main()
