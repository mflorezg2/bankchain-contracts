// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

/// @title PesoToken
/// @notice Token ERC-20 que representa pesos tokenizados.
/// @dev Solo el treasury puede acuñar (mint) y quemar (burn) tokens.
///      Las transferencias peer-to-peer son estándar ERC-20.
contract PesoToken is ERC20, AccessControl {

    // ─── Roles ────────────────────────────────────────────────────────────────

    /// @notice Rol para acuñar y quemar tokens (solo treasury).
    bytes32 public constant TREASURY_ROLE = keccak256("TREASURY_ROLE");

    // ─── Eventos ──────────────────────────────────────────────────────────────

    /// @notice Emitido cuando el treasury acuña tokens.
    event TokensMinted(address indexed to, uint256 amount, address indexed by);

    /// @notice Emitido cuando el treasury quema tokens.
    event TokensBurned(address indexed from, uint256 amount, address indexed by);

    // ─── Constructor ──────────────────────────────────────────────────────────

    /// @param treasuryWallet Dirección del treasury (recibe TREASURY_ROLE).
    constructor(address treasuryWallet) ERC20("Peso Tokenizado", "PESOT") {
        require(
            treasuryWallet != address(0),
            "PesoToken: treasury no puede ser la direccion cero"
        );

        _grantRole(DEFAULT_ADMIN_ROLE, treasuryWallet);
        _grantRole(TREASURY_ROLE, treasuryWallet);
    }

    /// @notice Acuña tokens (solo treasury). Refleja depósitos del Core Bancario.
    /// @param to Dirección destinataria.
    /// @param amount Cantidad a acuñar (18 decimales).
    function mint(address to, uint256 amount)
        external
        onlyRole(TREASURY_ROLE)
    {
        require(to != address(0), "PesoToken: mint a la direccion cero");
        require(amount > 0, "PesoToken: el monto debe ser mayor a cero");

        _mint(to, amount);
        emit TokensMinted(to, amount, msg.sender);
    }

    /// @notice Quema tokens (solo treasury). Refleja retiros del Core Bancario.
    /// @param from Dirección cuyos tokens se queman.
    /// @param amount Cantidad a quemar (18 decimales).
    function burn(address from, uint256 amount)
        external
        onlyRole(TREASURY_ROLE)
    {
        require(from != address(0), "PesoToken: burn desde la direccion cero");
        require(amount > 0, "PesoToken: el monto debe ser mayor a cero");

        _burn(from, amount);
        emit TokensBurned(from, amount, msg.sender);
    }

    /// @dev 18 decimales (estándar ERC-20).
    function decimals() public pure override returns (uint8) {
        return 18;
    }

    /// @dev Override requerido por herencia múltiple (ERC20 + AccessControl).
    function supportsInterface(bytes4 interfaceId)
        public
        view
        override(AccessControl)
        returns (bool)
    {
        return super.supportsInterface(interfaceId);
    }
}
