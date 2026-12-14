"""Render a branded 1200x900 post image for a calendar day.

If images/custom/day-XX.(jpg|png) exists, that image is used instead
(put your own AI-generated or real photo there).
Usage: python scripts/make_image.py <day> [out_path]
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CONFIG, ROOT, post_for_day  # noqa: E402

W, H = 1200, 900
NAVY = (15, 42, 68)
BLUE = (11, 95, 165)
GREEN = (43, 168, 74)
MUTED = (78, 98, 120)
BG = (247, 250, 252)
PILLAR_COLOURS = {"AI": GREEN, "ERP": BLUE, "Digital": (0, 137, 150)}
FONTS = ROOT / "assets" / "fonts"
LOGO = ROOT / "assets" / "ablix-logo.png"
FOUNDER = ROOT / "assets" / "founder.jpg"
TAGLINE = "Automate Your Business. Control Your Numbers. Grow Faster."


def font(weight, size):
    return ImageFont.truetype(str(FONTS / f"Inter-{weight}.otf"), size)


def wrap(draw, text, fnt, max_w):
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=fnt) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines


def gradient(w, h, c1, c2):
    g = Image.new("RGB", (w, 1))
    for x in range(w):
        t = x / max(w - 1, 1)
        g.putpixel((x, 0), tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3)))
    return g.resize((w, h))


def custom_image(day):
    for ext in ("jpg", "jpeg", "png"):
        p = ROOT / "images" / "custom" / f"day-{day:02d}.{ext}"
        if p.exists():
            return p
    return None


def render(day: int, out: Path) -> Path:
    post = post_for_day(day)
    custom = custom_image(day)
    if custom:
        Image.open(custom).convert("RGB").save(out, "JPEG", quality=92)
        return out

    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    pad = 72

    # soft decorative circles (top-right)
    deco = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    dd.ellipse((W - 330, -200, W + 170, 300), fill=GREEN + (28,))
    dd.ellipse((W - 200, 40, W + 220, 460), fill=BLUE + (24,))
    img.paste(deco, (0, 0), deco)

    # header: logo or wordmark
    if LOGO.exists():
        logo = Image.open(LOGO).convert("RGBA")
        lh = 110
        logo = logo.resize((int(logo.width * lh / logo.height), lh), Image.LANCZOS)
        img.paste(logo, (pad, 48), logo)
    else:
        d.text((pad, 62), "ABLIX", font=font("Bold", 44), fill=BLUE)
        x = pad + d.textlength("ABLIX ", font=font("Bold", 44))
        d.text((x, 62), "CONSULTING", font=font("Bold", 44), fill=GREEN)
        d.text((pad, 116), "AI & ERP Business Architect", font=font("Medium", 22), fill=MUTED)

    # founder badge (top-right): round photo + name
    if FOUNDER.exists() and CONFIG.get("founder_name"):
        size = 124
        photo = Image.open(FOUNDER).convert("RGB").resize((size, size), Image.LANCZOS)
        mask = Image.new("L", (size * 4, size * 4), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
        mask = mask.resize((size, size), Image.LANCZOS)
        cx, cy = W - pad - size // 2, 46 + size // 2
        ring = 7
        ring_img = gradient(size + 2 * ring, size + 2 * ring, BLUE, GREEN)
        ring_mask = Image.new("L", (ring_img.width * 4,) * 2, 0)
        ImageDraw.Draw(ring_mask).ellipse((0, 0, ring_img.width * 4 - 1, ring_img.width * 4 - 1), fill=255)
        ring_mask = ring_mask.resize(ring_img.size, Image.LANCZOS)
        img.paste(ring_img, (cx - size // 2 - ring, cy - size // 2 - ring), ring_mask)
        d.ellipse((cx - size // 2 - 3, cy - size // 2 - 3, cx + size // 2 + 3, cy + size // 2 + 3), fill="white")
        img.paste(photo, (cx - size // 2, cy - size // 2), mask)
        nf, tf = font("Bold", 28), font("Medium", 19)
        name, title = CONFIG["founder_name"], CONFIG.get("founder_title", "")
        right = cx - size // 2 - ring - 18
        d.text((right - d.textlength(name, font=nf), cy - 30), name, font=nf, fill=NAVY)
        d.text((right - d.textlength(title, font=tf), cy + 6), title, font=tf, fill=MUTED)

    # pillar pill
    key = next((k for k in PILLAR_COLOURS if post["pillar"].startswith(k)), None)
    pc = PILLAR_COLOURS.get(key, NAVY)
    pf = font("SemiBold", 24)
    label = post["pillar"].upper()
    tw = d.textlength(label, font=pf)
    y_pill = 200
    d.rounded_rectangle((pad, y_pill, pad + tw + 44, y_pill + 48), radius=24, fill=pc)
    d.text((pad + 22, y_pill + 10), label, font=pf, fill="white")

    # headline: largest size that fits in 4 lines
    max_w = W - 2 * pad - 40
    for size in range(78, 40, -2):
        hf = font("Bold", size)
        lines = wrap(d, post["headline"], hf, max_w)
        if len(lines) <= 4:
            break
    y = y_pill + 84
    d.rectangle((pad, y + 6, pad + 8, y + len(lines) * int(size * 1.18) - 10), fill=GREEN)
    for line in lines:
        d.text((pad + 32, y), line, font=hf, fill=NAVY)
        y += int(size * 1.18)

    # subline
    sf = font("Medium", 34)
    y += 18
    for line in wrap(d, post["subline"], sf, max_w):
        d.text((pad + 32, y), line, font=sf, fill=MUTED)
        y += 46

    # tagline
    d.text((pad, H - 215), TAGLINE, font=font("Medium", 24), fill=BLUE)

    # bottom CTA band: CTA on the left, phone/WhatsApp + website on the right
    band_h = 150
    top = H - band_h
    img.paste(gradient(W, band_h, BLUE, GREEN), (0, top))
    phone = CONFIG.get("contact_phone", "")
    rf = font("SemiBold", 28)
    right_lines = ([f"Call / WhatsApp: {phone}"] if phone else []) + ["ablixconsulting.com"]
    right_w = max(d.textlength(t, font=rf) for t in right_lines)
    ry = top + (band_h - 40 * len(right_lines)) // 2 + 2
    for t in right_lines:
        d.text((W - pad - d.textlength(t, font=rf), ry), t, font=rf, fill="white")
        ry += 40
    cta = "→  " + post["cta_label"]
    max_cta = W - 2 * pad - right_w - 40
    for cs in range(40, 22, -2):
        cf = font("Bold", cs)
        if d.textlength(cta, font=cf) <= max_cta:
            break
    lines = wrap(d, cta, cf, max_cta)
    cy = top + (band_h - int(cs * 1.25) * len(lines)) // 2
    for line in lines:
        d.text((pad, cy), line, font=cf, fill="white")
        cy += int(cs * 1.25)

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "JPEG", quality=92)
    return out


if __name__ == "__main__":
    day = int(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "images" / "generated" / f"day-{day:02d}.jpg"
    print(render(day, out))
