"""Render brief (markdown), data (json), dan dashboard (html statis)."""
from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path


def _fmt_usd(x: float | None) -> str:
    if x is None:
        return "not published"
    if x >= 1_000_000:
        return f"${x/1_000_000:.2f}M"
    if x >= 1_000:
        return f"${x/1_000:.0f}K"
    return f"${x:,.0f}"


def _fmt_pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:+.1f}%"


def brief_markdown(passed: list[dict], rejected: list[dict], meta: dict) -> str:
    lines = [
        f"# LongTail Scout brief, {meta['date']}",
        "",
        f"Universe: {meta['universe']} Solana-ecosystem coins from CoinGecko, scanned {meta['scanned']} long-tail rows "
        f"(market cap between {_fmt_usd(meta['floor'])} and {_fmt_usd(meta['ceiling'])}).",
        f"Onchain checks: {meta['onchain_checked']} mints resolved on Solana mainnet via JSON-RPC.",
        "",
        f"## Passed the rules ({len(passed)})",
        "",
    ]
    if not passed:
        lines.append("None today. Every candidate tripped at least one hard rule; the reasons are below.")
        lines.append("")
    for c in passed:
        lines += [
            f"### {c['name']} ({c['symbol'].upper()})",
            f"- Price {_fmt_usd(c['price'])} · market cap {_fmt_usd(c['market_cap'])} · 24h volume {_fmt_usd(c['volume_24h'])}",
            f"- Volume to market cap {c['vol_mcap']:.3f} per day · 24h {_fmt_pct(c['change_24h'])} · 7d {_fmt_pct(c['change_7d'])}",
            f"- Mint `{c['mint']}` · top-10 holders "
            f"{('n/a' if c['checks'].get('top10_share') is None else format(c['checks']['top10_share'], '.0%'))}"
            f" · mint authority {'live' if c['checks'].get('mint_authority') else 'revoked'}",
            f"- Score {c['score']:.2f}",
            "",
        ]
    lines += [f"## Rejected ({len(rejected)})", ""]
    for c in rejected[:20]:
        lines.append(f"- {c['symbol'].upper()} ({_fmt_usd(c['market_cap'])} mcap): " + "; ".join(c["flags"]))
    lines += [
        "",
        "## How the data is used",
        "",
        "Market cap, price, 24h volume and 7d change come from CoinGecko category `solana-ecosystem` "
        "(coins/markets). Each surviving row is resolved to its Solana mint through CoinGecko coin platforms, "
        "then checked onchain: the mint account gives mint and freeze authority, and getTokenLargestAccounts "
        "gives holder concentration. No figure here is estimated.",
        "",
        "Data: CoinGecko API. Onchain state: Solana JSON-RPC.",
    ]
    return "\n".join(lines)


def dashboard_html(passed: list[dict], rejected: list[dict], meta: dict) -> str:
    def row(c: dict) -> str:
        flags = "" if not c["flags"] else "; ".join(c["flags"])
        return (
            "<tr class='{cls}'><td><b>{sym}</b><div class='sub'>{name}</div></td>"
            "<td>{mcap}</td><td>{vol}</td><td>{vm:.3f}</td><td>{c24}</td><td>{c7}</td>"
            "<td>{top10}</td><td>{score:.2f}</td><td class='flags'>{flags}</td></tr>"
        ).format(
            cls="ok" if c["passed"] else "no",
            sym=html.escape(c["symbol"].upper()),
            name=html.escape(c["name"]),
            mcap=_fmt_usd(c["market_cap"]),
            vol=_fmt_usd(c["volume_24h"]),
            vm=(c["vol_mcap"] or 0),
            c24=_fmt_pct(c["change_24h"]),
            c7=_fmt_pct(c["change_7d"]),
            top10=("n/a" if c["checks"].get("top10_share") is None
                   else format(c["checks"]["top10_share"], ".0%")),
            score=c["score"],
            flags=html.escape(flags[:160]),
        )

    rows = "".join(row(c) for c in passed + rejected)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>LongTail Scout · {meta['date']}</title>
<style>
 :root{{--bg:#0b0f0d;--panel:#111815;--ink:#dbe6d8;--muted:#7f8f84;--ok:#7fd18a;--bad:#c76b5a;--line:#1d2a24}}
 *{{box-sizing:border-box}}
 body{{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace}}
 header{{padding:22px 24px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px}}
 h1{{font-size:17px;margin:0;letter-spacing:.5px}}
 .meta{{color:var(--muted);font-size:12px}}
 .wrap{{padding:18px 24px}}
 .cards{{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:16px}}
 .card{{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:12px 16px;min-width:150px}}
 .card b{{display:block;font-size:20px;margin-top:4px}}
 table{{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);border-radius:6px;overflow:hidden}}
 th,td{{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top}}
 th{{color:var(--muted);font-weight:500;font-size:12px;text-transform:uppercase;letter-spacing:.6px}}
 tr.ok td:first-child{{border-left:3px solid var(--ok)}}
 tr.no td:first-child{{border-left:3px solid var(--bad);opacity:.75}}
 .sub{{color:var(--muted);font-size:11px}}
 .flags{{color:var(--bad);font-size:11px;max-width:340px}}
 footer{{color:var(--muted);font-size:11px;padding:16px 24px 40px}}
</style></head>
<body>
<header>
  <div><h1>LongTail Scout</h1><div class="meta">Solana long tail, screened onchain · {meta['date']}</div></div>
  <div class="meta">Data: CoinGecko API · Onchain: Solana RPC</div>
</header>
<div class="wrap">
  <div class="cards">
    <div class="card">Scanned<b>{meta['scanned']}</b></div>
    <div class="card">Passed<b>{len(passed)}</b></div>
    <div class="card">Rejected<b>{len(rejected)}</b></div>
    <div class="card">Mints checked<b>{meta['onchain_checked']}</b></div>
  </div>
  <table>
    <thead><tr><th>Token</th><th>Mcap</th><th>Vol 24h</th><th>Vol/Mcap</th><th>24h</th><th>7d</th><th>Top10</th><th>Score</th><th>Why rejected</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</div>
<footer>Rules: market cap and volume floor, volume to market cap ratio, live mint and freeze authority, holder concentration.
Nothing here is investment advice. Figures refresh at each run; the JSON beside this page holds the raw values.</footer>
</body></html>"""


def write_outputs(outdir: Path, passed: list[dict], rejected: list[dict], meta: dict) -> dict:
    outdir.mkdir(parents=True, exist_ok=True)
    stamp = meta["date"]
    md = outdir / f"brief-{stamp}.md"
    js = outdir / f"brief-{stamp}.json"
    ht = outdir / "dashboard.html"
    md.write_text(brief_markdown(passed, rejected, meta))
    js.write_text(json.dumps({"meta": meta, "passed": passed, "rejected": rejected}, indent=1))
    ht.write_text(dashboard_html(passed, rejected, meta))
    return {"markdown": str(md), "json": str(js), "html": str(ht)}


def utc_date() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")
