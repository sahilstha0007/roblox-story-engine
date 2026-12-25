"""Pure-PIL intro card image builder (no bpy dependency).

Used by both the Blender VFX pass and the FFmpeg post-process overlay step.
"""
import os
import tempfile

_CACHE = {}


def build_intro_card_image(title, width=540, height=960):
    """Create a 2D intro card image with diagonal ink banner and bold title."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None

    cache_key = f"{title}_{width}x{height}"
    if cache_key in _CACHE:
        return _CACHE[cache_key]

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Diagonal dark banner across the middle third
    band_h = int(height * 0.20)
    cy = int(height * 0.52)
    slope = int(width * 0.055)
    x0, x1 = 0, width
    top_l, top_r = cy - band_h // 2 - slope, cy - band_h // 2 + slope
    bot_l, bot_r = cy + band_h // 2 - slope, cy + band_h // 2 + slope
    draw.polygon([(x0, top_l), (x1, top_r), (x1, bot_r), (x0, bot_l)], fill=(14, 14, 18, 238))
    # Bold red slash accents along both banner edges
    slash_w = max(5, height // 150)
    draw.line([(x0, top_l), (x1, top_r)], fill=(226, 38, 54, 255), width=slash_w)
    draw.line([(x0, bot_l), (x1, bot_r)], fill=(226, 38, 54, 255), width=slash_w)

    # Title text - bold, centered, with 10% safe margins
    safe_margin = int(width * 0.10)
    max_text_w = width - 2 * safe_margin
    font = None
    for candidate in ("DejaVuSans-Bold.ttf", "Arial.ttf", "LiberationSans-Bold.ttf",
                      "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            font = ImageFont.truetype(candidate, 48)
            while True:
                bbox = draw.textbbox((0, 0), title, font=font)
                if bbox[2] - bbox[0] <= max_text_w:
                    break
                font = ImageFont.truetype(candidate, max(12, font.size - 2))
            break
        except Exception:
            continue
    if font is None:
        font = ImageFont.load_default()

    text_color = (255, 255, 255, 255)
    outline_color = (0, 0, 0, 255)

    bbox = draw.textbbox((0, 0), title, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    tx = (width - text_w) // 2 - bbox[0]
    ty = cy - text_h // 2 - bbox[1]

    for dx in (-2, -1, 0, 1, 2):
        for dy in (-2, -1, 0, 1, 2):
            if dx == 0 and dy == 0:
                continue
            draw.text((tx + dx, ty + dy), title, font=font, fill=outline_color)
    draw.text((tx, ty), title, font=font, fill=text_color)

    # Subtle red accent line under the title
    accent_y = ty + text_h + 12
    ax0, ax1 = int(width * 0.28), int(width * 0.72)
    draw.line([(ax0, accent_y), (ax1, accent_y)], fill=(226, 38, 54, 255), width=max(3, height // 240))

    tmp_path = os.path.join(tempfile.gettempdir(), f"intro_card_{hash(title)}_{width}x{height}.png")
    img.save(tmp_path)
    _CACHE[cache_key] = tmp_path
    return tmp_path
