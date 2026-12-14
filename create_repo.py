#!/usr/bin/env python3
"""Verifikasi token GitHub dan buat repo publik (token tidak pernah dicetak)."""
import json
import urllib.error
import urllib.request

TOK = open("/home/hermes/.hermes/secrets/github_token.txt").read().strip()
H = {"Authorization": f"Bearer {TOK}", "Accept": "application/vnd.github+json",
     "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "hermes-agent"}


def call(url, payload=None, method=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=H, method=method or ("POST" if data else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode()[:300]}


st, me = call("https://api.github.com/user")
print("user:", st, me.get("login"), "| scopes:", me.get("plan", {}).get("name"))
if st != 200:
    raise SystemExit("token tidak valid")

st, repo = call("https://api.github.com/user/repos",
                {"name": "longtail-scout",
                 "description": "Long tail Solana research agent: Coingecko data plus onchain mint checks, daily brief and static dashboard.",
                 "private": False, "has_issues": True, "has_wiki": False, "auto_init": False})
print("create repo:", st, repo.get("full_name") or repo.get("error"))
print("clone_url:", repo.get("clone_url"))
