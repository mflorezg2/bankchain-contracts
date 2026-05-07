"""
deploy.py — Despliega PesoToken en la red local de Ganache.

Uso:
    python scripts/deploy.py

Variables .env requeridas:
    GANACHE_URL          URL RPC de Ganache (default: http://127.0.0.1:7545)
    TREASURY_ADDRESS     Dirección de la wallet de tesorería
    TREASURY_PRIVATE_KEY Llave privada de la tesorería (con o sin prefijo 0x)

El script guarda la dirección desplegada y demás metadata en deployments/PesoToken.json.
"""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from web3 import Web3

load_dotenv()

# ─── Rutas ───────────────────────────────────────────────────────────────────

PROJECT_ROOT   = Path(__file__).parent.parent
ARTIFACTS_DIR  = PROJECT_ROOT / "artifacts"
DEPLOYMENTS_DIR = PROJECT_ROOT / "deployments"

CONTRACT_NAME  = "PesoToken"

# ─── Configuración desde .env ─────────────────────────────────────────────────

GANACHE_URL          = os.getenv("GANACHE_URL", "http://127.0.0.1:8545")
TREASURY_ADDRESS     = os.getenv("GANACHE_TREASURY_ADDRESS")
TREASURY_PRIVATE_KEY = os.getenv("GANACHE_TREASURY_PRIVATE_KEY")

# ─── Despliegue ───────────────────────────────────────────────────────────────

def deploy_contract() -> tuple[str, list]:
    """
    Despliega PesoToken en Ganache.

    Returns:
        (contract_address, abi)
    """
    # Validaciones de entorno
    for var in ("GANACHE_TREASURY_ADDRESS", "GANACHE_TREASURY_PRIVATE_KEY"):
        if not os.getenv(var):
            print(f"ERROR: La variable de entorno {var} no está definida en .env")
            sys.exit(1)

    artifact_path = ARTIFACTS_DIR / f"{CONTRACT_NAME}.json"
    if not artifact_path.exists():
        print("ERROR: No se encontró el artefacto compilado.")
        print("Ejecuta primero:  python scripts/compile.py")
        sys.exit(1)

    # Conexión a Ganache
    w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
    if not w3.is_connected():
        print(f"ERROR: No se pudo conectar a Ganache en {GANACHE_URL}")
        print("Asegúrate de que Ganache esté corriendo.")
        sys.exit(1)

    print(f"Conectado a Ganache — Chain ID: {w3.eth.chain_id}")

    # Cargar artefacto
    artifact = json.loads(artifact_path.read_text())

    # Cuenta de despliegue (la misma tesorería)
    treasury_addr = Web3.to_checksum_address(TREASURY_ADDRESS)
    deployer      = w3.eth.account.from_key(TREASURY_PRIVATE_KEY)

    print(f"Deployando desde: {deployer.address}")
    print(f"Treasury wallet:  {treasury_addr}")

    # Construir transacción de despliegue
    Contract = w3.eth.contract(
        abi=artifact["abi"],
        bytecode=artifact["bytecode"]
    )

    deploy_tx = Contract.constructor(treasury_addr).build_transaction({
        "from":     deployer.address,
        "nonce":    w3.eth.get_transaction_count(deployer.address),
        "gas":      3_000_000,
        "gas_price": w3.eth.gas_price,
    })

    # Firmar y enviar
    signed  = deployer.sign_transaction(deploy_tx)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)

    print(f"Transacción enviada: {tx_hash.hex()}")
    print("Esperando confirmación...")

    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
    contract_address = receipt["contractAddress"]

    print(f"\nContrato desplegado en: {contract_address}")
    print(f"Gas utilizado:          {receipt['gasUsed']:,}")

    # Verificación básica post-despliegue
    deployed = w3.eth.contract(address=contract_address, abi=artifact["abi"])
    name     = deployed.functions.name().call()
    symbol   = deployed.functions.symbol().call()
    print(f"Token verificado:       {name} ({symbol})")

    # Persistir metadata de despliegue
    DEPLOYMENTS_DIR.mkdir(exist_ok=True)
    deployment_info = {
        "contractName":    CONTRACT_NAME,
        "address":         contract_address,
        "deployer":        deployer.address,
        "treasury":        treasury_addr,
        "transactionHash": tx_hash.hex(),
        "gasUsed":         receipt["gasUsed"],
        "network":         "ganache-local",
        "chainId":         w3.eth.chain_id,
    }

    deployment_path = DEPLOYMENTS_DIR / f"{CONTRACT_NAME}.json"
    deployment_path.write_text(json.dumps(deployment_info, indent=2))
    print(f"\nMetadata guardada en:   {deployment_path.relative_to(PROJECT_ROOT)}")

    return contract_address, artifact["abi"]


if __name__ == "__main__":
    deploy_contract()
