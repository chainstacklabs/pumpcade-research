# Pumpcade frontend

Facts here are either literal strings in the live cade.market JS bundle (Next.js; 34 chunks referenced by the page under `/_next/static/chunks/`, more lazy-loaded) or responses from its backend API at `api-dev.cade.market`. Reproduce bundle facts by fetching `https://cade.market/`, downloading the referenced chunks, and grepping; reproduce backend facts with unauthenticated `GET`s (one authorized devnet test where noted).

Verified: 2026-06-18 (devnet).

## Embedded Solana addresses

All hits live in one chunk (the protocol-client chunk).

| Address | Present | Role |
|---|---|---|
| `8AELRdw1Y6fnj5GobEYFztifSNESN1RgAbPdx9DJdfxB` | yes (×1) | Program ID |
| `CJBhpUKdfQnK7WEL9RRkbcd1DJMocWvJFMJ2meiMxNLL` | yes (×1) | Factory PDA |
| `E9mjFeCuvszKPmZqV8nNXBN6YX14rsqDSqFE7adaC3Gz` | yes (×1) | Admin key |
| `BBmdk3qX3dnSTczwAsCFraUEX9WoL6BhZCi9eNP943CX` | no | IDL account (not referenced) |
| `GuQqYzfKHzU6kiCAqooYwbJdba9Ni77yqzP12vLYmnyc` | yes (×2) | Betting mint (devnet, same mint seen on sampled Market) |

The client constructs the program and factory keys directly (`new PublicKey("8AELRdw1…dfxB")`, `new PublicKey("CJBhpUK…xNLL")`).

The Anchor IDL is **not** in the bundle: `pumpcade_protocol`, `Created with Anchor`, and the instruction names (`place_bet`, `create_market`, `resolve_market`, `claim_winnings`) all return zero hits. The client builds instruction data directly. The IDL still lives on-chain at `BBmdk…943CX` (see [on-chain-state.md](on-chain-state.md)).

## Solana RPC and cluster

RPC and cluster resolve from public env config via `readPublicClientEnv()`. No RPC URL or API key appears in the bundle — greps for `helius`, `api-key`, and any RPC-URL literal across `index.html` and all referenced chunks return zero hits. (An earlier build inlined a plaintext `https://devnet.helius-rpc.com/?api-key=<KEY>` literal; it has been removed — relevant for security review.)

```
getPublicSolanaRpcUrl(readPublicClientEnv())                // RPC url from env
getPublicSolanaWsUrl  → `wss://api.${cluster}.solana.com`   // fallback
```

- `NEXT_PUBLIC_SOLANA_CLUSTER` — validated against `mainnet`/`mainnet-beta`/`devnet`/`testnet`; **defaults to `devnet`**.
- `NEXT_PUBLIC_GATEWAY_WS_URL` — a Pumpcade-operated gateway WebSocket URL, described in-code as "required in production".
- `NEXT_PUBLIC_GO_API_URL` — the backend (see Backend host).

## Cluster pinning and explorer links

The cluster is read from `NEXT_PUBLIC_SOLANA_CLUSTER` (default `devnet`), not derived from an RPC URL. The validator accepts mainnet/testnet too, but the current config resolves to `devnet`. Explorer links point at `solscan.io`:

```
`https://solscan.io/tx/${encodeURIComponent(e)}${"mainnet"===t ? "" : `?cluster=${t}`}`
```

Mainnet is special-cased to omit the `?cluster=` query param; every other cluster appends it.

## Backend host

`GO_API_URL` is baked in at build time as the literal `https://api-dev.cade.market` (no `process.env` reference):

```
let c = "https://api-dev.cade.market";
…
["EXTERNAL_LOOKUP_TIMEOUT_MS", 0, 3500, "GO_API_URL", 0, c, …]
```

`GET https://api-dev.cade.market/api/markets/totals` returns `200` with `{"data":{"live_count":…,"resolved_count":…,"total_count":…},"request_id":"…"}`. (A prior build pointed at a Railway host, now decommissioned.)

### Response envelope

Backend JSON responses are wrapped: `{"data": <payload>, "request_id": "<uuid>"}`. **Exception:** the oracle pass-through proxies (`/api/coingecko/price/{id}`, `/api/token/{address}`, `/api/pumpfun/token/{address}`) return the **raw upstream JSON with no envelope**.

Market objects carry `id` (backend UUID), `onchain_market_id` (the on-chain `market_id`), `market_pda`, `vault_pda`, `betting_mint`, `market_type`, `status`, `deadline`, `creator_address`, and `tradable`. Resolved markets additionally expose `starting_market_cap`, `final_market_cap`, `resolution_data.increased`, and `winning_side` (price markets) or `resolution_config.targetSide` + `winning_side` (non-price markets).

