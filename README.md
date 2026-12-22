# Ledgerfall Labs -- LendingVault

![banner](banner.jpeg)

**Difficulty: Expert tier.** Sixth box of **Ledgerfall**, a new
8-tier blockchain/smart-contract security game -- a separate ladder
from [The Halcyon Protocol](https://github.com/A3lxq?tab=repositories&q=synnefo-)
series.

This box: a local Anvil (Foundry) devnet running `GovToken.sol`,
`MiniAMM.sol` (a bare constant-product pool, no TWAP), and
`LendingVault.sol`, which values your collateral using the pool's raw
spot price. Swap a large amount of ETH into the pool in one
transaction to spike that price, then borrow against your new,
wildly-overvalued GovToken balance before anyone trades it back down.
10 real flags, no decoys.

> "A constant-product pool's spot price is just whatever the current
> reserves say it is, and reserves move the instant anyone trades
> against them." — see [`STORY.md`](STORY.md) for the full case file.

## Running it

This box is built and provisioned per-team by
[ctf-orchestrator](https://github.com/A3lxq/CTF-orchestrator) (Docker
backend) -- this repo holds the box's own source, which the
orchestrator pulls in as a git submodule under its own
`boxes-src/ledgerfall-expert-oraclemanip/`.

To build and run it standalone for testing (from this repo's root):
```bash
docker build -t ctf-boxes/ledgerfall-expert-oraclemanip:latest -f docker/Dockerfile .
docker run -d -e CTF_SECRET=<any-string> \
    -p 8545:8545 -p 8547:8547 -p 2222:22 \
    ctf-boxes/ledgerfall-expert-oraclemanip:latest
```

Then point any `web3.py`/Foundry client at `http://<host>:8545`, and
`curl http://<host>:8547/` for the banner (all three contracts'
addresses, ABI, source, and a set of pre-funded dev accounts to use as
your own wallet) and `curl http://<host>:8547/flags` for live flag
status.

## More

- [`STORY.md`](STORY.md) — the in-universe case file
