"""
compile.py — Compila PesoToken.sol y guarda ABI + bytecode en artifacts/.

Uso:
    python scripts/compile.py

Requisitos previos:
    npm install @openzeppelin/contracts   (en la raíz del proyecto)
"""

import json
import sys
from pathlib import Path

from solcx import compile_standard, install_solc

# ─── Configuración de rutas ───────────────────────────────────────────────────

PROJECT_ROOT  = Path(__file__).parent.parent
CONTRACTS_DIR = PROJECT_ROOT / "contracts"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
NODE_MODULES  = PROJECT_ROOT / "node_modules"

CONTRACT_NAME = "PesoToken"
SOLC_VERSION  = "0.8.20"

# ─── Compilación ─────────────────────────────────────────────────────────────

def compile_contract() -> dict:
    """
    Compila PesoToken.sol usando solc-x con remappings hacia node_modules.

    Returns:
        dict con claves 'abi' y 'bytecode'.
    """
    # Verifica que existan los contratos de OpenZeppelin
    oz_path = NODE_MODULES / "@openzeppelin"
    if not oz_path.exists():
        print(
            "ERROR: No se encontró node_modules/@openzeppelin.\n"
            "Ejecuta primero:  npm install @openzeppelin/contracts\n"
        )
        sys.exit(1)

    print(f"Instalando solc {SOLC_VERSION} (si no está ya instalado)...")
    install_solc(SOLC_VERSION, show_progress=False)

    source_file = CONTRACTS_DIR / f"{CONTRACT_NAME}.sol"
    source_code = source_file.read_text()

    print(f"Compilando {source_file.name}...")

    compiled = compile_standard(
        {
            "language": "Solidity",
            "sources": {
                f"{CONTRACT_NAME}.sol": {"content": source_code}
            },
            "settings": {
                # Remapping: @openzeppelin/ → node_modules/@openzeppelin/ (ruta relativa)
                "remappings": [
                    "@openzeppelin/=node_modules/@openzeppelin/"
                ],
                "outputSelection": {
                    "*": {
                        "*": ["abi", "evm.bytecode"]
                    }
                },
                "optimizer": {
                    "enabled": True,
                    "runs": 200
                }
            }
        },
        solc_version=SOLC_VERSION,
        base_path=str(PROJECT_ROOT),
        allow_paths=[str(NODE_MODULES)],
    )

    contract_data = compiled["contracts"][f"{CONTRACT_NAME}.sol"][CONTRACT_NAME]

    artifact = {
        "contractName": CONTRACT_NAME,
        "abi":          contract_data["abi"],
        "bytecode":     contract_data["evm"]["bytecode"]["object"],
    }

    ARTIFACTS_DIR.mkdir(exist_ok=True)
    artifact_path = ARTIFACTS_DIR / f"{CONTRACT_NAME}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2))

    print(f"OK — Artefacto guardado en: {artifact_path.relative_to(PROJECT_ROOT)}")
    print(f"     Funciones en ABI: {len([x for x in artifact['abi'] if x['type'] == 'function'])}")

    return artifact


if __name__ == "__main__":
    compile_contract()