### Status lifecycle and totals

`/api/markets/totals` (point-in-time): `total_count` 7,493 — `completed` 7,216, `failed` 257, `active` 15, `cancelled` 4, `settling` 1. So `status` ∈ {`active`, `settling`, `completed`, `failed`, `cancelled`}. The on-chain `Factory.market_count` (~52.5k) counts something different (every Market PDA ever created) and is not expected to match this indexed set.

### Live market types

A full census of all 7,493 markets via paginated `/api/markets` returns **15 distinct `market_type` values**:

```
market_cap 6671, sports_winner 495, stock_price 116, pyth_price 48,
hyperliquid 42, polymarket_odds 38, custom 22, tomtom_congestion 18,
coingecko 18, kalshi_odds 9, pyth_crypto 7, osrs_boss_drop 3,
league_of_legends 3, trading_terminal 2, checkprice 1
```

`market_cap` dominates. The bundle still ships `espn_nba_spread`/`espn_nba_winner` code paths but **no live market uses them** — the backend consolidated sports into `sports_winner`, so the client market-type list lags the backend (see [Market types in the bundle](#market-types-in-the-bundle)).

### Prediction actors

`/api/markets/{id}/predictions` entries carry an `actor` object; some have `actor.kind = "bot"` (e.g. `PumpBot-10002`), indicating seeded/market-maker participation alongside human predictors.

### Authentication

Backend auth is **Sign-In-With-Solana**: `POST /api/auth/challenge` (with a wallet pubkey) returns a SIWS message + nonce; the wallet signs it (ed25519); `POST /api/auth/login` with the base58 signature returns a **JWT bearer token**. A valid token is sufficient for the faucet — a fully provisioned user row is not required (`POST /api/users` was observed returning `500 DB_ERROR "failed to sync user"` and `/api/users/me` `404`, yet `/api/faucet` still succeeded). No beta access code is requested anywhere in this flow.

### Endpoint catalog

Paths called as `${GO_API_URL}/api/...` (the `/api/v1/*` namespace seen in the bundle belongs to the Privy SDK, not this backend):

| Group | Path |
|---|---|
| Markets (read) | `/api/markets`, `/api/markets-page`, `/api/markets/totals`, `/api/markets/{id}`, `/api/markets/{id}/predictions?limit=&offset=`, `/api/markets/{id}/user-position`, `/api/market-series/{id}`, `/api/extension/market-configs` |
| Markets (write) | `/api/markets/{id}/predict` (POST), `/api/markets/{id}/materialize-and-predict` (POST) |
| Solana actions | `/api/solana/create-market` (POST), `/api/solana/claim` (POST), `/api/faucet` (POST) |
| Users | `/api/users` (POST), `/api/users?privyUserId=…`, `/api/users/me`, `/api/users/me/username`, `/api/users/me/oauth/x-email`, `/api/user/profile?address=…`, `/api/user/active-positions`, `/api/user/claim-status`, `/api/user/winnings`, `/api/user/{id}/balance` |
| Auth | `/api/auth/challenge`, `/api/auth/login` |
| Oracles / data | `/api/pyth/price?feedId=…`, `/api/token/{address}`, `/api/espn/game/{id}`, `/api/kalshi/market/{id}`, `/api/pumpfun/token/{address}`, `/api/hyperliquid/price`, `/api/coingecko/price/{id}`, `/api/checkprice/price/{id}`, `/api/tomtom/flow`, `/api/tomtom/geocode` |
| Swap | `/api/jupiter/quote?inputMint=&outputMint=&amount=&slippageBps=`, `/api/jupiter/swap` (POST) |
| Misc | `/api/glossary/Errors`, `/api/admin/site-alert`, `/api/human`, `/api/rip/pulls` |

**Faucet.** Dedicated `/api/faucet` (POST), driven by a `useFaucetClaim`/`claimFaucet` hook and the `onOpenFaucet` UI handlers. Verified by one authorized devnet claim: it dispenses exactly **10,000 USDC** (`{"amount":10000,"success":true,"signature":…}`; the on-chain tx postTokenBalance confirmed `10000000000` raw at 6 decimals on mint `GuQqYz…mnyc`). A second immediate claim returned **`429 FAUCET_COOLDOWN`** — `"faucet available again in 24h0m0s"`, i.e. a **24h per-wallet rate limit** (unlimited over time, not a total cap). This is the `"faucet cooldown"` string the bundle's error normaliser recognises (alongside `"insufficient usdc balance"`).

**Endpoint status** (read-only sweep of the catalog above):

- **Gone (`404`):** `/api/glossary/Errors`, `/api/human`, `/api/rip/pulls`.
- **Upstream error (`502`):** `/api/kalshi/market/{id}`, `/api/jupiter/quote`.
- **Live (`200`):** `/api/markets`, `/api/markets-page`, `/api/markets/totals`, `/api/extension/market-configs`, `/api/admin/site-alert`, `/api/token/{addr}`, `/api/pyth/price`, `/api/coingecko/price/{id}`, `/api/pumpfun/token/{addr}`.
- **Auth-gated (`401`) / missing-param (`400`):** `/api/users/me`, `/api/user/active-positions`, `/api/hyperliquid/price`, `/api/tomtom/flow`.

## Wallet stack

Privy app configuration:

```
appId: "cmhppacwn000pjp0chp6s1r9h"
config: {
  loginMethodsAndOrder: { primary: ["phantom", "google", "twitter"] },
  appearance: { theme: "dark", accentColor: "#FF8A00", … }
}
```

Wallet plumbing is via the Privy SDK. The Solana Wallet-Adapter library (literal `wallet-adapter`) is not present. Other wallet identifiers in the Privy SDK chunk: `phantom`, `solflare`, `backpack`, `glow`, `jupiter`, `mobile_wallet_adapter`, `wallet_connect`, plus EVM wallets (`metamask`, `coinbase_wallet`, `rainbow`, `okx_wallet`, `trust`, `base_account`).

Privy cookie/header tokens observed: `privy-app-id`, `privy-id-token`, `privy-refresh-token`, `privy-session`, `privy-token`, `privy-v2`, `privy-authorization-signature`, `privy-ca-id`, `privy-client`, `privy-client-id`.

## Market types in the bundle

`market_type` strings present in the bundle:

```
market_cap, polymarket_odds, kalshi_odds, tomtom_congestion,
stock_price, pyth_price, pyth_crypto, hyperliquid, trading_terminal,
espn_nba_spread, espn_nba_winner
```

These are the strings in the **bundle**; the **live backend** set differs — see [Live market types](#live-market-types) (15 types, led by `market_cap`). `espn_nba_spread`/`espn_nba_winner` appear in the bundle but have no live markets (sports consolidated into `sports_winner`); the client market-type code lags the backend.

Internal source-code list (used elsewhere in the client, distinct from `market_type`):

```
["pumpfun", "tradingterminal", "coingecko", "checkprice",
 "stock", "pyth", "hyperliquid", "polymarket", "kalshi", "tomtom"]
```

## Product surface

Three client-side features in the bundle. Internals that live in the browser extension or the chat bot are noted as not-in-bundle.

### Market creation (no duration menu)

The web "create market" flow does **not** present a 1/5/10/30-minute picker. It POSTs just `{marketId}` to `/api/solana/create-market` (with an `Idempotency-Key` header) to **materialize a backend-defined market on-chain**, then reads back `onchain_market_id`/`market_pda`/`vault_pda`. Durations are therefore **backend/series-defined**, not a frontend choice — per-type windows exist instead (e.g. `HYPERLIQUID_SERIES_WINDOWS = [1, 5]` minutes). The on-chain program itself accepts an arbitrary `end_time` (see [protocol.md](protocol.md)).

### Browser extension

A first-class browser extension is referenced from the web app: `fetchLaunchMarketConfigs` calls `/api/extension/market-configs`, a `content_script` value appears in the analytics source enum (alongside `banner`, `button`, `card`, `chart`, `service_worker`…), and onboarding copy reads "Install the [X] browser extension". The widget-injection logic (per-site targeting of Pump.fun/Polymarket/Kalshi) lives in the extension package itself, not this web bundle — referenced here but not reproduced from it.

### Livestream integration

Markets carry a `livestream_url` field, and the client embeds streams directly: a Twitch iframe (`https://embed.twitch.tv?channel=…&parent=…`), Twitch URL parsing (`hostname.includes("twitch.tv")`), `kick` references, and `league_of_legends` markets that embed a Twitch channel. The `predict [amount] yes/no` chat-command grammar described at docs.cade.market is **not in the web bundle** — it belongs to the chat bot/backend; the bundle's `/predict` hits are the REST `/api/markets/{id}/predict` endpoint, not a chat parser.

## Practice mode

The build includes an onboarding/practice flow: a `/market/practice` route, a `practiceScenario` analytics area, and `pumpcade_practice_*` client-storage keys. UI copy: *"Submit the real form, then follow a simulated market through participation, a practice bid, and resolution."* Surfaced through `onOpenTutorial`/`onOpenGuide` handlers alongside the faucet.
