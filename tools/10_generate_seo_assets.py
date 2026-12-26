import io
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import pymupdf

PUBLIC = Path("public")
OG_DIR = PUBLIC / "og"
OG_DIR.mkdir(parents=True, exist_ok=True)

FONT_BOLD = "public/fonts/PlusJakartaSans-Bold.ttf"
FONT_REG = "public/fonts/PlusJakartaSans-Regular.ttf"
LOGO_SVG = Path("public/brand/tekon-logo.svg")


def build_favicon_suite():
    print("1/2 -> Building geometric Tekon 'T' monogram favicon & PWA suite...")

    # Clean, razor-sharp geometric vector monogram SVG (iconic 'T' + Precision Blue & Signal Orange dots/accent)
    favicon_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <rect width="64" height="64" rx="14" fill="#060E1A"/>
  <rect x="2" y="2" width="60" height="60" rx="12" stroke="#1E3A5F" stroke-width="1.5"/>
  <!-- Top precision crossbar with industrial cut angle -->
  <path d="M13 17H51L48 26H13V17Z" fill="#FFFFFF"/>
  <!-- Signal orange tip accent -->
  <path d="M47 17H53L50 26H44L47 17Z" fill="#E23E1D"/>
  <!-- Vertical precision stem -->
  <rect x="26.5" y="26" width="11" height="24" rx="2" fill="#FFFFFF"/>
  <!-- Precision blue calibration accent bar -->
  <rect x="26.5" y="45" width="11" height="5" rx="1.5" fill="#0052FF"/>
