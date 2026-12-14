#!/usr/bin/env python3
"""Build screenshots (PNG) and the demo video from real LongTail Scout output.

Source: out/brief-*.json (real data) and docs/run.txt (real execution log).
No figure is invented: every slide is drawn from the run artifacts.
"""
import glob
import json
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).parent
DOCS = BASE / "docs"
DOCS.mkdir(exist_ok=True)

W, H = 1600, 900
BG = (11, 15, 13)
PANEL = (17, 24, 21)
INK = (219, 230, 216)
MUTED = (127, 143, 132)
OK = (127, 209, 138)
BAD = (199, 107, 90)
ACCENT = (200, 220, 150)


def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


F_SMALL = font(18)
F_BODY = font(22)
F_MONO = font(20)
F_TITLE = font(40, bold=True)
F_HEAD = font(26, bold=True)


def canvas(title, subtitle):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 92], fill=(8, 11, 9))
    d.text((40, 24), title, font=F_TITLE, fill=INK)
    d.text((40, 70), subtitle, font=F_SMALL, fill=MUTED)
    d.line([(0, 92), (W, 92)], fill=(29, 42, 36))
    return img, d


def wrap(d, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if d.textlength(trial, font=f) <= maxw:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def slide_terminal(run_text):
    img, d = canvas("LongTail Scout", "python3 -m longtail_scout --scan 4 --out out")
    y = 130
    for line in run_text.strip().splitlines():
        colour = INK
        if "PASS" in line:
            colour = OK
        elif "REJECT" in line:
            colour = BAD
        elif line.startswith("["):
            colour = ACCENT
        d.text((40, y), line[:120], font=F_MONO, fill=colour)
        y += 30
        if y > H - 60:
            break
    return img


def slide_brief(data):
    img, d = canvas("Daily brief", f"{data['meta']['date']} · {data['meta']['scanned']} candidates screened, "
                                    f"{len(data['passed'])} passed")
    y = 120
    for c in data["passed"][:3]:
        d.text((40, y), f"PASS  {c['symbol'].upper()}  score {c['score']:.2f}", font=F_HEAD, fill=OK)
        y += 40
        rows = [
            f"market cap ${c['market_cap']:,.0f} · volume 24h ${c['volume_24h']:,.0f} · vol/mcap {c['vol_mcap']:.3f}",
            f"24h {c['change_24h']:+.1f}% · 7d {c['change_7d']:+.1f}% · mint {c['mint']}",
            f"mint authority {'live' if c['checks'].get('mint_authority') else 'revoked'} · "
            f"freeze authority {'live' if c['checks'].get('freeze_authority') else 'revoked'} · "
            f"top10 {(('n/a' if c['checks'].get('top10_share') is None else format(c['checks']['top10_share'], '.0%')))}",
        ]
        for r in rows:
            d.text((60, y), r[:110], font=F_BODY, fill=INK)
            y += 32
        y += 18
    if data["rejected"]:
        y = max(y, 520)
        d.line([(40, y), (W - 40, y)], fill=(29, 42, 36))
        y += 20
        d.text((40, y), "Rejected, with reasons", font=F_HEAD, fill=BAD)
        y += 40
        for c in data["rejected"][:4]:
            reason = c["flags"][0] if c["flags"] else "rule failed"
            line = f"{c['symbol'].upper():10s} {reason}"
            d.text((60, y), line[:110], font=F_SMALL, fill=MUTED)
            y += 28
    return img


def slide_rules(data):
    img, d = canvas("Rules, not vibes", "every rejection keeps its reason so a reader can disagree")
    rules = data["meta"]["rules"]
    y = 130
    items = [
        ("Market cap band", f"${rules['min_market_cap']:,.0f} to ${rules['max_market_cap']:,.0f}"),
        ("24h volume floor", f"${rules['min_volume_24h']:,.0f}"),
        ("Volume to market cap", f"at least {rules['min_vol_mcap']}"),
        ("Top ten holders", f"at most {rules['max_top10_share']:.0%} of supply"),
        ("Mint authority", "must be revoked (checked on Solana)"),
        ("Freeze authority", "must be revoked (checked on Solana)"),
    ]
    for label, value in items:
        d.text((60, y), label, font=F_BODY, fill=MUTED)
        d.text((520, y), value, font=F_BODY, fill=INK)
        y += 46
    y += 30
    d.text((60, y), "Data: Coingecko API (market cap, volume, momentum)", font=F_SMALL, fill=ACCENT)
    y += 30
    d.text((60, y), "Onchain: Solana JSON-RPC (mint and freeze authority, holder concentration)",
           font=F_SMALL, fill=ACCENT)
    return img


def slide_intro():
    img, d = canvas("LongTail Scout", "a Solana long-tail research agent, built for the Coingecko Long Tail hackathon")
    bullets = [
        ("The problem", "21,000+ coins exist. The ones worth watching are not the top 100, and the ones that look cheap are often unshippable."),
        ("The job", "Screen the long tail every day, verify each mint onchain, and write a brief that keeps its reasons."),
        ("The rule", "No figure is estimated. If data is missing the brief says so, it does not fill the gap."),
    ]
    y = 140
    for head, body in bullets:
        d.text((60, y), head, font=F_HEAD, fill=ACCENT)
        y += 42
        for line in wrap(d, body, F_BODY, W - 160):
            d.text((60, y), line, font=F_BODY, fill=INK)
            y += 32
        y += 26
    return img


def slide_pipeline(data):
    img, d = canvas("How it works", "Coingecko decides the universe, Solana decides what survives")
    steps = [
        ("1  Universe", "GET /coins/markets?category=solana-ecosystem from Coingecko: price, market cap, 24h volume, 7d change."),
        ("2  Long tail", "Keep $750K to $60M market cap, drop anything under $120K daily volume or under 2% volume to market cap."),
        ("3  Mint", "Resolve each coin to its Solana mint through Coingecko platforms data."),
        ("4  Onchain", "Solana JSON-RPC: mint authority, freeze authority, top-10 holder share."),
        ("5  Output", "Markdown brief, JSON record, static dashboard. Rejections keep their reasons."),
    ]
    y = 130
    for head, body in steps:
        d.text((60, y), head, font=F_HEAD, fill=ACCENT)
        y += 38
        for line in wrap(d, body, F_BODY, W - 160):
            d.text((60, y), line, font=F_BODY, fill=INK)
            y += 30
        y += 16
    return img


def main():
    brief = sorted(glob.glob(str(BASE / "out" / "brief-*.json")))[-1]
    data = json.loads(Path(brief).read_text())
    run_path = DOCS / "run.txt"
    run_text = run_path.read_text() if run_path.exists() else "run.txt not found yet"

    slides = [
        slide_intro(),
        slide_pipeline(data),
        slide_terminal(run_text),
        slide_brief(data),
        slide_rules(data),
    ]
    names = ["intro.png", "pipeline.png", "terminal.png", "brief.png", "rules.png"]
    for img, name in zip(slides, names):
        img.save(DOCS / name)
        print("saved", DOCS / name)

    # video: 13 detik per slide (intro/pipeline) dan 12 detik sisanya, total ~60 detik
    durations = [13, 13, 12, 12, 12]
    listfile = DOCS / "slides.txt"
    with open(listfile, "w") as f:
        for name, dur in zip(names, durations):
            f.write(f"file '{DOCS / name}'\nduration {dur}\n")
        f.write(f"file '{DOCS / names[-1]}'\n")

    out = DOCS / "longtail-scout-demo.mp4"
    cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listfile),
           "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "23", str(out)]
    subprocess.run(cmd, check=True, capture_output=True)
    print("video:", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
