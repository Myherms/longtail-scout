"""Thin clients for the CoinGecko API and Solana JSON-RPC (stdlib only)."""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

UA = "LongTailScout/1.0 (hackathon build)"


class ApiError(RuntimeError):
    pass


KEY_FILE = Path(os.path.expanduser("~/.hermes/secrets/coingecko_api.txt"))


def api_key() -> str:
    """Read the optional Coingecko key from the environment or the secret file."""
    key = os.getenv("COINGECKO_API_KEY", "").strip()
    if key:
        return key
    try:
        return KEY_FILE.read_text().strip()
    except OSError:
        return ""


def _auth_headers(url: str) -> dict:
    key = api_key()
    if not key:
        return {}
    if "pro-api.coingecko.com" in url:
        return {"x-cg-pro-api-key": key}
    if "api.coingecko.com" in url:
        return {"x-cg-demo-api-key": key}
    return {}


def _get(url: str, timeout: int = 30, retries: int = 3) -> dict:
    last = None
    for attempt in range(retries):
        headers = {"User-Agent": UA, "Accept": "application/json", **_auth_headers(url)}
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode() or "{}")
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 500, 502, 503):
                time.sleep(4 * (attempt + 1))
                continue
            raise ApiError(f"HTTP {e.code} for {url}") from e
        except Exception as e:  # jaringan
            last = e
            time.sleep(2 * (attempt + 1))
    raise ApiError(f"gagal {url}: {last}")


class CoinGecko:
    def __init__(self, base: str, pause: float = 2.5, cache_dir: str | None = None, ttl: int = 6 * 3600):
        self.base = base.rstrip("/")
        self.pause = pause
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.ttl = ttl
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_path(self, path: str) -> Path:
        key = hashlib.sha256(path.encode()).hexdigest()[:24]
        return self.cache_dir / f"{key}.json"  # type: ignore[union-attr]

    def _call(self, path: str) -> dict:
        """Read from cache while it is fresh, so API quota is not burned on reruns."""
        if self.cache_dir:
            p = self._cache_path(path)
            if p.exists() and (time.time() - p.stat().st_mtime) < self.ttl:
                return json.loads(p.read_text())
        data = _get(f"{self.base}{path}")
        if self.cache_dir:
            p = self._cache_path(path)
            p.write_text(json.dumps(data))
            (p.with_suffix(".path")).write_text(path)
        time.sleep(self.pause)
        return data

    def solana_markets(self, pages: int = 5, per_page: int = 100, order: str = "market_cap_desc") -> list[dict]:
        """Solana-category coins in market cap descending order; band filtering is local."""
        out: list[dict] = []
        for page in range(1, pages + 1):
            rows = self._call(
                "/coins/markets?vs_currency=usd&category=solana-ecosystem"
                f"&order={order}&per_page={per_page}&page={page}&price_change_percentage=24h,7d"
            )
            if not rows:
                break
            out.extend(rows)
        return out

    def coin(self, coin_id: str) -> dict:
        return self._call(f"/coins/{coin_id}?localization=false&tickers=false&market_data=true"
                          "&community_data=true&developer_data=false&sparkline=false")

    def global_data(self) -> dict:
        return self._call("/global")


class Solana:
    def __init__(self, rpc: str, pause: float = 1.2):
        self.rpc = rpc
        self.pause = pause

    def _rpc(self, method: str, params: list, retries: int = 3) -> dict:
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        last = None
        for attempt in range(retries):
            req = urllib.request.Request(self.rpc, data=body,
                                         headers={"Content-Type": "application/json", "User-Agent": UA})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    payload = json.loads(r.read().decode())
                time.sleep(self.pause)
                if "error" in payload:
                    raise ApiError(str(payload["error"])[:160])
                return payload.get("result") or {}
            except urllib.error.HTTPError as e:
                last = e
                if e.code in (429, 500, 502, 503):
                    time.sleep(3 * (attempt + 1))
                    continue
                raise ApiError(f"RPC HTTP {e.code}") from e
            except (urllib.error.URLError, TimeoutError) as e:
                last = e
                time.sleep(2 * (attempt + 1))
        raise ApiError(f"RPC gagal {method}: {last}")

    def mint_info(self, mint: str) -> dict:
        res = self._rpc("getAccountInfo", [mint, {"encoding": "jsonParsed"}])
        value = (res.get("value") or {})
        parsed = (((value.get("data") or {}).get("parsed") or {}).get("info") or {})
        return {
            "exists": bool(value),
            "mint_authority": parsed.get("mintAuthority"),
            "freeze_authority": parsed.get("freezeAuthority"),
            "supply": parsed.get("supply"),
            "decimals": parsed.get("decimals"),
            "owner_program": value.get("owner"),
        }

    def top_holders(self, mint: str) -> dict:
        res = self._rpc("getTokenLargestAccounts", [mint])
        accounts = res.get("value") or []
        amounts = []
        for a in accounts:
            try:
                amounts.append(float(a.get("uiAmountString") or a.get("uiAmount") or 0))
            except (TypeError, ValueError):
                amounts.append(0.0)
        total = sum(amounts)
        return {
            "accounts": len(accounts),
            "top10_share": (sum(amounts[:10]) / total) if total else None,
            "top1_share": (amounts[0] / total) if total and amounts else None,
        }
