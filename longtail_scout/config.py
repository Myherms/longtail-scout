"""LongTail Scout configuration (no external dependencies)."""
import os
from dataclasses import dataclass

KEY_FILE = os.path.expanduser("~/.hermes/secrets/coingecko_api.txt")


def _has_key() -> bool:
    return bool(os.getenv("COINGECKO_API_KEY")) or os.path.exists(KEY_FILE)


def _default_base() -> str:
    """Use the Pro API when a hackathon key is available, the public one otherwise."""
    if os.getenv("LTS_CG_BASE"):
        return os.getenv("LTS_CG_BASE")
    return "https://pro-api.coingecko.com/api/v3" if _has_key() else "https://api.coingecko.com/api/v3"


@dataclass(frozen=True)
class Config:
    # Long tail = outside the large caps, but not micro caps that are unshippable
    min_market_cap: float = float(os.getenv("LTS_MIN_MCAP", 750_000))
    max_market_cap: float = float(os.getenv("LTS_MAX_MCAP", 60_000_000))
    min_volume_24h: float = float(os.getenv("LTS_MIN_VOLUME", 120_000))
    min_vol_mcap: float = float(os.getenv("LTS_MIN_VOL_MCAP", 0.02))
    max_top10_share: float = float(os.getenv("LTS_MAX_TOP10", 0.72))
    scan_limit: int = int(os.getenv("LTS_SCAN_LIMIT", 24))
    coingecko_base: str = _default_base()
    solana_rpc: str = os.getenv("LTS_SOLANA_RPC", "https://api.mainnet-beta.solana.com")
    telegram_token: str = os.getenv("LTS_TELEGRAM_TOKEN", "")
    telegram_chat: str = os.getenv("LTS_TELEGRAM_CHAT", "")
    request_pause: float = float(os.getenv("LTS_PAUSE", 1.5 if _has_key() else 6.0))


def load() -> Config:
    """RPC: only use a Helius key when the file really holds one (UUID format).
    helius_account.txt holds account credentials, not an API key, so never use it raw."""
    import re

    rpc = os.getenv("LTS_SOLANA_RPC", "")
    if not rpc:
        key_path = os.path.expanduser("~/.hermes/secrets/helius_account.txt")
        key = ""
        try:
            first = open(key_path).readline().strip()
            if re.fullmatch(r"[0-9a-fA-F-]{36}", first):
                key = first
        except OSError:
            key = ""
        rpc = (f"https://mainnet.helius-rpc.com/?api-key={key}" if key
               else "https://api.mainnet-beta.solana.com")
    cfg = Config()
    return Config(solana_rpc=rpc) if rpc != cfg.solana_rpc else cfg
