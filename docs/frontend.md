# Pumpcade frontend

Facts here are either literal strings in the live cade.market page and JS bundle, or responses from its backend API. On 2026-12-14 the page (Next.js) references 51 JS chunks under `https://assets.cade.market/releases/<build-hash>/_next/static/chunks/`. To reproduce bundle facts, fetch `https://cade.market/`, download the referenced chunks, and grep them. To reproduce backend facts, send unauthenticated `GET`s. Lazily loaded chunks were not downloaded, so a "0 hits" result covers only the 51 chunks referenced from `/`.

Verified: 2026-12-14 (devnet).

The build changed substantially between 2026-06-18 and 2026-12-14. [Current build](#current-build-2026-12-14) records what was verified on 2026-12-14. [Earlier build](#earlier-build-2026-06-18-superseded) keeps the 2026-06-18 record. It was not re-checked except where noted.

## Current build (2026-12-14)

### Landing page

`GET https://cade.market/` returns `200` with no redirect. (The 2026-06-29 build redirected `/` with a `307` to `/cade-cup`.) The page is a waitlist sign-up titled `Cade · Pick a side | Cade`. App routes redirect back to it: `/cade-cup`, `/leaderboard`, `/markets` and `/meme-madness` each return `307 → https://cade.market/`. `/market/practice` returns `404`.

Literal page text relevant to this repo:

| Topic | Page text |
|---|---|
| Access | "Join the waitlist and we will email you when access opens." |
| Fee | "There is a 3% fee on each prediction." |
| Crowded side | "Every round opens with a short window where everyone gets the same price. After that, joining a side that already holds most of the pot adds a small extra fee. That extra is set aside for player rewards." |
| Resolution | "Each round names its data source before it opens, like an official sports feed or a price feed. The result comes from that data, and we save the numbers so you can check them." |
| Token | "Is there a token? Yes. The token address is Eg2ymQ2aQqjMcibnmTt8erC6Tvk9PVpJZCxvVPJz2agu" |
| Referrals | "The referral program starts soon." Invite-based fee share; the page states no rate. |
| Stats | "users 23.6K+", "betting volume 5.03B", "in prizes $225K+". No source is given; not checked against the chain. |
| Operator | "Cade Market is a prediction market platform operated by Box Car Racer Holdings (Company registration No. 054288344), licensed by the National Lottery Authority of Liberia under License No. 739/2026/OG." It links to a certificate page on `gaming.nla.gov.lr`, which was not fetched. |

The 3% fee and the crowded-side surcharge are the product's stated terms. They differ from program `8AEL…dfxB`, whose Factory charges a flat 100 bps (see [on-chain-state.md](on-chain-state.md)). They have not been checked against the program the current build references.

On 2026-12-14 the token address `Eg2y…2agu` was a mainnet-beta SPL Token mint: 6 decimals, mint and freeze authority both null, raw supply `998988845522849`. It was null on devnet. Nothing on-chain links it to the protocol addresses in [ADDRESSES.md](../ADDRESSES.md).

### Public env config

The bundle inlines its `NEXT_PUBLIC_*` config as literals in one object (excerpt):

```
NEXT_PUBLIC_PUMPCADE_PROGRAM_ID:      "Fdk13dh6CJQ29dgJqPQDdpn2Htrp9EJbfR8wYvn4pHp2"
NEXT_PUBLIC_SOLANA_CLUSTER:           "devnet"
NEXT_PUBLIC_SOLANA_NETWORK_PROFILE:   "cluster"
NEXT_PUBLIC_SETTLEMENT_MINT:          "2mx9rR43WGb8uXeUbQBDTY99uXtNQ3rnoejczWU5FqDr"
NEXT_PUBLIC_USDC_MINT:                "2mx9rR43WGb8uXeUbQBDTY99uXtNQ3rnoejczWU5FqDr"
NEXT_PUBLIC_SETTLEMENT_TOKEN_PROGRAM: "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
NEXT_PUBLIC_CONTEST_TOKEN_MODE:       "true"
NEXT_PUBLIC_CONTEST_TOKEN_LABEL:      "Contest Tokens"
NEXT_PUBLIC_GO_API_URL:               "https://cade.market"
NEXT_PUBLIC_GATEWAY_WS_URL:           "wss://cade.market/ws"
NEXT_PUBLIC_PRIVY_APP_ID:             "cmqssvpqx00170cl21jieqacw"
```

`NEXT_PUBLIC_SOLANA_RPC_URL` and `NEXT_PUBLIC_SOLANA_WS_URL` are read from runtime env, not inlined.

- **Cluster:** still `devnet`. The resolver accepts `mainnet`/`mainnet-beta`/`devnet`/`testnet`, and another code path still defaults an empty value to `devnet` (`NEXT_PUBLIC_SOLANA_CLUSTER?.trim()||"devnet"`).
- **Program:** `Fdk13…pHp2`, not `8AEL…dfxB`. What was verified on-chain about it is in [ADDRESSES.md](../ADDRESSES.md#program-referenced-by-the-current-frontend). This repo's IDL and reverse-engineering cover `8AEL…dfxB` only.
- **Settlement mint:** the Token-2022 mint `2mx9…FqDr`, labelled "Contest Tokens". The old betting mint `GuQqYz…mnyc` appears once, only as the last fallback (`NEXT_PUBLIC_SETTLEMENT_MINT||NEXT_PUBLIC_USDC_MINT||"GuQqYz…"`).
- **Privy:** a different app ID from the 2026-06-18 build (`cmhppacwn000pjp0chp6s1r9h`, 0 hits).

### Embedded Solana addresses

| Address | Hits | Role |
|---|---|---|
| `8AELRdw1Y6fnj5GobEYFztifSNESN1RgAbPdx9DJdfxB` | 0 | Old program ID |
| `CJBhpUKdfQnK7WEL9RRkbcd1DJMocWvJFMJ2meiMxNLL` | 0 | Old Factory PDA |
| `E9mjFeCuvszKPmZqV8nNXBN6YX14rsqDSqFE7adaC3Gz` | 0 | Old admin key |
| `BBmdk3qX3dnSTczwAsCFraUEX9WoL6BhZCi9eNP943CX` | 0 | Old IDL account |
| `GuQqYzfKHzU6kiCAqooYwbJdba9Ni77yqzP12vLYmnyc` | 1 | Fallback settlement mint |
| `Fdk13dh6CJQ29dgJqPQDdpn2Htrp9EJbfR8wYvn4pHp2` | 1 | `NEXT_PUBLIC_PUMPCADE_PROGRAM_ID` |
| `2mx9rR43WGb8uXeUbQBDTY99uXtNQ3rnoejczWU5FqDr` | 2 | Settlement / USDC mint |

The Anchor IDL is still not in the bundle: `pumpcade_protocol`, `Created with Anchor`, `place_bet` and `claim_winnings` all return 0 hits.

### RPC keys and explorer links

- No RPC API key: `helius` and `api-key` return 0 hits. The only Solana RPC literals are the public `api.devnet.solana.com` and `api.mainnet-beta.solana.com`, plus the fallback `wss://api.${cluster}.solana.com`. Keyless `*.g.alchemy.com/v2` base URLs for EVM chains also appear. The single `apiKey=` hit is a template variable (`?apiKey=${r}`), not a literal.
- Explorer links still use `https://solscan.io` and append `?cluster=${cluster}` except on mainnet. New in this build: a "Payout received" toast links `https://solscan.io/tx/<sig>?cluster=mainnet`, but only when the event's network is `mainnet-beta`.

### Backend host

The backend base is now `https://cade.market` (`NEXT_PUBLIC_GO_API_URL`). The bundle still names `api-dev.cade.market` in a host allow-set (`new Set(["api-dev.cade.market"])`). On 2026-12-14 that name was a CNAME to an AWS load-balancer name that returns NXDOMAIN (Cloudflare DNS-over-HTTPS `Status: 3`). The old host does not resolve; `tools/api_probe.py` and `trading/backend_client.py` now use `https://cade.market`.

Responses are no longer wrapped in `{"data": …, "request_id": …}`. `GET /api/markets/totals` returns the bare object `{"total_count":0,"live_count":0,"resolved_count":0}`.

Unauthenticated `GET`s on 2026-12-14:

| Path | Result |
|---|---|
| `/api/markets/totals` | `200`, all counts `0` |
| `/api/markets?limit=2` | `200`, `{"markets":[],"count":0,"total_count":0,"has_more":false,"next_cursor":""}` |
| `/api/activity` | `200`, 50 events: 40 `order`, 8 `market_resolved`, 1 `market_voided`, 1 `market_created` |
| `/api/users/me` | `401`, `"user auth token is required"` |
| `/api/cade-cup/registrations` | `405` (GET not allowed) |
| `/api/extension/market-configs`, `/api/admin/site-alert` | `404` |
| `/api/leaderboard` | no response within 15 s |

The newest `/api/activity` event is a `market_resolved` (`market_type` `pumpfun_market_cap`) with signature `4TWrFCfYbC…`. That is also the newest devnet transaction of `Fdk13…pHp2` (2026-09-22 05:34 UTC), and the event's `market_pda` `DWbha15ALCqyVLgnDQef2hpGmrjA6uVmMRjkn38ghbpT` is owned by `Fdk13…pHp2`. The current backend indexes the new program, not `8AEL…dfxB`.

Backend paths referenced in the bundle (`/api/v1/*` belongs to the Privy SDK):

| Group | Paths |
|---|---|
| Auth | `/api/auth/challenge`, `/api/auth/login`, `/api/auth/oauth-continuations{,/consume,/inspect}` |
| Users | `/api/users`, `/api/users/complete-signup`, `/api/users/metadata`, `/api/users/by-username/{name}`, `/api/users/me` + `/positions`, `/credits`, `/credits/grant`, `/membership`, `/contact-preferences`, `/storage-consent`, `/avatar`, `/username`, `/oauth/x-email` |
| Cade Cup, leaderboard, referrals | `/api/cade-cup/registrations`, `/api/cade-cup/registrations/me`, `/api/leaderboard`, `/api/leaderboard/rank`, `/api/leaderboard/daily-titles`, `/api/referrals/me`, `/api/referrals/me/custom-code` |
| Tournaments | `/api/tournaments`, `/api/tournaments/{id}…`, `/api/admin/tournaments/{id}…`, `/api/admin/tournament-launches/{id}…`, `/api/admin/meme-madness/…` |
| Transactions / wallet | `/api/transactions/submit`, `/api/transactions/{id}…`, `/api/wallet/transfers/{id}/build` |
| Other | `/api/activity`, `/api/markets/{id}…`, `/api/campaigns/{id}…`, `/api/sources/{id}…`, `/api/newsletter/subscribe`, `/api/human`, `/api/tomtom/{flow,geocode,static-map}` |

No faucet: `faucet` and `/api/faucet` return 0 hits.

### Routes: Cade Cup, leaderboard, referrals

The bundle ships a route registry (`id` → `canonicalPath`): `home` `/`, `meme_madness_wrapped` `/meme-madness/wrapped-home`, `voting` `/meme-madness/voting`, `battle` `/meme-madness/battle`, `leaderboard` `/leaderboard`, `markets` `/market`, `sports` `/sports`, `profile` `/profile`, `results` `/meme-madness/results`, `registration` `/meme-madness/register`, `cade_cup` `/cade-cup`, `shares` `/share/pnl`. A feature list describes `cade_cup` as "Cade Cup registration and campaign surfaces." and Meme Madness as "Tournament, battle and voting surfaces.".

The code for Cade Cup, the leaderboard and referrals is still shipped, but on the live site their routes redirect to `/`. Referrals appear to users only as the landing-page copy above. The string "Cade Cup Credits" returns 0 hits.

## Earlier build (2026-06-18, superseded)

> This section describes the build verified 2026-06-18. That build loaded 34 chunks from `/_next/static/chunks/` (more lazy-loaded) and used the backend at `api-dev.cade.market`, including one authorized devnet faucet test. It was not re-checked against the current build except as noted in [Current build](#current-build-2026-12-14). Several facts below no longer hold: the program, Factory and admin addresses are absent from the bundle, the faucet is gone, `api-dev.cade.market` does not resolve, and responses are no longer enveloped.

### Embedded Solana addresses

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

### Solana RPC and cluster

RPC and cluster resolve from public env config via `readPublicClientEnv()`. No RPC URL or API key appears in the bundle — greps for `helius`, `api-key`, and any RPC-URL literal across `index.html` and all referenced chunks return zero hits. (An earlier build inlined a plaintext `https://devnet.helius-rpc.com/?api-key=<KEY>` literal; it has been removed — relevant for security review.)

```
getPublicSolanaRpcUrl(readPublicClientEnv())                // RPC url from env
getPublicSolanaWsUrl  → `wss://api.${cluster}.solana.com`   // fallback
```

- `NEXT_PUBLIC_SOLANA_CLUSTER` — validated against `mainnet`/`mainnet-beta`/`devnet`/`testnet`; **defaults to `devnet`**.
- `NEXT_PUBLIC_GATEWAY_WS_URL` — a Pumpcade-operated gateway WebSocket URL, described in-code as "required in production".
- `NEXT_PUBLIC_GO_API_URL` — the backend (see Backend host).

### Cluster pinning and explorer links

The cluster is read from `NEXT_PUBLIC_SOLANA_CLUSTER` (default `devnet`), not derived from an RPC URL. The validator accepts mainnet/testnet too, but the current config resolves to `devnet`. Explorer links point at `solscan.io`:

```
`https://solscan.io/tx/${encodeURIComponent(e)}${"mainnet"===t ? "" : `?cluster=${t}`}`
```

Mainnet is special-cased to omit the `?cluster=` query param; every other cluster appends it.

### Backend host

`GO_API_URL` is baked in at build time as the literal `https://api-dev.cade.market` (no `process.env` reference):

```
let c = "https://api-dev.cade.market";
…
["EXTERNAL_LOOKUP_TIMEOUT_MS", 0, 3500, "GO_API_URL", 0, c, …]
```

`GET https://api-dev.cade.market/api/markets/totals` returns `200` with `{"data":{"live_count":…,"resolved_count":…,"total_count":…},"request_id":"…"}`. (A prior build pointed at a Railway host, now decommissioned.)

#### Response envelope

Backend JSON responses are wrapped: `{"data": <payload>, "request_id": "<uuid>"}`. **Exception:** the oracle pass-through proxies (`/api/coingecko/price/{id}`, `/api/token/{address}`, `/api/pumpfun/token/{address}`) return the **raw upstream JSON with no envelope**.

Market objects carry `id` (backend UUID), `onchain_market_id` (the on-chain `market_id`), `market_pda`, `vault_pda`, `betting_mint`, `market_type`, `status`, `deadline`, `creator_address`, and `tradable`. Resolved markets additionally expose `starting_market_cap`, `final_market_cap`, `resolution_data.increased`, and `winning_side` (price markets) or `resolution_config.targetSide` + `winning_side` (non-price markets).

#### Status lifecycle and totals

`/api/markets/totals` (point-in-time): `total_count` 7,493 — `completed` 7,216, `failed` 257, `active` 15, `cancelled` 4, `settling` 1. So `status` ∈ {`active`, `settling`, `completed`, `failed`, `cancelled`}. The on-chain `Factory.market_count` (~52.5k) counts something different (every Market PDA ever created) and is not expected to match this indexed set.

#### Live market types

A full census of all 7,493 markets via paginated `/api/markets` returns **15 distinct `market_type` values**:

```
market_cap 6671, sports_winner 495, stock_price 116, pyth_price 48,
hyperliquid 42, polymarket_odds 38, custom 22, tomtom_congestion 18,
coingecko 18, kalshi_odds 9, pyth_crypto 7, osrs_boss_drop 3,
league_of_legends 3, trading_terminal 2, checkprice 1
```

`market_cap` dominates. The bundle still ships `espn_nba_spread`/`espn_nba_winner` code paths but **no live market uses them** — the backend consolidated sports into `sports_winner`, so the client market-type list lags the backend (see [Market types in the bundle](#market-types-in-the-bundle)).

#### Prediction actors

`/api/markets/{id}/predictions` entries carry an `actor` object; some have `actor.kind = "bot"` (e.g. `PumpBot-10002`), indicating seeded/market-maker participation alongside human predictors.

#### Authentication

Backend auth is **Sign-In-With-Solana**: `POST /api/auth/challenge` (with a wallet pubkey) returns a SIWS message + nonce; the wallet signs it (ed25519); `POST /api/auth/login` with the base58 signature returns a **JWT bearer token**. A valid token is sufficient for the faucet — a fully provisioned user row is not required (`POST /api/users` was observed returning `500 DB_ERROR "failed to sync user"` and `/api/users/me` `404`, yet `/api/faucet` still succeeded). No beta access code is requested anywhere in this flow.

#### Endpoint catalog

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

### Wallet stack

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

### Market types in the bundle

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

### Product surface

Three client-side features in the bundle. Internals that live in the browser extension or the chat bot are noted as not-in-bundle.

#### Market creation (no duration menu)

The web "create market" flow does **not** present a 1/5/10/30-minute picker. It POSTs just `{marketId}` to `/api/solana/create-market` (with an `Idempotency-Key` header) to **materialize a backend-defined market on-chain**, then reads back `onchain_market_id`/`market_pda`/`vault_pda`. Durations are therefore **backend/series-defined**, not a frontend choice — per-type windows exist instead (e.g. `HYPERLIQUID_SERIES_WINDOWS = [1, 5]` minutes). The on-chain program itself accepts an arbitrary `end_time` (see [protocol.md](protocol.md)).

#### Browser extension

A first-class browser extension is referenced from the web app: `fetchLaunchMarketConfigs` calls `/api/extension/market-configs`, a `content_script` value appears in the analytics source enum (alongside `banner`, `button`, `card`, `chart`, `service_worker`…), and onboarding copy reads "Install the [X] browser extension". The widget-injection logic (per-site targeting of Pump.fun/Polymarket/Kalshi) lives in the extension package itself, not this web bundle — referenced here but not reproduced from it.

#### Livestream integration

Markets carry a `livestream_url` field, and the client embeds streams directly: a Twitch iframe (`https://embed.twitch.tv?channel=…&parent=…`), Twitch URL parsing (`hostname.includes("twitch.tv")`), `kick` references, and `league_of_legends` markets that embed a Twitch channel. The `predict [amount] yes/no` chat-command grammar described at docs.cade.market is **not in the web bundle** — it belongs to the chat bot/backend; the bundle's `/predict` hits are the REST `/api/markets/{id}/predict` endpoint, not a chat parser.

### Practice mode

The build includes an onboarding/practice flow: a `/market/practice` route, a `practiceScenario` analytics area, and `pumpcade_practice_*` client-storage keys. UI copy: *"Submit the real form, then follow a simulated market through participation, a practice bid, and resolution."* Surfaced through `onOpenTutorial`/`onOpenGuide` handlers alongside the faucet.
