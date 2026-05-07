"""
interact_sepolia.py — Demuestra las operaciones básicas del contrato PesoToken en Sepolia.

Uso:
    python scripts/interact_sepolia.py

Este script simula el flujo básico de BankChain en Sepolia:
    1. Consultar estado inicial del token.
    2. La tesorería acuña tokens para una dirección de prueba (mint).
    3. Transferencia de tokens entre cuentas.
    4. La tesorería quema tokens (burn / conversión a saldo).

Variables .env requeridas:
    SEPOLIA_RPC_URL               URL RPC de Alchemy (Sepolia)
    SEPOLIA_TREASURY_ADDRESS      Tu dirección pública de MetaMask
    SEPOLIA_TREASURY_PRIVATE_KEY  Tu llave privada de MetaMask

Nota:
    - Las transacciones en testnet tardan 15-30 segundos en confirmarse.
    - Puedes ver cada transacción en: https://sepolia.etherscan.io/tx/{hash}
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
TREASURY_ADDRESS     = os.getenv("SEPOLIA_TREASURY_ADDRESS")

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
    print(f"  Esperando confirmación (15-30 segundos)...")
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
    for var in ("SEPOLIA_RPC_URL", "SEPOLIA_TREASURY_PRIVATE_KEY", "SEPOLIA_TREASURY_ADDRESS"):
        if not os.getenv(var):
            print(f"ERROR: {var} no definido en .env")
            sys.exit(1)

    # Conexión a Sepolia
    w3 = Web3(Web3.HTTPProvider(SEPOLIA_RPC_URL))
    if not w3.is_connected():
        print(f"ERROR: No se pudo conectar a Sepolia en {SEPOLIA_RPC_URL}")
        sys.exit(1)

    # Verificar chain ID
    if w3.eth.chain_id != SEPOLIA_CHAIN_ID:
        print(f"ADVERTENCIA: Chain ID esperado {SEPOLIA_CHAIN_ID}, obtenido {w3.eth.chain_id}")

    # Cuentas
    treasury = w3.eth.account.from_key(TREASURY_PRIVATE_KEY)
    contract = load_contract(w3)

    # Para la demostración, usamos direcciones derivadas del treasury
    # En un caso real, usarías direcciones de otros usuarios
    user_addr = Web3.to_checksum_address(TREASURY_ADDRESS)

    def nonce(account):
        return w3.eth.get_transaction_count(account.address)

    sep = "─" * 75

    # ── 1. Estado inicial ────────────────────────────────────────────────────
    print(f"\n{sep}")
    print(" BankChain — Interacción con PesoToken en Sepolia")
    print(sep)

    # Verificar balance de ETH
    balance_wei = w3.eth.get_balance(treasury.address)
    balance_eth = w3.from_wei(balance_wei, "ether")
    print(f"Wallet:     {treasury.address}")
    print(f"Balance:    {balance_eth:.6f} SepoliaETH")

    print(f"\nContrato:   {contract.address}")
    print(f"Token:      {contract.functions.name().call()} ({contract.functions.symbol().call()})")
    print(f"Decimales:  {contract.functions.decimals().call()}")
    print(f"Supply:     {from_wei(contract.functions.totalSupply().call())} PESOT")

    # Verificar TREASURY_ROLE
    TREASURY_ROLE = contract.functions.TREASURY_ROLE().call()
    has_role = contract.functions.hasRole(TREASURY_ROLE, treasury.address).call()
    print(f"TREASURY_ROLE: {has_role}")

    if not has_role:
        print("\nERROR: Tu wallet no tiene TREASURY_ROLE.")
        print("Asegúrate de haber desplegado el contrato con esta wallet.")
        sys.exit(1)

    # ── 2. Mint (tesorería → usuario) ────────────────────────────────────────
    mint_amount = to_wei(100)
    print(f"\n{sep}")
    print(f" MINT: 100 PESOT → {user_addr[:10]}...")
    print(sep)

    tx = contract.functions.mint(user_addr, mint_amount).build_transaction({
        "from":    treasury.address,
        "nonce":   nonce(treasury),
        "gas":     200_000,
        "chainId": SEPOLIA_CHAIN_ID,
    })
    send_tx(w3, treasury, tx)

    balance_user = contract.functions.balanceOf(user_addr).call()
    supply       = contract.functions.totalSupply().call()
    print(f"  Balance:     {from_wei(balance_user)} PESOT")
    print(f"  Total supply: {from_wei(supply)} PESOT")

    # ── 3. Transferencia (usuario → otra cuenta) ─────────────────────────────
    # Para la demo, enviamos a nosotros mismos (en caso real sería otra wallet)
    transfer_amount = to_wei(30)
    recipient = user_addr
    print(f"\n{sep}")
    print(f" TRANSFER: 30 PESOT (demo — mismo usuario)")
    print(sep)

    tx = contract.functions.transfer(recipient, transfer_amount).build_transaction({
        "from":    treasury.address,
        "nonce":   nonce(treasury),
        "gas":     100_000,
        "chainId": SEPOLIA_CHAIN_ID,
    })
    send_tx(w3, treasury, tx)

    balance = contract.functions.balanceOf(user_addr).call()
    print(f"  Balance:  {from_wei(balance)} PESOT")

    # ── 4. Burn (tesorería quema del usuario) ────────────────────────────────
    burn_amount = to_wei(40)
    print(f"\n{sep}")
    print(f" BURN: 40 PESOT de {user_addr[:10]}...")
    print(sep)

    tx = contract.functions.burn(user_addr, burn_amount).build_transaction({
        "from":    treasury.address,
        "nonce":   nonce(treasury),
        "gas":     200_000,
        "chainId": SEPOLIA_CHAIN_ID,
    })
    send_tx(w3, treasury, tx)

    balance_user = contract.functions.balanceOf(user_addr).call()
    supply       = contract.functions.totalSupply().call()
    print(f"  Balance:      {from_wei(balance_user)} PESOT")
    print(f"  Total supply: {from_wei(supply)} PESOT")

    # ── 5. Estado final ──────────────────────────────────────────────────────
    print(f"\n{sep}")
    print(" RESUMEN")
    print(sep)
    print(f"Balance final:  {from_wei(contract.functions.balanceOf(user_addr).call())} PESOT")
    print(f"Supply final:   {from_wei(contract.functions.totalSupply().call())} PESOT")
    print(f"\nVer en Etherscan: https://sepolia.etherscan.io/address/{contract.address}")
    print(f"\nImportar token en MetaMask:")
    print(f"  Dirección: {contract.address}")
    print(f"  Símbolo:   PESOT")
    print(f"  Decimales: 18\n")


if __name__ == "__main__":
    main()
