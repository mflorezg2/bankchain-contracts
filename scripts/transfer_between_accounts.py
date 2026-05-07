"""
transfer_between_accounts.py — Demuestra transferencia entre dos cuentas MetaMask en Sepolia.

Uso:
    python scripts/transfer_between_accounts.py

Flujo:
    1. Tesorería acuña 500 PESOT para Cuenta 2
    2. Cuenta 2 transfiere 200 PESOT a Cuenta 1
    3. Ambas cuentas verifican su balance final

Variables .env requeridas:
    SEPOLIA_RPC_URL              URL RPC de Alchemy (Sepolia)
    SEPOLIA_TREASURY_ADDRESS     Cuenta 1 (tesorería/acuñadora)
    SEPOLIA_TREASURY_PRIVATE_KEY Llave privada Cuenta 1
    SEPOLIA_ACCOUNT_2_ADDRESS    Cuenta 2 (receptor inicial)
    SEPOLIA_ACCOUNT_2_PRIVATE_KEY Llave privada Cuenta 2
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

SEPOLIA_RPC_URL      = os.getenv("SEPOLIA_RPC_URL")
SEPOLIA_CHAIN_ID     = int(os.getenv("SEPOLIA_CHAIN_ID", "11155111"))
TREASURY_PRIVATE_KEY = os.getenv("SEPOLIA_TREASURY_PRIVATE_KEY")
ACCOUNT_2_PRIVATE_KEY = os.getenv("SEPOLIA_ACCOUNT_2_PRIVATE_KEY")
ACCOUNT_2_ADDRESS    = os.getenv("SEPOLIA_ACCOUNT_2_ADDRESS")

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
    print(f"  Transacción: {tx_hash.hex()}")
    print(f"  Esperando confirmación...")
    w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
    print(f"  ✓ Confirmada")
    return tx_hash.hex()


def load_contract(w3: Web3):
    """Carga el contrato desplegado desde los artefactos guardados."""
    artifact   = json.loads((ARTIFACTS_DIR   / f"{CONTRACT_NAME}.json").read_text())
    deployment = json.loads((DEPLOYMENTS_DIR / f"{CONTRACT_NAME}_sepolia.json").read_text())
    return w3.eth.contract(
        address=Web3.to_checksum_address(deployment["address"]),
        abi=artifact["abi"],
    )


# ─── Flujo principal ─────────────────────────────────────────────────────────

def main():
    # Validaciones
    for var in ("SEPOLIA_RPC_URL", "SEPOLIA_TREASURY_PRIVATE_KEY", "SEPOLIA_ACCOUNT_2_PRIVATE_KEY", "SEPOLIA_ACCOUNT_2_ADDRESS"):
        if not os.getenv(var):
            print(f"ERROR: {var} no definido en .env")
            sys.exit(1)

    # Conexión a Sepolia
    w3 = Web3(Web3.HTTPProvider(SEPOLIA_RPC_URL))
    if not w3.is_connected():
        print(f"ERROR: No se pudo conectar a Sepolia")
        sys.exit(1)

    # Cuentas
    treasury = w3.eth.account.from_key(TREASURY_PRIVATE_KEY)
    account_2 = w3.eth.account.from_key(ACCOUNT_2_PRIVATE_KEY)
    account_2_addr = Web3.to_checksum_address(ACCOUNT_2_ADDRESS)

    contract = load_contract(w3)

    def nonce(account):
        return w3.eth.get_transaction_count(account.address)

    sep = "─" * 80

    # ── Encabezado ───────────────────────────────────────────────────────────
    print(f"\n{sep}")
    print(" BankChain — Transferencia entre dos cuentas MetaMask en Sepolia")
    print(sep)
    print(f"Contrato: {contract.address}")
    print(f"Token:    {contract.functions.name().call()} ({contract.functions.symbol().call()})")
    print(f"\nCuenta 1 (Tesorería): {treasury.address}")
    print(f"Cuenta 2:             {account_2_addr}")

    # ── 1. Mint: Tesorería → Cuenta 2 ───────────────────────────────────────
    mint_amount = to_wei(500)
    print(f"\n{sep}")
    print(f" PASO 1: MINT 500 PESOT → Cuenta 2")
    print(sep)

    tx = contract.functions.mint(account_2_addr, mint_amount).build_transaction({
        "from":    treasury.address,
        "nonce":   nonce(treasury),
        "gas":     200_000,
        "chainId": SEPOLIA_CHAIN_ID,
    })
    send_tx(w3, treasury, tx)

    balance_2 = contract.functions.balanceOf(account_2_addr).call()
    supply    = contract.functions.totalSupply().call()
    print(f"  Balance Cuenta 2: {from_wei(balance_2)} PESOT")
    print(f"  Total supply:     {from_wei(supply)} PESOT")

    # ── 2. Transfer: Cuenta 2 → Cuenta 1 ────────────────────────────────────
    transfer_amount = to_wei(200)
    print(f"\n{sep}")
    print(f" PASO 2: TRANSFER 200 PESOT (Cuenta 2 → Cuenta 1)")
    print(sep)

    tx = contract.functions.transfer(treasury.address, transfer_amount).build_transaction({
        "from":    account_2.address,
        "nonce":   nonce(account_2),
        "gas":     100_000,
        "chainId": SEPOLIA_CHAIN_ID,
    })
    send_tx(w3, account_2, tx)

    balance_1 = contract.functions.balanceOf(treasury.address).call()
    balance_2 = contract.functions.balanceOf(account_2_addr).call()
    print(f"  Balance Cuenta 1: {from_wei(balance_1)} PESOT")
    print(f"  Balance Cuenta 2: {from_wei(balance_2)} PESOT")

    # ── 3. Resumen final ─────────────────────────────────────────────────────
    print(f"\n{sep}")
    print(" RESUMEN FINAL")
    print(sep)
    balance_1 = contract.functions.balanceOf(treasury.address).call()
    balance_2 = contract.functions.balanceOf(account_2_addr).call()
    supply    = contract.functions.totalSupply().call()

    print(f"Cuenta 1 Balance: {from_wei(balance_1)} PESOT")
    print(f"Cuenta 2 Balance: {from_wei(balance_2)} PESOT")
    print(f"Total supply:     {from_wei(supply)} PESOT")
    print(f"\nVer en Etherscan: https://sepolia.etherscan.io/address/{contract.address}")
    print()


if __name__ == "__main__":
    main()
