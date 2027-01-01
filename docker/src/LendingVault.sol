// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

/// @title GovToken
/// @notice A minimal ERC20-shaped token, just enough for MiniAMM/LendingVault.
contract GovToken {
    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;
    uint256 public totalSupply;
    address public owner;

    constructor() {
        owner = msg.sender;
    }

    // Only the deployer ever mints (once, at setup, to seed MiniAMM) --
    // without this, a player can just mint themselves arbitrary
    // collateral directly and call LendingVault.borrow() without ever
    // touching MiniAMM's price, skipping the single-transaction
    // manipulation this box is actually about.
    function mint(address to, uint256 amount) external {
        require(msg.sender == owner, "not owner");
        balanceOf[to] += amount;
        totalSupply += amount;
    }

    function transfer(address to, uint256 amount) external returns (bool) {
        require(balanceOf[msg.sender] >= amount, "insufficient");
        balanceOf[msg.sender] -= amount;
        balanceOf[to] += amount;
        return true;
    }

    function approve(address spender, uint256 amount) external returns (bool) {
        allowance[msg.sender][spender] = amount;
        return true;
    }

    function transferFrom(address from, address to, uint256 amount) external returns (bool) {
        require(balanceOf[from] >= amount, "insufficient");
        require(allowance[from][msg.sender] >= amount, "not allowed");
        balanceOf[from] -= amount;
        balanceOf[to] += amount;
        allowance[from][msg.sender] -= amount;
        return true;
    }
}

/// @title MiniAMM
/// @notice A bare constant-product pool (no fee, no TWAP) between ETH and
/// GovToken -- exactly the kind of single-block-manipulable spot price that
/// should never be read directly as an oracle.
contract MiniAMM {
    GovToken public token;
    uint256 public reserveETH;
    uint256 public reserveToken;

    event Swap(address indexed who, uint256 ethIn, uint256 tokenIn, uint256 ethOut, uint256 tokenOut);

    constructor(GovToken _token) {
        token = _token;
    }

    function seed(uint256 tokenAmount) external payable {
        require(reserveETH == 0 && reserveToken == 0, "already seeded");
        require(token.transferFrom(msg.sender, address(this), tokenAmount), "transferFrom failed");
        reserveETH = msg.value;
        reserveToken = tokenAmount;
    }

    function swapETHForToken() external payable returns (uint256 outAmt) {
        uint256 k = reserveETH * reserveToken;
        uint256 newReserveETH = reserveETH + msg.value;
        uint256 newReserveToken = k / newReserveETH;
        outAmt = reserveToken - newReserveToken;
        reserveETH = newReserveETH;
        reserveToken = newReserveToken;
        require(token.transfer(msg.sender, outAmt), "transfer failed");
        emit Swap(msg.sender, msg.value, 0, 0, outAmt);
    }

    function swapTokenForETH(uint256 amountIn) external returns (uint256 outAmt) {
        require(token.transferFrom(msg.sender, address(this), amountIn), "transferFrom failed");
        uint256 k = reserveETH * reserveToken;
        uint256 newReserveToken = reserveToken + amountIn;
        uint256 newReserveETH = k / newReserveToken;
        outAmt = reserveETH - newReserveETH;
        reserveETH = newReserveETH;
        reserveToken = newReserveToken;
        (bool ok, ) = msg.sender.call{value: outAmt}("");
        require(ok, "eth transfer failed");
        emit Swap(msg.sender, 0, amountIn, outAmt, 0);
    }

    /// @notice Spot price of 1 token in wei, scaled by 1e18. This is the
    /// entire bug: it's just the current ratio of the two reserves, movable
    /// in a single transaction by anyone with enough capital for one swap.
    function getPrice() external view returns (uint256) {
        return (reserveETH * 1e18) / reserveToken;
    }
}

/// @title LendingVault
/// @notice Lets anyone borrow ETH against their own GovToken balance,
/// valuing that balance using MiniAMM's manipulable spot price directly.
contract LendingVault {
    GovToken public token;
    MiniAMM public amm;
    mapping(address => uint256) public borrowed;

    constructor(GovToken _token, MiniAMM _amm) payable {
        token = _token;
        amm = _amm;
    }

    function borrow(uint256 ethAmount) external {
        uint256 price = amm.getPrice();
        uint256 collateralValue = (token.balanceOf(msg.sender) * price) / 1e18;
        require(borrowed[msg.sender] + ethAmount <= collateralValue, "exceeds collateral value");
        borrowed[msg.sender] += ethAmount;
        (bool ok, ) = msg.sender.call{value: ethAmount}("");
        require(ok, "eth transfer failed");
    }

    function isSolved() external view returns (bool) {
        return address(this).balance == 0;
    }
}
