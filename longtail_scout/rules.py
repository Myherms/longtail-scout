"""Aturan penyaringan dan skor LongTail Scout.

Setiap aturan menghasilkan flag yang bisa dibuktikan dari data mentah:
angka CoinGecko (kapitalisasi, volume, perubahan harga) atau state mint di Solana.
Tidak ada angka yang ditebak: kalau data tidak ada, aturan dilewati dengan alasan.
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
    """Skor 0..1 dari sinyal yang terukur, bukan sentimen.

    Bobot: likuiditas relatif (vol/mcap) 40%, momentum 7d yang wajar 30%,
    risiko konsentrasi holder 20%, jarak dari puncak 10%.
    """
    vm = v.checks.get("vol_mcap") or 0.0
    vm_score = min(vm / 0.15, 1.0)                     # 15% kapitalisasi/hari sudah sehat

    ch7 = v.change_7d if v.change_7d is not None else 0.0
    if ch7 <= -35 or ch7 >= 120:                        # jatuh tajam atau sudah pump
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
    """Terapkan aturan keras; yang gagal tidak masuk brief sebagai peluang."""
    reasons: list[str] = []

    if v.market_cap < cfg.min_market_cap:
        reasons.append(f"market cap ${v.market_cap:,.0f} di bawah lantai ${cfg.min_market_cap:,.0f}")
    if v.market_cap > cfg.max_market_cap:
        reasons.append(f"market cap ${v.market_cap:,.0f} di atas batas ${cfg.max_market_cap:,.0f}")
    if v.volume_24h < cfg.min_volume_24h:
        reasons.append(f"volume 24 jam ${v.volume_24h:,.0f} di bawah ${cfg.min_volume_24h:,.0f}")

    vm = v.checks.get("vol_mcap")
    if vm is not None and vm < cfg.min_vol_mcap:
        reasons.append(f"volume/kapitalisasi {vm:.3f} di bawah {cfg.min_vol_mcap}")

    if v.checks.get("mint_authority"):
        reasons.append("mint authority masih aktif, supply bisa ditambah")
    if v.checks.get("freeze_authority"):
        reasons.append("freeze authority masih aktif, holder bisa dibekukan")
    if v.checks.get("exists") is False:
        reasons.append("mint tidak ditemukan di Solana mainnet")

    top10 = v.checks.get("top10_share")
    if top10 is not None and top10 > cfg.max_top10_share:
        reasons.append(f"top 10 holder memegang {top10:.0%} supply")

    v.flags = reasons
    v.score = score_of(v)
    v.passed = not reasons
    return v
