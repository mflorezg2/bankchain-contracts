"""
test_peso_token.py — Suite de pruebas para PesoToken.

Cubre los casos mínimos indispensables antes de integrar el resto del sistema:
    - Despliegue correcto
    - Metadatos del token
    - Asignación de roles (AccessControl)
    - Mint por cuenta autorizada
    - Rechazo de mint por cuenta no autorizada
    - Burn por cuenta autorizada
    - Rechazo de burn por cuenta no autorizada
    - Transferencias entre usuarios
    - Balances y supply
    - Eventos emitidos (TokensMinted, TokensBurned)
    - Validaciones de parámetros (dirección cero, monto cero)

Uso:
    ganache --deterministic        # en una terminal separada
    pytest tests/ -v
"""

import pytest
from web3.exceptions import ContractLogicError

from tests.conftest import send

# Constante de ayuda
ONE_THOUSAND = 1_000 * 10**18
FIVE_HUNDRED  = 500  * 10**18
TWO_HUNDRED   = 200  * 10**18


# ════════════════════════════════════════════════════════════════════════════
# 1. Despliegue y metadatos
# ════════════════════════════════════════════════════════════════════════════

class TestDeploy:
    def test_nombre_correcto(self, contract):
        assert contract.functions.name().call() == "Peso Tokenizado"

    def test_simbolo_correcto(self, contract):
        assert contract.functions.symbol().call() == "PESOT"

    def test_decimales(self, contract):
        assert contract.functions.decimals().call() == 18

    def test_supply_inicial_cero(self, contract):
        assert contract.functions.totalSupply().call() == 0

    def test_direccion_contrato_no_vacia(self, contract):
        assert contract.address is not None
        assert contract.address != "0x0000000000000000000000000000000000000000"


# ════════════════════════════════════════════════════════════════════════════
# 2. Control de acceso (AccessControl / TREASURY_ROLE)
# ════════════════════════════════════════════════════════════════════════════

class TestAccessControl:
    def test_treasury_tiene_treasury_role(self, contract, accounts):
        role = contract.functions.TREASURY_ROLE().call()
        assert contract.functions.hasRole(role, accounts["treasury"].address).call()

    def test_treasury_tiene_admin_role(self, contract, accounts):
        admin_role = contract.functions.DEFAULT_ADMIN_ROLE().call()
        assert contract.functions.hasRole(admin_role, accounts["treasury"].address).call()

    def test_usuario_no_tiene_treasury_role(self, contract, accounts):
        role = contract.functions.TREASURY_ROLE().call()
        assert not contract.functions.hasRole(role, accounts["user_a"].address).call()


# ════════════════════════════════════════════════════════════════════════════
# 3. Mint
# ════════════════════════════════════════════════════════════════════════════

class TestMint:
    def test_mint_autorizado_aumenta_balance(self, w3, contract, accounts):
        treasury = accounts["treasury"]
        user_a   = accounts["user_a"].address

        tx = contract.functions.mint(user_a, ONE_THOUSAND).build_transaction(
            {"from": treasury.address}
        )
        send(w3, treasury, tx)

        assert contract.functions.balanceOf(user_a).call() == ONE_THOUSAND

    def test_mint_autorizado_aumenta_supply(self, w3, contract, accounts):
        treasury = accounts["treasury"]
        user_a   = accounts["user_a"].address

        tx = contract.functions.mint(user_a, ONE_THOUSAND).build_transaction(
            {"from": treasury.address}
        )
        send(w3, treasury, tx)

        assert contract.functions.totalSupply().call() == ONE_THOUSAND

    def test_mint_no_autorizado_revierte(self, w3, contract, accounts):
        """Una cuenta sin TREASURY_ROLE no puede hacer mint."""
        user_a = accounts["user_a"]
        user_b = accounts["user_b"].address

        with pytest.raises(ContractLogicError):
            tx = contract.functions.mint(user_b, ONE_THOUSAND).build_transaction(
                {"from": user_a.address}
            )
            send(w3, user_a, tx)

    def test_mint_a_direccion_cero_revierte(self, w3, contract, accounts):
        treasury   = accounts["treasury"]
        zero_addr  = "0x0000000000000000000000000000000000000000"

        with pytest.raises(ContractLogicError):
            tx = contract.functions.mint(zero_addr, ONE_THOUSAND).build_transaction(
                {"from": treasury.address}
            )
            send(w3, treasury, tx)

    def test_mint_monto_cero_revierte(self, w3, contract, accounts):
        treasury = accounts["treasury"]
        user_a   = accounts["user_a"].address

        with pytest.raises(ContractLogicError):
            tx = contract.functions.mint(user_a, 0).build_transaction(
                {"from": treasury.address}
            )
            send(w3, treasury, tx)

    def test_mint_emite_evento(self, w3, contract, accounts):
        treasury = accounts["treasury"]
        user_a   = accounts["user_a"].address

        tx = contract.functions.mint(user_a, ONE_THOUSAND).build_transaction(
            {"from": treasury.address}
        )
        receipt = send(w3, treasury, tx)

        eventos = contract.events.TokensMinted().process_receipt(receipt)
        assert len(eventos) == 1
        assert eventos[0]["args"]["to"]     == user_a
        assert eventos[0]["args"]["amount"] == ONE_THOUSAND
        assert eventos[0]["args"]["by"]     == treasury.address


# ════════════════════════════════════════════════════════════════════════════
# 4. Burn
# ════════════════════════════════════════════════════════════════════════════

