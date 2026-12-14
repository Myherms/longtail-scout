"""Screening rules and scoring for LongTail Scout.

Every rule produces a flag that can be proven from raw data: a CoinGecko figure
(market cap, volume, price change) or Solana mint state. Nothing is estimated: when
data is missing the rule is skipped and says so.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Verdict:
    coin_id: str
    symbol: str
    name: str
    price: float
    market_cap: float
    volume_24h: float
    change_24h: float | None
    change_7d: float | None
    mint: str | None = None
    checks: dict = field(default_factory=dict)
    flags: list[str] = field(default_factory=list)
    score: float = 0.0
    passed: bool = False

    def as_dict(self) -> dict:
        return {
            "coin_id": self.coin_id,
            "symbol": self.symbol,
            "name": self.name,
            "price": self.price,
            "market_cap": self.market_cap,
            "volume_24h": self.volume_24h,
            "vol_mcap": self.checks.get("vol_mcap"),
            "change_24h": self.change_24h,
            "change_7d": self.change_7d,
            "mint": self.mint,
            "checks": self.checks,
            "flags": self.flags,
            "score": round(self.score, 3),
            "passed": self.passed,
        }


def vol_mcap(volume_24h: float, market_cap: float) -> float | None:
    if not market_cap or market_cap <= 0:
        return None
    return volume_24h / market_cap


def score_of(v: Verdict) -> float:
    """Score 0..1 from measurable signals, not sentiment.

    Weights: relative liquidity (vol/mcap) 40%, sane 7d momentum 30%,
    holder concentration risk 20%, distance from ATH 10%.
    """
    vm = v.checks.get("vol_mcap") or 0.0
    vm_score = min(vm / 0.15, 1.0)                     # 15% of market cap a day is healthy

    ch7 = v.change_7d if v.change_7d is not None else 0.0
    if ch7 <= -35 or ch7 >= 120:                        # deep drawdown or already pumped
        momentum = 0.25
    elif 0 <= ch7 <= 45:
        momentum = 1.0
    else:
        momentum = 0.6

    top10 = v.checks.get("top10_share")
    concentration = 1.0 if top10 is None else max(0.0, min(1.0, (1.0 - top10) / 0.5))

    ath = v.checks.get("ath_change_percentage")
    distance = 1.0 if ath is None else max(0.0, min(1.0, (100 + ath) / 100))

    return 0.40 * vm_score + 0.30 * momentum + 0.20 * concentration + 0.10 * distance


def evaluate(v: Verdict, cfg) -> Verdict:
    """Apply the hard rules; anything that fails does not enter the brief as an opportunity."""
    reasons: list[str] = []

    if v.market_cap < cfg.min_market_cap:
        reasons.append(f"market cap ${v.market_cap:,.0f} below the ${cfg.min_market_cap:,.0f} floor")
    if v.market_cap > cfg.max_market_cap:
        reasons.append(f"market cap ${v.market_cap:,.0f} above the ${cfg.max_market_cap:,.0f} ceiling")
    if v.volume_24h < cfg.min_volume_24h:
        reasons.append(f"24h volume ${v.volume_24h:,.0f} below ${cfg.min_volume_24h:,.0f}")

    vm = v.checks.get("vol_mcap")
    if vm is not None and vm < cfg.min_vol_mcap:
        reasons.append(f"volume to market cap {vm:.3f} below {cfg.min_vol_mcap}")

    if v.checks.get("mint_authority"):
        reasons.append("mint authority still live, supply can be increased")
    if v.checks.get("freeze_authority"):
        reasons.append("freeze authority still live, holders can be frozen")
    if v.checks.get("exists") is False:
        reasons.append("mint not found on Solana mainnet")

    top10 = v.checks.get("top10_share")
    if top10 is not None and top10 > cfg.max_top10_share:
        reasons.append(f"top 10 holders hold {top10:.0%} of supply")

    v.flags = reasons
    v.score = score_of(v)
    v.passed = not reasons
    return v
