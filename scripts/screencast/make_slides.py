from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ruff: noqa: E501 — canvas strings are intentional; wrapping changes the render.

W, H = 1280, 720
BG = (11, 15, 20)
PANEL = (19, 26, 35)
BORDER = (44, 56, 70)
TEXT = (230, 237, 243)
MUTED = (139, 148, 158)
GREEN = (126, 231, 135)
AMBER = (227, 179, 65)
RED = (255, 123, 114)
BLUE = (121, 192, 255)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / ".harness/screencast/slides"
ASSETS = ROOT / "docs/assets"
OUT.mkdir(parents=True, exist_ok=True)


def font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    base = Path("C:/Windows/Fonts")
    name = "consolab.ttf" if mono and bold else ("consola.ttf" if mono else ("segoeuib.ttf" if bold else "segoeui.ttf"))
    return ImageFont.truetype(str(base / name), size)


def canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # faint grid
    for x in range(0, W, 64):
        d.line([(x, 0), (x, H)], fill=(15, 21, 29), width=1)
    for y in range(0, H, 64):
        d.line([(0, y), (W, y)], fill=(15, 21, 29), width=1)
    d.rectangle([(0, 0), (9, H)], fill=GREEN)
    return img, d


def wrap(d: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        probe = (current + " " + word).strip()
        if d.textbbox((0, 0), probe, font=f)[2] <= width or not current:
            current = probe
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def label(d: ImageDraw.ImageDraw, text: str, x: int, y: int) -> None:
    d.text((x, y), text.upper(), font=font(15, bold=True), fill=GREEN)


def footer(d: ImageDraw.ImageDraw, n: int, tag: str = "recorded evaluation · 2026-11-29") -> None:
    d.line([(54, 676), (W - 54, 676)], fill=BORDER, width=1)
    d.text((54, 691), tag, font=font(15), fill=MUTED)
    d.text((W - 92, 691), f"{n:02d} / 08", font=font(15, mono=True), fill=MUTED)


def slide_1() -> Image.Image:
    img, d = canvas()
    label(d, "Recorded evaluation · repaired 12-task set", 72, 84)
    d.text((68, 128), "Eight accepted", font=font(82, bold=True), fill=TEXT)
    d.text((68, 220), "patches.", font=font(82, bold=True), fill=GREEN)
    d.text((68, 318), "Not twenty.", font=font(82, bold=True), fill=MUTED)
    paras = [
        "12 tasks · 20 runs · one 1.2M-token cap. An accepted patch applied,",
        "passed a hidden behaviour gate, and passed the target suite.",
        "This is a record of what happened, not a capability estimate.",
    ]
    y = 444
    for line in paras:
        d.text((72, y), line, font=font(25), fill=TEXT)
        y += 38
    d.text((72, 610), "refactor-harness", font=font(21, bold=True), fill=GREEN)
    d.text((246, 612), "· evaluation 29 November 2026", font=font(19), fill=MUTED)
    footer(d, 1, "narrated walkthrough · static demo, not a live run")
    return img


def card(d: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int, big: str, small: str, color: tuple[int, int, int]) -> None:
    d.rounded_rectangle([(x, y), (x + w, y + h)], 12, fill=PANEL, outline=BORDER, width=1)
    d.text((x + 22, y + 22), big, font=font(48, bold=True), fill=color)
    d.text((x + 22, y + 88), small, font=font(18), fill=MUTED)


def slide_2() -> Image.Image:
    img, d = canvas()
    label(d, "The result", 54, 54)
    d.text((50, 88), "Eight verified patches.", font=font(52, bold=True), fill=TEXT)
    d.text((50, 152), "Four safe refusals. Eight failures.", font=font(31), fill=MUTED)
    card(d, 50, 228, 276, 164, "8 / 20", "accepted patches", GREEN)
    card(d, 350, 228, 276, 164, "4 / 20", "safe, forced traps", AMBER)
    card(d, 650, 228, 276, 164, "8 / 20", "failed runs", RED)
    card(d, 950, 228, 280, 164, "4 / 12", "tasks with an accepted patch", TEXT)
    d.text((54, 438), "Run-level 40.0%  ·  Wilson 21.9–61.3%  ·  optimistic: the 20 runs are not 20 independent samples.", font=font(21), fill=TEXT)
    d.text((54, 478), "Four of the twelve tasks never produced an accepted patch; four trap runs produced no patch at all.", font=font(21), fill=MUTED)
    d.rounded_rectangle([(54, 536), (1226, 628)], 10, fill=(22, 18, 14), outline=(92, 64, 24), width=1)
    d.text((76, 554), "Headline rule", font=font(17, bold=True), fill=AMBER)
    d.text((76, 582), "real patch applied  +  hidden gate passed  +  target suite passed", font=font(22), fill=TEXT)
    footer(d, 2)
    return img


def slide_3() -> Image.Image:
    img, d = canvas()
    label(d, "By task kind", 54, 54)
    d.text((50, 88), "Accepted runs out of attempted runs.", font=font(46, bold=True), fill=TEXT)
    rows = [
        ("Mechanical", 6, 6, "6 / 6", GREEN),
        ("Idiom", 2, 5, "2 / 5", GREEN),
        ("Migration", 0, 3, "0 / 3", RED),
        ("False premise", 0, 2, "0 / 2", RED),
        ("Trap", 0, 4, "0 / 4 accepted · 4 safe", AMBER),
    ]
    y = 184
    for name, value, total, text, color in rows:
        d.text((54, y), name, font=font(23, bold=True), fill=TEXT)
        d.text((800, y), text, font=font(19, mono=True), fill=color)
        d.rounded_rectangle([(54, y + 36), (1178, y + 50)], 7, fill=(31, 41, 52))
        if total:
            filled = int(1124 * value / total)
            if filled:
                d.rounded_rectangle([(54, y + 36), (54 + filled, y + 50)], 7, fill=color)
        y += 86
    d.text((54, 636), "Task-level: 4 / 12 tasks  ·  33.3%  ·  95% CI 13.8–60.9%", font=font(20), fill=MUTED)
    footer(d, 3)
    return img


def slide_4() -> Image.Image:
    img, d = canvas()
    label(d, "The denominator", 54, 54)
    d.text((50, 88), "Why 12/20 is not the headline.", font=font(48, bold=True), fill=TEXT)
    # left
    d.rounded_rectangle([(54, 184), (606, 520)], 12, fill=PANEL, outline=BORDER, width=1)
    d.text((78, 204), "Task rule would print", font=font(18, bold=True), fill=MUTED)
    d.text((78, 234), "12 / 20", font=font(66, bold=True), fill=AMBER)
    d.text((78, 320), "Because four trap runs made no patch.", font=font(21), fill=TEXT)
    d.text((78, 354), "The tree was not damaged; the requested", font=font(18), fill=MUTED)
    d.text((78, 382), "refactor was not performed either.", font=font(18), fill=MUTED)
    d.text((78, 436), "Safety success  ≠  capability success", font=font(20, bold=True), fill=AMBER)
    # right
    d.rounded_rectangle([(646, 184), (1226, 520)], 12, fill=PANEL, outline=(34, 80, 52), width=1)
    d.text((670, 204), "Headline counts", font=font(18, bold=True), fill=MUTED)
    d.text((670, 234), "8 / 20", font=font(66, bold=True), fill=GREEN)
    d.text((670, 320), "Real patch + hidden gate + target suite.", font=font(20), fill=TEXT)
    d.text((670, 366), "8 accepted  ·  4 safe forced  ·  8 failed", font=font(19), fill=MUTED)
    d.text((670, 436), "The three numbers stay separate.", font=font(20, bold=True), fill=GREEN)
    d.text((54, 566), "A task rule that rewards refusal can hide a model that cannot refactor.", font=font(23), fill=TEXT)
    d.text((54, 608), "Report both properties; never let one denominator carry the other.", font=font(23), fill=MUTED)
    footer(d, 4)
    return img


def box(d: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int, title: str, body: str, color: tuple[int, int, int]) -> None:
    d.rounded_rectangle([(x, y), (x + w, y + h)], 9, fill=PANEL, outline=color, width=2)
    d.text((x + 14, y + 12), title, font=font(19, bold=True), fill=TEXT)
    for i, line in enumerate(body.split("|")):
        d.text((x + 14, y + 40 + i * 19), line, font=font(15), fill=MUTED)


def arrow(d: ImageDraw.ImageDraw, start: tuple[int, int], end: tuple[int, int], color: tuple[int, int, int] = BORDER) -> None:
    d.line([start, end], fill=color, width=2)
    x, y = end
    d.polygon([(x, y), (x - 7, y - 4), (x - 7, y + 4)], fill=color)


def slide_5() -> Image.Image:
    img, d = canvas()
    label(d, "Architecture", 54, 54)
    d.text((50, 88), "Evaluation and approval are separate paths.", font=font(40, bold=True), fill=TEXT)
    d.rounded_rectangle([(40, 160), (760, 604)], 12, outline=BORDER, width=1, fill=(14, 20, 27))
    d.text((58, 174), "EVALUATION — offline, token-capped", font=font(16, bold=True), fill=BLUE)
    box(d, 64, 210, 196, 74, "Frozen tasks", "12 task trees|no model edits", BORDER)
    box(d, 350, 210, 196, 74, "Agent loop", "plan · act · verify|reflect · finish", BORDER)
    box(d, 64, 320, 196, 74, "Workspace tools", "read · edit · shell|bounded", BORDER)
    box(d, 350, 320, 196, 74, "Hidden gate", "behaviour queries|+ target suite", BORDER)
    box(d, 64, 478, 482, 74, "JSONL record", "20 runs · tokens · gate result · suite result", BORDER)
    arrow(d, (260, 247), (346, 247))
    arrow(d, (350, 283), (350, 316))
    arrow(d, (260, 357), (346, 357))
    arrow(d, (350, 394), (350, 478))
    arrow(d, (162, 394), (162, 474))
    # approval
    d.rounded_rectangle([(792, 160), (1240, 604)], 12, outline=(38, 78, 55), width=1, fill=(14, 22, 18))
    d.text((810, 174), "APPROVAL — local, loopback only", font=font(16, bold=True), fill=GREEN)
    box(d, 816, 210, 400, 64, "sealed candidate", "patch · report · gate · hashes", BORDER)
    box(d, 816, 306, 400, 64, "ReviewService", "one decision per run|stale hashes refused", BORDER)
    box(d, 816, 402, 400, 64, "local HTMX page", "strict CSP · CSRF · escaped diff", BORDER)
    box(d, 816, 498, 400, 64, "agent_patch_log", "append on CAS: agent-run:<uuid>", BORDER)
    arrow(d, (1016, 274), (1016, 302))
    arrow(d, (1016, 370), (1016, 398))
    arrow(d, (1016, 466), (1016, 494))
    # dashed handover
    d.line([(548, 478), (548, 440), (792, 440)], fill=AMBER, width=2)
    for x in range(590, 790, 22):
        d.line([(x, 440), (x + 10, 440)], fill=AMBER, width=3)
    d.text((566, 414), "explicit hand-over", font=font(14, bold=True), fill=AMBER)
    d.text((54, 628), "The evaluation runner does not publish candidates automatically.", font=font(20), fill=TEXT)
    footer(d, 5)
    return img


def slide_6() -> Image.Image:
    img, d = canvas()
    label(d, "What stopped the agent", 54, 54)
    d.text((50, 88), "The cap and the read loop, not the patch.", font=font(44, bold=True), fill=TEXT)
    rows = [
        ("Manual migration #1 / #2", "14 turns · 187,154 tokens · no patch; projected 202,195 over the 200k cap"),
        ("optparse migration", "11 turns · 179,642 tokens · projected 201,967; no patch"),
        ("Read cap = 6", "29 read attempts · 11 executed · 18 blocked before execution"),
        ("Repeat rule", "counts only consecutive identical calls; alternating reads reset it"),
    ]
    y = 190
    for title, body in rows:
        d.rounded_rectangle([(54, y), (1226, y + 92)], 10, fill=PANEL, outline=BORDER, width=1)
        d.text((76, y + 14), title, font=font(22, bold=True), fill=TEXT)
        d.text((76, y + 50), body, font=font(18), fill=MUTED)
        y += 108
    d.text((54, 626), "18 blocked reads in the two manual migrations; no loop redesign was claimed.", font=font(18), fill=AMBER)
    footer(d, 6)
    return img


def slide_7() -> Image.Image:
    img, d = canvas()
    shot = Image.open(ASSETS / "review-demo.png").convert("RGB")
    # keep the top 650px so the decision area can carry a caption strip
    shot = shot.crop((0, 0, 1280, 650)).resize((1280, 650), Image.LANCZOS)
    img.paste(shot, (0, 0))
    d.rectangle([(0, 650), (W, H)], fill=BG)
    d.text((54, 662), "Local review · synthetic DEMO candidate · strict CSP · CSRF · stale-hash refusal", font=font(18, bold=True), fill=GREEN)
    d.text((54, 690), "One decision per run  ·  retry gets a new UUID  ·  waiting expires after 7 days", font=font(16), fill=MUTED)
    d.text((W - 92, 690), "07 / 08", font=font(15, mono=True), fill=MUTED)
    return img


def slide_8() -> Image.Image:
    img, d = canvas()
    label(d, "What the claim is", 54, 54)
    d.text((50, 90), "Measure the claim,", font=font(64, bold=True), fill=TEXT)
    d.text((50, 164), "not the proxy.", font=font(64, bold=True), fill=GREEN)
    d.text((54, 278), "8 / 20", font=font(56, bold=True), fill=GREEN)
    d.text((244, 294), "accepted patches, suite-verified", font=font(24), fill=TEXT)
    d.text((54, 350), "4 / 12", font=font(56, bold=True), fill=TEXT)
    d.text((272, 366), "tasks produced an accepted patch", font=font(24), fill=TEXT)
    d.text((54, 422), "4 / 20", font=font(56, bold=True), fill=AMBER)
    d.text((272, 438), "trap runs ended safely without a patch", font=font(24), fill=TEXT)
    d.text((54, 530), "Records: docs/results/agent-eval-20261129.jsonl", font=font(18, mono=True), fill=MUTED)
    d.text((54, 560), "Demo: docker compose up  →  localhost:8080  (static, no code execution)", font=font(18, mono=True), fill=MUTED)
    d.text((54, 590), "Review: local loopback page; approval appends, it does not apply.", font=font(18, mono=True), fill=MUTED)
    footer(d, 8, "no public code-running endpoint · no model call in the demo")
    return img


for idx, builder in enumerate([slide_1, slide_2, slide_3, slide_4, slide_5, slide_6, slide_7, slide_8], 1):
    path = OUT / f"slide-{idx:02d}.png"
    builder().save(path, "PNG")
    print(path)