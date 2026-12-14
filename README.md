# LongTail Scout

A research agent for the long tail of Solana: it scans the Coingecko `solana-ecosystem` universe, keeps the coins that are big enough to trade but small enough to be overlooked, verifies each mint onchain, and writes a daily brief with the reasons a coin was kept or dropped.

Built for the Coingecko API "Long Tail" hackathon, AI Agents track.

## What it does

1. Reads the whole Solana ecosystem category from Coingecko, ordered by market cap.
2. Keeps the long tail: market cap between $750K and $60M (configurable).
3. Resolves each coin to its Solana mint address through Coingecko's `platforms` field.
4. Checks the mint onchain: mint authority, freeze authority, token program, and holder concentration.
5. Applies hard rules. A coin that fails any rule is rejected with the reason, never silently dropped.
6. Scores what survives: volume to market cap, 7d momentum, holder concentration, distance from ATH.
7. Writes three artefacts: a markdown brief, a JSON file with every raw value, and a static dashboard.

## How the Coingecko API is used

| Call | Why |
| --- | --- |
| `GET /coins/markets?category=solana-ecosystem` | the universe: price, market cap, 24h volume, 24h and 7d change for every Solana coin |
| `GET /coins/{id}` | `platforms.solana` gives the mint address; `market_data.ath_change_percentage` feeds the score |

Market cap, volume and momentum are not decoration here, they are the filter. The market cap band defines the long tail, and volume divided by market cap is the first thing that disqualifies a dead coin. Responses are cached on disk for six hours so a rerun does not burn quota.

## How Solana is used

Every candidate is resolved against Solana mainnet over JSON-RPC:

- `getAccountInfo` on the mint, `jsonParsed`: mint authority, freeze authority, supply, decimals, owning program. A live mint authority or a live freeze authority is an automatic reject, because supply can be inflated or holders frozen.
- `getTokenLargestAccounts`: the top ten accounts as a share of supply. Above 72% is an automatic reject.

The mint address itself comes from Coingecko, so the two data sources cross-check each other: if Coingecko lists a Solana platform and the mint does not exist onchain, the coin is rejected with that reason.

## Install

No third party dependencies. Python 3.10 or newer.

```bash
git clone https://github.com/<your-handle>/longtail-scout
cd longtail-scout
cp .env.example .env      # optional, everything has a default
python3 -m longtail_scout --scan 12 --out out
```

Coingecko's public API works without a key at a lower rate limit. With a key, set `LTS_CG_BASE` to `https://pro-api.coingecko.com/api/v3` and pass the key through your environment as described in Coingecko's docs.

## Output

```
out/brief-YYYY-MM-DD.md     human brief, one section per passed coin, rejected list with reasons
out/brief-YYYY-MM-DD.json   every raw value and check, for a rerun or a diff tomorrow
out/dashboard.html          static page, opens offline, same numbers
```

## Configuration

All optional, see `.env.example`. The defaults are the rules the brief was produced with: market cap floor 750K, ceiling 60M, volume floor 120K, volume to market cap floor 0.02, top ten holder ceiling 72%.

## Guardrails

- No figure is estimated. A missing value is written as `not published` or `n/a`, never filled in.
- A rule that cannot be evaluated (RPC rate limit, missing holder data) is reported as `n/a` and does not silently pass a coin.
- Rejections keep their reasons, so a reader can disagree with a rule without rerunning anything.

## Screenshots

See `docs/` for the dashboard and terminal run that produced the sample brief in `out/`.

## Licence

MIT.
