"""
deploy_sepolia.py — Despliega PesoToken en la testnet Sepolia vía Alchemy.

Uso:
    python scripts/deploy_sepolia.py

Variables .env requeridas:
    SEPOLIA_RPC_URL              URL RPC de Alchemy (Sepolia)
    SEPOLIA_CHAIN_ID             Chain ID de Sepolia (11155111)
    SEPOLIA_TREASURY_ADDRESS     Tu dirección pública de MetaMask
    SEPOLIA_TREASURY_PRIVATE_KEY Tu llave privada de MetaMask

Requisitos:
    - Tener SepoliaETH en tu wallet (faucet: https://sepoliafaucet.com)
    - Haber compilado el contrato: python scripts/compile.py
"""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from web3 import Web3

load_dotenv()

# ─── Rutas ───────────────────────────────────────────────────────────────────

PROJECT_ROOT    = Path(__file__).parent.parent
ARTIFACTS_DIR   = PROJECT_ROOT / "artifacts"
DEPLOYMENTS_DIR = PROJECT_ROOT / "deployments"
CONTRACT_NAME   = "PesoToken"

# ─── Configuración desde .env ────────────────────────────────────────────────

SEPOLIA_RPC_URL      = os.getenv("SEPOLIA_RPC_URL")
SEPOLIA_CHAIN_ID     = int(os.getenv("SEPOLIA_CHAIN_ID", "11155111"))
TREASURY_ADDRESS     = os.getenv("SEPOLIA_TREASURY_ADDRESS")
TREASURY_PRIVATE_KEY = os.getenv("SEPOLIA_TREASURY_PRIVATE_KEY")

# ─── Despliegue ──────────────────────────────────────────────────────────────

def deploy_contract():
    # Validaciones
    for var in ("SEPOLIA_RPC_URL", "SEPOLIA_TREASURY_ADDRESS", "SEPOLIA_TREASURY_PRIVATE_KEY"):
        val = os.getenv(var)
        if not val:
            print(f"ERROR: {var} no está definida en .env")
            sys.exit(1)

    artifact_path = ARTIFACTS_DIR / f"{CONTRACT_NAME}.json"
    if not artifact_path.exists():
        print("ERROR: No se encontró el artefacto compilado.")
        print("Ejecuta primero:  python scripts/compile.py")
        sys.exit(1)

    # Conexión a Sepolia vía Alchemy
    w3 = Web3(Web3.HTTPProvider(SEPOLIA_RPC_URL))
    if not w3.is_connected():
        print(f"ERROR: No se pudo conectar a Sepolia en {SEPOLIA_RPC_URL}")
        sys.exit(1)

    chain_id = w3.eth.chain_id
    print(f"Conectado a Sepolia — Chain ID: {chain_id}")

    if chain_id != SEPOLIA_CHAIN_ID:
        print(f"ADVERTENCIA: Chain ID esperado {SEPOLIA_CHAIN_ID}, obtenido {chain_id}")

    # Cargar artefacto
    artifact = json.loads(artifact_path.read_text())

    # Cuenta de despliegue
    treasury_addr = Web3.to_checksum_address(TREASURY_ADDRESS)
    deployer      = w3.eth.account.from_key(TREASURY_PRIVATE_KEY)

    # Verificar balance (necesita SepoliaETH para gas)
    balance_wei = w3.eth.get_balance(deployer.address)
    balance_eth = w3.from_wei(balance_wei, "ether")
    print(f"Deployer:  {deployer.address}")
    print(f"Balance:   {balance_eth:.6f} SepoliaETH")

    if balance_wei == 0:
        print("\nERROR: No tienes SepoliaETH para pagar el gas.")
        print("Obtén ETH de prueba en: https://sepoliafaucet.com")
        sys.exit(1)

    # Construir transacción de despliegue
    Contract = w3.eth.contract(
        abi=artifact["abi"],
        bytecode=artifact["bytecode"]
    )

    print("\nConstruyendo transacción de despliegue...")

    deploy_tx = Contract.constructor(treasury_addr).build_transaction({
        "from":    deployer.address,
        "nonce":   w3.eth.get_transaction_count(deployer.address),
        "gas":     3_000_000,
        "chainId": SEPOLIA_CHAIN_ID,
    })

    # Firmar y enviar
    signed  = deployer.sign_transaction(deploy_tx)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)

    print(f"Transacción enviada: {tx_hash.hex()}")
    print(f"Ver en Etherscan:    https://sepolia.etherscan.io/tx/{tx_hash.hex()}")
    print("Esperando confirmación (puede tardar 15-30 segundos)...")

    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
    contract_address = receipt["contractAddress"]

    print(f"\nContrato desplegado en: {contract_address}")
    print(f"Ver en Etherscan:       https://sepolia.etherscan.io/address/{contract_address}")
    print(f"Gas utilizado:          {receipt['gasUsed']:,}")

    # Verificación post-despliegue
    deployed = w3.eth.contract(address=contract_address, abi=artifact["abi"])
    name     = deployed.functions.name().call()
    symbol   = deployed.functions.symbol().call()
    print(f"Token verificado:       {name} ({symbol})")

    # Guardar metadata
    DEPLOYMENTS_DIR.mkdir(exist_ok=True)
    deployment_info = {
        "contractName":    CONTRACT_NAME,
        "address":         contract_address,
        "deployer":        deployer.address,
        "treasury":        treasury_addr,
        "transactionHash": tx_hash.hex(),
        "gasUsed":         receipt["gasUsed"],
        "network":         "sepolia",
        "chainId":         chain_id,
        "explorerUrl":     f"https://sepolia.etherscan.io/address/{contract_address}",
        "rpcUrl":          SEPOLIA_RPC_URL,
    }

    deployment_path = DEPLOYMENTS_DIR / f"{CONTRACT_NAME}_sepolia.json"
    deployment_path.write_text(json.dumps(deployment_info, indent=2))
    print(f"\nMetadata guardada en:   {deployment_path.relative_to(PROJECT_ROOT)}")

    return contract_address, artifact["abi"]


if __name__ == "__main__":
    deploy_contract()
