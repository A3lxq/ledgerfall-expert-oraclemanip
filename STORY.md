# Case File 6: LendingVault

Ledgerfall Labs built an in-house lending product fast, and "fast" meant
reading a token's price from the one place already on-chain that could
answer the question: Ledgerfall's own GovToken/ETH pool. It works
perfectly in every demo, because every demo is a single, ordinary swap
followed by a single, ordinary borrow.

Wren Castellano's demo isn't ordinary. A constant-product pool's spot
price is just whatever the current reserves say it is, and reserves
move the instant anyone trades against them. Push enough ETH into the
pool in one transaction, and the GovToken you walk away with --
however little of it there is -- gets valued at whatever price that
same transaction just created. Borrow against that valuation before
anyone else trades against the pool to correct it back down, and the
vault has no way to tell the difference between real collateral and a
number you manufactured thirty seconds ago.
