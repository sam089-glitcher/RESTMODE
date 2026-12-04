"""Generate warm espresso-copper Pillow icons, hero banner artwork, and badge assets."""

from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw


def _create_app_logo(size: int = 256) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    pad = int(size * 0.05)
    radius = int(size * 0.24)
    d.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=radius,
        fill=(25, 16, 11, 255),
        outline=(196, 131, 87, 255),
        width=max(2, size // 28),
    )

    # Warm crescent moon + copper core spark
    cx, cy = size * 0.5, size * 0.5
    r_out = size * 0.28
    moon_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    md = ImageDraw.Draw(moon_layer)
    md.ellipse([cx - r_out, cy - r_out, cx + r_out, cy + r_out], fill=(223, 199, 180, 255))
    cut_r = r_out * 0.82
    md.ellipse(
        [cx + r_out * 0.36 - cut_r, cy - r_out * 0.25 - cut_r, cx + r_out * 0.36 + cut_r, cy - r_out * 0.25 + cut_r],
        fill=(0, 0, 0, 0),
    )
    img = Image.alpha_composite(img, moon_layer)

    sd = ImageDraw.Draw(img)
    sr = max(4, int(size * 0.07))
    sx, sy = size * 0.66, size * 0.34
    sd.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(196, 131, 87, 255))
    return img


def _create_hero_banner_art(w: int = 280, h: int = 220) -> Image.Image:
    """Create sleek atmospheric copper-amber geometric guardian illustration for the hero banner."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    cx, cy = w * 0.54, h * 0.52
    # Warm radial copper glow layers
    for rad, alpha in ((98, 22), (76, 38), (56, 58), (38, 82)):
        d.ellipse(
            [cx - rad, cy - rad, cx + rad, cy + rad],
            fill=(196, 131, 87, alpha),
        )

    # Stylized armored/hooded crescent crest + glowing amber visor lines
    outer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(outer)
    od.ellipse([cx - 64, cy - 64, cx + 64, cy + 64], fill=(49, 33, 23, 245), outline=(196, 131, 87, 190), width=3)
    od.arc([cx - 78, cy - 78, cx + 78, cy + 78], start=200, end=20, fill=(223, 199, 180, 175), width=3)
    od.arc([cx - 50, cy - 50, cx + 50, cy + 50], start=35, end=230, fill=(196, 131, 87, 220), width=4)
    img = Image.alpha_composite(img, outer)

    d = ImageDraw.Draw(img)
    # Glowing crescent inside emblem
    moon = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    md = ImageDraw.Draw(moon)
    md.ellipse([cx - 30, cy - 30, cx + 30, cy + 30], fill=(230, 180, 134, 240))
    md.ellipse([cx - 10, cy - 38, cx + 44, cy + 16], fill=(0, 0, 0, 0))
    img = Image.alpha_composite(img, moon)

    # Accent orbital sparks
    d = ImageDraw.Draw(img)
    for sx, sy, sr, col in (
        (cx - 54, cy - 36, 4, (245, 236, 228, 230)),
        (cx + 58, cy + 28, 5, (196, 131, 87, 245)),
        (cx + 38, cy - 54, 3, (223, 199, 180, 210)),
    ):
        d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=col)

    return img


def _create_badge_icon(kind: str, size: int = 96, unlocked: bool = True) -> Image.Image:
    """Render warm copper & ivory circular achievement badge icons."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    bg = (49, 33, 23, 255) if unlocked else (28, 18, 13, 255)
    ring = (196, 131, 87, 255) if unlocked else (62, 43, 31, 255)
    fg = (245, 236, 228, 255) if unlocked else (112, 92, 78, 255)
    accent = (196, 131, 87, 255) if unlocked else (84, 64, 52, 255)

    m = 5
    d.ellipse([m, m, size - m, size - m], fill=bg, outline=ring, width=3)

    cx, cy = size / 2.0, size / 2.0
    r = size * 0.22
    if kind in ("badge_first_rest", "badge_night_owl"):
        layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fg)
        ld.ellipse([cx - r * 0.22, cy - r * 1.1, cx + r * 1.25, cy + r * 0.45], fill=(0, 0, 0, 0))
        img = Image.alpha_composite(img, layer)
    elif kind in ("badge_streak", "badge_early_bird"):
        d.ellipse([cx - r * 0.62, cy - r * 0.62, cx + r * 0.62, cy + r * 0.62], fill=accent)
        for i in range(8):
            ang = math.radians(i * 45)
            d.line(
                [
                    (cx + math.cos(ang) * r * 0.88, cy + math.sin(ang) * r * 0.88),
                    (cx + math.cos(ang) * r * 1.25, cy + math.sin(ang) * r * 1.25),
                ],
                fill=fg,
                width=3,
            )
    elif kind in ("badge_discipline", "badge_elite"):
        d.polygon(
            [
                (cx - r, cy - r * 0.8),
                (cx + r, cy - r * 0.8),
                (cx + r, cy + r * 0.1),
                (cx, cy + r * 1.1),
                (cx - r, cy + r * 0.1),
            ],
            outline=fg,
            width=4,
        )
        d.line([(cx - r * 0.4, cy), (cx - r * 0.05, cy + r * 0.35), (cx + r * 0.45, cy - r * 0.3)], fill=accent, width=4)
    else:
        pts = []
        for i in range(10):
            ang = math.radians(i * 36 - 90)
            rad = r * 1.15 if i % 2 == 0 else r * 0.5
            pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
        d.polygon(pts, fill=fg)

    return img


def ensure_assets(icons_dir: Path | str) -> Path:
    """Create app ICO, PNG logo, hero banner art, and badge PNGs."""
    out = Path(icons_dir)
    out.mkdir(parents=True, exist_ok=True)

    logo = _create_app_logo(256)
    logo.save(out / "restmode_logo.png")
    logo.save(out / "restmode.ico", format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (32, 32), (16, 16)])
    _create_hero_banner_art(280, 220).save(out / "hero_banner_art.png")

    for code in (
        "badge_first_rest",
        "badge_streak",
        "badge_discipline",
        "badge_elite",
        "badge_early_bird",
        "badge_night_owl",
        "badge_weekly",
        "badge_master",
    ):
        _create_badge_icon(code, 96, unlocked=True).save(out / f"{code}.png")
        _create_badge_icon(code, 96, unlocked=False).save(out / f"{code}_locked.png")

    return out


if __name__ == "__main__":
    ensure_assets(Path(__file__).resolve().parent / "icons")
