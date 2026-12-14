#!/usr/bin/env python3
"""LongTail Scout: agen riset Solana long tail berbasis data CoinGecko + state onchain Solana.

Alur: ambil universe kategori solana-ecosystem -> saring ekor panjang -> ambil mint dari
CoinGecko -> cek mint & konsentrasi holder di Solana -> skor -> brief markdown + json + dashboard.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from longtail_scout.api import ApiError, CoinGecko, Solana
from longtail_scout.config import load
from longtail_scout.render import utc_date, write_outputs
from longtail_scout.rules import Verdict, evaluate, vol_mcap


def build_verdict(row: dict, mint: str | None) -> Verdict:
    return Verdict(
        coin_id=row.get("id", ""),
        symbol=row.get("symbol", ""),
        name=row.get("name", ""),
        price=float(row.get("current_price") or 0),
        market_cap=float(row.get("market_cap") or 0),
        volume_24h=float(row.get("total_volume") or 0),
        change_24h=row.get("price_change_percentage_24h_in_currency"),
        change_7d=row.get("price_change_percentage_7d_in_currency"),
        mint=mint,
        checks={"vol_mcap": vol_mcap(float(row.get("total_volume") or 0), float(row.get("market_cap") or 0))},
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="LongTail Scout")
    ap.add_argument("--scan", type=int, default=None, help="jumlah kandidat yang diperiksa onchain")
    ap.add_argument("--out", default="out", help="folder keluaran")
    ap.add_argument("--coin", action="append", default=None, help="paksa coin id tertentu (debug)")
    args = ap.parse_args()

    cfg = load()
    limit = args.scan or cfg.scan_limit
    cg = CoinGecko(cfg.coingecko_base, cfg.request_pause, cache_dir=str(Path(args.out) / ".cgcache"))
    sol = Solana(cfg.solana_rpc)

    print(f"[1/4] reading the Solana universe from Coingecko ({cfg.coingecko_base})", flush=True)
    rows = cg.solana_markets(pages=5)
    if not rows:
        print("empty universe: Coingecko returned no rows", file=sys.stderr)
        return 2
    print(f"      {len(rows)} coins read", flush=True)

    if args.coin:
        wanted = set(args.coin)
        rows = [r for r in rows if r.get("id") in wanted]

    tail = [r for r in rows
            if cfg.min_market_cap <= float(r.get("market_cap") or 0) <= cfg.max_market_cap]
    tail.sort(key=lambda r: float(r.get("market_cap") or 0))
    candidates = tail[:limit]
    print(f"[2/4] {len(tail)} coins fall inside the long tail band, checking {len(candidates)} onchain", flush=True)

    passed: list[dict] = []
    rejected: list[dict] = []
    checked = 0

    for i, row in enumerate(candidates, 1):
        v = build_verdict(row, None)
        try:
            detail = cg.coin(row["id"])
            mint = (((detail.get("platforms") or {}).get("solana")) or None)
            v.mint = mint
            md = detail.get("market_data") or {}
            ath = (md.get("ath_change_percentage") or {}).get("usd")
            v.checks["ath_change_percentage"] = float(ath) if ath is not None else None
        except ApiError as e:
            v.checks["error"] = str(e)[:120]

        if v.mint:
            try:
                v.checks.update(sol.mint_info(v.mint))
                checked += 1
            except ApiError as e:
                v.checks["onchain_error"] = str(e)[:120]
            try:
                v.checks.update(sol.top_holders(v.mint))
            except ApiError as e:
                v.checks["holders_error"] = str(e)[:120]

        evaluate(v, cfg)
        (passed if v.passed else rejected).append(v.as_dict())
        tag = "PASS" if v.passed else "REJECT"
        print(f"      [{i}/{len(candidates)}] {v.symbol.upper():10s} {tag:6s} score={v.score:.2f}", flush=True)

    passed.sort(key=lambda c: c["score"], reverse=True)
    rejected.sort(key=lambda c: -(c["market_cap"] or 0))

    meta = {
        "date": utc_date(),
        "universe": len(rows),
        "scanned": len(candidates),
        "floor": cfg.min_market_cap,
        "ceiling": cfg.max_market_cap,
        "onchain_checked": checked,
        "rules": {
            "min_market_cap": cfg.min_market_cap,
            "max_market_cap": cfg.max_market_cap,
            "min_volume_24h": cfg.min_volume_24h,
            "min_vol_mcap": cfg.min_vol_mcap,
            "max_top10_share": cfg.max_top10_share,
        },
    }
    files = write_outputs(Path(args.out), passed, rejected, meta)
    print(f"[3/4] brief written: {files['markdown']}")
    print(f"[4/4] dashboard written: {files['html']}")
    print(json.dumps({"passed": len(passed), "rejected": len(rejected), "checked": checked}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