</svg>
"""
    (PUBLIC / "favicon.svg").write_text(favicon_svg, encoding="utf-8")

    # Render favicon SVG to high-res RGBA via PyMuPDF
    doc = pymupdf.open(stream=favicon_svg.encode("utf-8"), filetype="svg")
    page = doc[0]
    scale = 512 / page.rect.width
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=True)
    im512 = Image.frombytes("RGBA", [pix.width, pix.height], pix.samples)

    # Save required PNGs & multi-size ICO
    im512.save(PUBLIC / "icon-512.png", "PNG", optimize=True)
    im512.resize((192, 192), Image.Resampling.LANCZOS).save(PUBLIC / "icon-192.png", "PNG", optimize=True)
    im512.resize((180, 180), Image.Resampling.LANCZOS).save(PUBLIC / "apple-touch-icon.png", "PNG", optimize=True)
    im512.resize((32, 32), Image.Resampling.LANCZOS).save(PUBLIC / "favicon-32x32.png", "PNG", optimize=True)
    im512.resize((16, 16), Image.Resampling.LANCZOS).save(PUBLIC / "favicon-16x16.png", "PNG", optimize=True)

    im512.save(
        PUBLIC / "favicon.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48)],
    )

    manifest = """{
  "name": "TEKON Industrial Sensing & Control",
  "short_name": "TEKON",
  "description": "Industrial temperature, pressure, level & process instrumentation engineered under ISO 9001.",
  "start_url": "/",
  "display": "standalone",
  "background_color": "#060E1A",
  "theme_color": "#060E1A",
  "icons": [
    {
      "src": "/icon-192.png",
      "sizes": "192x192",
      "type": "image/png"
    },
    {
      "src": "/icon-512.png",
      "sizes": "512x512",
      "type": "image/png"
    }
  ]
}
"""
    (PUBLIC / "site.webmanifest").write_text(manifest, encoding="utf-8")
    print("   Saved favicon.svg, favicon.ico, favicon-32x32.png, apple-touch-icon.png, icon-192.png, icon-512.png, site.webmanifest")


def render_white_logo_rgba(target_h: int = 44) -> Image.Image:
    svg_bytes = LOGO_SVG.read_bytes()
    doc = pymupdf.open(stream=svg_bytes, filetype="svg")
    p = doc[0]
    scale = (target_h * 2) / p.rect.height
    pix = p.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=True)
    im = Image.frombytes("RGBA", [pix.width, pix.height], pix.samples)
    # Force pure crisp white keeping anti-aliased alpha
    r, g, b, a = im.split()
    white = Image.new("RGBA", im.size, (255, 255, 255, 255))
    white.putalpha(a)
    # Resize cleanly down to target height
    tw = max(1, int(im.width * (target_h / im.height)))
    return white.resize((tw, target_h), Image.Resampling.LANCZOS)


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    lines, cur = [], []
    for w in words:
        trial = " ".join(cur + [w])
        bbox = draw.textbbox((0, 0), trial, font=font)
        if bbox[2] - bbox[0] <= max_w or not cur:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines


def build_og_cards():
    print("2/2 -> Generating 6 executive 1200x630 OG cards (<250KB each)...")
    W, H = 1200, 630

    cards = {
        "en": (
            "Industrial Temperature & Process Sensing",
            "Thermocouples · RTD Pt100 · Transmitters · PID Controllers · Custom R&D",
            "/img/thermocouple-types.png",
            "ISO 9001 · IEC 60584 · IEC 60751",
        ),
        "de": (
            "Industrielle Temperatur- & Prozessmesstechnik",
            "Thermoelemente · RTD Pt100 · Messumformer · PID-Regler · Sonderbau F&E",
            "/img/resistance-thermometer.png",
            "ISO 9001 · IEC 60584 · IEC 60751",
        ),
        "es": (
            "Instrumentación Industrial de Temperatura y Proceso",
            "Termopares · RTD Pt100 · Transmisores · Controladores PID · I+D a Medida",
            "/img/thermocouple-types.png",
            "ISO 9001 · IEC 60584 · IEC 60751",
        ),
        "fr": (
            "Instrumentation Industrielle de Température et Process",
            "Thermocouples · RTD Pt100 · Transmetteurs · Régulateurs PID · R&D Sur-Mesure",
            "/img/temperature-transmitter.png",
            "ISO 9001 · IEC 60584 · IEC 60751",
        ),
        "it": (
            "Strumentazione Industriale di Temperatura e Processo",
            "Termocoppie · RTD Pt100 · Trasmettitori · Regolatori PID · R&S Custom",
            "/img/pid-controller.png",
            "ISO 9001 · IEC 60584 · IEC 60751",
        ),
        "tr": (
            "Endüstriyel Sıcaklık ve Proses Ölçüm Sistemleri",
            "Termokupl · RTD Pt100 · Transmitter · PID Kontrol Cihazları · Özel Ar-Ge",
            "/img/biz-kimiz.png",
            "ISO 9001 · IEC 60584 · IEC 60751",
        ),
    }

    logo = render_white_logo_rgba(target_h=38)
    f_badge = ImageFont.truetype(FONT_BOLD, 17)
    f_title = ImageFont.truetype(FONT_BOLD, 46)
    f_sub = ImageFont.truetype(FONT_REG, 22)
    f_foot = ImageFont.truetype(FONT_BOLD, 20)
    f_foot_s = ImageFont.truetype(FONT_REG, 17)

    for loc, (title, sub, img_rel, badge) in cards.items():
        # Base deep midnight steel-blue gradient
        bg = Image.new("RGB", (W, H), (6, 14, 26))
        draw = ImageDraw.Draw(bg)
        for y in range(H):
            t = y / H
            r = int(6 + t * 8)
            g = int(14 + t * 22)
            b = int(26 + t * 38)
            draw.line([(0, y), (W, y)], fill=(r, g, b))

        # Blend studio visual on the right half smoothly with alpha mask
        vis_path = Path("public") / img_rel.lstrip("/")
        if vis_path.exists():
            vis = Image.open(vis_path).convert("RGB")
            # Crop/fill right panel 620x630
            side_w = 640
            scale = max(side_w / vis.width, H / vis.height)
            vis = vis.resize((int(vis.width * scale), int(vis.height * scale)), Image.Resampling.LANCZOS)
            left_crop = (vis.width - side_w) // 2
            top_crop = (vis.height - H) // 2
            vis = vis.crop((left_crop, top_crop, left_crop + side_w, top_crop + H))

            # Horizontal fade mask from 0 (left edge) to 215 (right side)
            mask = Image.new("L", (side_w, H), 0)
            md = ImageDraw.Draw(mask)
            for x in range(side_w):
                # Smooth ease-in fade
                ratio = min(1.0, max(0.0, (x - 20) / 340.0))
                alpha = int((ratio ** 1.45) * 210)
                md.line([(x, 0), (x, H)], fill=alpha)
            bg.paste(vis, (W - side_w, 0), mask)

        # Subtle architectural drafting-mat grid lines
        grid_overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grid_overlay)
        for x in range(0, W, 60):
            gd.line([(x, 0), (x, H)], fill=(120, 185, 255, 16), width=1)
        for y in range(0, H, 60):
            gd.line([(0, y), (W, y)], fill=(120, 185, 255, 16), width=1)
        # Top ruler ticks
        for x in range(0, W, 20):
            tick_h = 12 if x % 100 == 0 else 6
            gd.line([(x, 0), (x, tick_h)], fill=(147, 197, 253, 55), width=1)
        # Precision spine on left edge
        gd.rectangle([0, 0, 10, H], fill=(0, 82, 255, 255))
        # Subtle dark scrim on left for guaranteed text legibility
        for x in range(0, 760):
            a = int(175 * max(0.0, 1.0 - (x / 760.0) ** 2.2))
            gd.line([(x, 0), (x, H)], fill=(6, 14, 26, a))

        bg = Image.alpha_composite(bg.convert("RGBA"), grid_overlay).convert("RGB")
        draw = ImageDraw.Draw(bg)

        # Top-left Tekon logo
        bg.paste(logo, (68, 62), logo.split()[3])

        # Badge pill
        b_bbox = draw.textbbox((0, 0), badge, font=f_badge)
        bw = b_bbox[2] - b_bbox[0] + 28
        draw.rounded_rectangle([68, 132, 68 + bw, 166], radius=17, fill=(10, 42, 88), outline=(72, 145, 240), width=1)
        draw.text((82, 138), badge, font=f_badge, fill=(186, 218, 255))

        # Signal Orange precision rule
        draw.rectangle([68, 196, 134, 202], fill=(226, 62, 29))

        # Headline
        t_lines = wrap_text(draw, title, f_title, 700)[:3]
        ty = 224
        for ln in t_lines:
            draw.text((68, ty), ln, font=f_title, fill=(255, 255, 255))
            ty += 58

        # Subtitle
        s_lines = wrap_text(draw, sub, f_sub, 660)[:2]
        sy = ty + 18
        for ln in s_lines:
            draw.text((68, sy), ln, font=f_sub, fill=(195, 212, 234))
            sy += 32

        # Bottom domain bar
        draw.line([(68, 536), (720, 536)], fill=(58, 92, 134), width=1)
        draw.text((68, 554), "tekontech.eu", font=f_foot, fill=(255, 255, 255))
        draw.text((224, 556), "·  European Operations  ·  Est. 2009", font=f_foot_s, fill=(147, 197, 253))

        out_path = OG_DIR / f"og-{loc}.jpg"
        bg.save(out_path, "JPEG", quality=82, optimize=True)
        size_kb = out_path.stat().st_size / 1024
        print(f"   Saved {out_path} ({size_kb:.1f} KB)")


def main():
    build_favicon_suite()
    build_og_cards()
    print("\nALL SEO ASSETS GENERATED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