class TestBurn:
    def _mint_to_user(self, w3, contract, treasury, user_addr, amount):
        tx = contract.functions.mint(user_addr, amount).build_transaction(
            {"from": treasury.address}
        )
        send(w3, treasury, tx)

    def test_burn_autorizado_reduce_balance(self, w3, contract, accounts):
        treasury = accounts["treasury"]
        user_a   = accounts["user_a"].address

        self._mint_to_user(w3, contract, treasury, user_a, ONE_THOUSAND)

        tx = contract.functions.burn(user_a, TWO_HUNDRED).build_transaction(
            {"from": treasury.address}
        )
        send(w3, treasury, tx)

        assert contract.functions.balanceOf(user_a).call() == ONE_THOUSAND - TWO_HUNDRED

    def test_burn_autorizado_reduce_supply(self, w3, contract, accounts):
        treasury = accounts["treasury"]
        user_a   = accounts["user_a"].address

        self._mint_to_user(w3, contract, treasury, user_a, ONE_THOUSAND)
        tx = contract.functions.burn(user_a, TWO_HUNDRED).build_transaction(
            {"from": treasury.address}
        )
        send(w3, treasury, tx)

        assert contract.functions.totalSupply().call() == ONE_THOUSAND - TWO_HUNDRED

    def test_burn_no_autorizado_revierte(self, w3, contract, accounts):
        """Un usuario normal no puede quemar tokens."""
        treasury = accounts["treasury"]
        user_a   = accounts["user_a"]

        self._mint_to_user(w3, contract, treasury, user_a.address, ONE_THOUSAND)

        with pytest.raises(ContractLogicError):
            tx = contract.functions.burn(user_a.address, TWO_HUNDRED).build_transaction(
                {"from": user_a.address}
            )
            send(w3, user_a, tx)

    def test_burn_supera_balance_revierte(self, w3, contract, accounts):
        treasury = accounts["treasury"]
        user_a   = accounts["user_a"].address

        self._mint_to_user(w3, contract, treasury, user_a, TWO_HUNDRED)

        with pytest.raises(ContractLogicError):
            tx = contract.functions.burn(user_a, ONE_THOUSAND).build_transaction(
                {"from": treasury.address}
            )
            send(w3, treasury, tx)

    def test_burn_monto_cero_revierte(self, w3, contract, accounts):
        treasury = accounts["treasury"]
        user_a   = accounts["user_a"].address

        self._mint_to_user(w3, contract, treasury, user_a, ONE_THOUSAND)

        with pytest.raises(ContractLogicError):
            tx = contract.functions.burn(user_a, 0).build_transaction(
                {"from": treasury.address}
            )
            send(w3, treasury, tx)

    def test_burn_emite_evento(self, w3, contract, accounts):
        treasury = accounts["treasury"]
        user_a   = accounts["user_a"].address

        self._mint_to_user(w3, contract, treasury, user_a, ONE_THOUSAND)
        tx = contract.functions.burn(user_a, TWO_HUNDRED).build_transaction(
            {"from": treasury.address}
        )
        receipt = send(w3, treasury, tx)

        eventos = contract.events.TokensBurned().process_receipt(receipt)
        assert len(eventos) == 1
        assert eventos[0]["args"]["from"]   == user_a
        assert eventos[0]["args"]["amount"] == TWO_HUNDRED
        assert eventos[0]["args"]["by"]     == treasury.address


# ════════════════════════════════════════════════════════════════════════════
# 5. Transferencias ERC-20
# ════════════════════════════════════════════════════════════════════════════

class TestTransfer:
    def test_transferencia_entre_usuarios(self, w3, contract, accounts):
        treasury = accounts["treasury"]
        user_a   = accounts["user_a"]
        user_b   = accounts["user_b"].address

        # Mint a user_a
        tx = contract.functions.mint(user_a.address, ONE_THOUSAND).build_transaction(
            {"from": treasury.address}
        )
        send(w3, treasury, tx)

        # user_a transfiere a user_b
        tx = contract.functions.transfer(user_b, FIVE_HUNDRED).build_transaction(
            {"from": user_a.address}
        )
        send(w3, user_a, tx)

        assert contract.functions.balanceOf(user_a.address).call() == FIVE_HUNDRED
        assert contract.functions.balanceOf(user_b).call()         == FIVE_HUNDRED

    def test_transferencia_supera_balance_revierte(self, w3, contract, accounts):
        treasury = accounts["treasury"]
        user_a   = accounts["user_a"]
        user_b   = accounts["user_b"].address

        tx = contract.functions.mint(user_a.address, TWO_HUNDRED).build_transaction(
            {"from": treasury.address}
        )
        send(w3, treasury, tx)

        with pytest.raises(ContractLogicError):
            tx = contract.functions.transfer(user_b, ONE_THOUSAND).build_transaction(
                {"from": user_a.address}
            )
            send(w3, user_a, tx)

    def test_transferencia_supply_no_cambia(self, w3, contract, accounts):
        treasury = accounts["treasury"]
        user_a   = accounts["user_a"]
        user_b   = accounts["user_b"].address

        tx = contract.functions.mint(user_a.address, ONE_THOUSAND).build_transaction(
            {"from": treasury.address}
        )
        send(w3, treasury, tx)
        supply_antes = contract.functions.totalSupply().call()

        tx = contract.functions.transfer(user_b, FIVE_HUNDRED).build_transaction(
            {"from": user_a.address}
        )
        send(w3, user_a, tx)

        assert contract.functions.totalSupply().call() == supply_antes
