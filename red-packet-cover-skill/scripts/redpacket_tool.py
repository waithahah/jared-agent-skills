#!/usr/bin/env python3
"""All-in-one CLI for WeChat red packet cover export, multi-scene preview, and validation."""

from __future__ import annotations

import argparse
import io
import json
import math
import shutil
import subprocess
import sys
import zipfile
from fractions import Fraction
from pathlib import Path, PurePosixPath
from typing import Optional

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps
except ImportError:
    sys.exit("Pillow is required. Install it with: python3 -m pip install Pillow")

KB = 1024
MB = 1024 * KB

# Official 2026 specifications: (dimensions, allowed_extensions, max_bytes_verify, target_bytes_export)
STATIC_SPECS = {
    "cover": ((957, 1278), {".png", ".jpg", ".jpeg"}, 500 * KB, 500_000),
    "cover-pendant": ((1053, 1746), {".png"}, 300 * KB, 300_000),
    "bubble-pendant": ((480, 384), {".png"}, 300 * KB, 300_000),
    "detail": ((957, 1278), {".png", ".jpg", ".jpeg"}, 500 * KB, 500_000),
    "story": ((750, 1250), {".png", ".jpg", ".jpeg"}, 300 * KB, 300_000),
}

SEQUENCE_SPECS = {
    "cover-sequence": ((957, 1278), 50 * MB),
    "cover-pendant-sequence": ((1053, 1746), 20 * MB),
    "detail-sequence": ((957, 1278), 50 * MB),
}

VIDEO_KINDS = ("cover-video", "detail-video", "story-video")

BUBBLE_PENDANT_FORBIDDEN = (0, 96, 480, 312)
COVER_PENDANT_WAIST_ZONE = (144, 1326, 909, 1626)

ANCHOR_PRESETS = {
    "center": (0.5, 0.5),
    "top": (0.5, 0.15),
    "bottom": (0.5, 0.85),
    "left": (0.15, 0.5),
    "right": (0.85, 0.5),
}


class Report:
    """Collect structured validation results."""

    def __init__(self) -> None:
        self.entries: list[tuple[str, str]] = []

    def check(self, condition: bool, success: str, failure: str) -> None:
        self.entries.append(("PASS" if condition else "FAIL", success if condition else failure))

    def warn(self, message: str) -> None:
        self.entries.append(("WARN", message))

    @property
    def failures(self) -> int:
        return sum(1 for level, _ in self.entries if level == "FAIL")

    def print(self, path: Path) -> None:
        print(f"Checking: {path}")
        for level, message in self.entries:
            print(f"[{level}] {message}")
        status = "FAIL" if self.failures else "PASS"
        print(f"Result: {status} ({self.failures} failure(s))")


def parse_anchor(value: str) -> tuple[float, float]:
    key = value.strip().lower()
    if key in ANCHOR_PRESETS:
        return ANCHOR_PRESETS[key]
    parts = key.split(",")
    if len(parts) != 2:
        raise ValueError(
            f"Invalid --anchor '{value}'. Use one of {sorted(ANCHOR_PRESETS)} or 'x,y' (e.g. '0.5,0.3')."
        )
    try:
        ax, ay = float(parts[0]), float(parts[1])
    except ValueError as exc:
        raise ValueError(f"Invalid --anchor coordinates '{value}'") from exc
    if not (0.0 <= ax <= 1.0 and 0.0 <= ay <= 1.0):
        raise ValueError("--anchor coordinates must be between 0.0 and 1.0")
    return (ax, ay)


def ensure_distinct_paths(source: Path, target: Path) -> None:
    if source.resolve() == target.resolve():
        raise ValueError("Input and output paths must refer to different files")


def load_fitted_rgba(
    source: Path,
    size: tuple[int, int],
    centering: tuple[float, float] = (0.5, 0.5),
) -> Image.Image:
    if not source.is_file():
        raise ValueError(f"Input file not found: {source}")
    with Image.open(source) as raw:
        img = ImageOps.exif_transpose(raw).convert("RGBA")
    if img.size == size:
        return img
    return ImageOps.fit(img, size, method=Image.Resampling.LANCZOS, centering=centering)


def find_font(user_font: Optional[str]) -> Optional[str]:
    if user_font:
        if not Path(user_font).is_file():
            raise ValueError(f"Font not found: {user_font}")
        return user_font
    candidates = [
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "C:/Windows/Fonts/simsun.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf",
    ]
    return next((p for p in candidates if Path(p).is_file()), None)


def load_font(font_file: Optional[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if font_file:
        try:
            return ImageFont.truetype(font_file, size)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def encode_jpeg_within_limit(rgb_image: Image.Image, limit: int) -> tuple[int, bytes]:
    for quality in range(95, 19, -1):
        buf = io.BytesIO()
        rgb_image.save(
            buf,
            format="JPEG",
            quality=quality,
            optimize=True,
            subsampling=0 if quality >= 90 else 2,
        )
        if buf.tell() <= limit:
            return quality, buf.getvalue()
    raise ValueError(f"Cannot compress JPEG within {limit} bytes at acceptable quality")


def encode_png_within_limit(rgba_image: Image.Image, limit: int) -> tuple[str, bytes]:
    # 1. Try lossless optimized RGBA PNG first
    buf = io.BytesIO()
    rgba_image.save(buf, format="PNG", optimize=True, compress_level=9)
    if buf.tell() <= limit:
        return "RGBA lossless", buf.getvalue()

    # 2. Fallback to palette quantization with alpha preservation
    for colors in (256, 192, 128, 96, 64, 48, 32):
        quantized = rgba_image.quantize(colors=colors, method=Image.Quantize.FASTOCTREE)
        buf = io.BytesIO()
        quantized.save(buf, format="PNG", optimize=True, compress_level=9)
        if buf.tell() <= limit:
            return f"Indexed PNG ({colors} colors)", buf.getvalue()

    raise ValueError(f"Cannot compress PNG within {limit} bytes even after quantization")


def export_asset(
    kind: str,
    source: Path,
    target: Path,
    anchor: str = "center",
    background: str = "white",
    clean_forbidden: bool = False,
    run_verify: bool = True,
) -> int:
    ensure_distinct_paths(source, target)
    size, allowed_exts, _, target_limit = STATIC_SPECS[kind]
    ext = target.suffix.lower()
    if ext not in allowed_exts:
        raise ValueError(f"Output extension '{ext}' not allowed for '{kind}'. Expected: {sorted(allowed_exts)}")

    centering = parse_anchor(anchor)
    rgba = load_fitted_rgba(source, size, centering=centering)

    if kind == "bubble-pendant" and clean_forbidden:
        # Clear forbidden middle strip (0, 96)-(480, 312) to full transparency
        x0, y0, x1, y1 = BUBBLE_PENDANT_FORBIDDEN
        transparent_strip = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
        rgba.paste(transparent_strip, (x0, y0))

    target.parent.mkdir(parents=True, exist_ok=True)

    if ext in (".jpg", ".jpeg"):
        bg = Image.new("RGBA", size, background)
        rgb = Image.alpha_composite(bg, rgba).convert("RGB")
        quality, data = encode_jpeg_within_limit(rgb, target_limit)
        target.write_bytes(data)
        print(
            f"Exported [{kind}] {target}: {size[0]}x{size[1]}, {len(data):,} bytes "
            f"(JPEG quality={quality}, anchor={centering})"
        )
    else:
        mode_desc, data = encode_png_within_limit(rgba, target_limit)
        target.write_bytes(data)
        print(
            f"Exported [{kind}] {target}: {size[0]}x{size[1]}, {len(data):,} bytes "
            f"({mode_desc}, anchor={centering})"
        )

    if run_verify:
        report = Report()
        verify_static(kind, target, report)
        report.print(target)
        return 1 if report.failures else 0
    return 0


def render_open_page_preview(
    cover_rgba: Image.Image,
    name: str,
    greeting: str,
    font_file: Optional[str],
    safe_zone: bool = False,
) -> Image.Image:
    """Render an illustrative red-packet opening screen (957x1278)."""
    w, h = cover_rgba.size
    canvas = cover_rgba.copy().convert("RGBA")

    # Subtle top gradient for realistic white text legibility
    top_grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    grad_draw = ImageDraw.Draw(top_grad)
    for y in range(260):
        alpha = int(115 * ((1 - y / 260) ** 1.6))
        grad_draw.line([(0, y), (w, y)], fill=(0, 0, 0, alpha))
    canvas = Image.alpha_composite(canvas, top_grad)

    # Bottom red envelope flap curve & golden "开" button (illustrative)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    curve = []
    for x in range(w + 1):
        t = (x - w / 2) / (w / 2)
        curve.append((x, int(h * (0.742 - 0.052 * t * t))))

    draw.polygon(curve + [(w, h), (0, h)], fill=(198, 42, 42, 255))
    draw.line(curve, fill=(235, 174, 98, 255), width=4)

    cx, cy = w // 2, int(h * 0.745)
    radius = 90
    draw.ellipse((cx - radius - 6, cy - radius - 6, cx + radius + 6, cy + radius + 6), fill=(214, 152, 66, 255))
    draw.ellipse(
        (cx - radius, cy - radius, cx + radius, cy + radius),
        fill=(246, 212, 134, 255),
        outline=(255, 238, 192, 255),
        width=4,
    )

    btn_font = load_font(font_file, 88)
    draw.text((cx, cy - 2), "开", font=btn_font, fill=(108, 66, 36, 255), anchor="mm")

    # Top avatar, sender name & greeting
    avatar_size = 76
    ax0, ay0 = cx - avatar_size // 2, 52
    draw.rounded_rectangle((ax0, ay0, ax0 + avatar_size, ay0 + avatar_size), radius=14, fill=(238, 238, 238, 255))
    draw.ellipse((cx - 14, ay0 + 13, cx + 14, ay0 + 41), fill=(158, 158, 158, 255))
    draw.ellipse((cx - 25, ay0 + 42, cx + 25, ay0 + 70), fill=(158, 158, 158, 255))

    font_name = load_font(font_file, 31)
    font_greeting = load_font(font_file, 33)
    draw.text(
        (cx, 156),
        f"{name[:16]}的红包",
        font=font_name,
        fill=(255, 240, 210, 255),
        anchor="mm",
        stroke_width=2,
        stroke_fill=(50, 20, 15, 200),
    )
    draw.text(
        (cx, 210),
        greeting[:20],
        font=font_greeting,
        fill=(255, 255, 255, 255),
        anchor="mm",
        stroke_width=2,
        stroke_fill=(50, 20, 15, 200),
    )

    canvas = Image.alpha_composite(canvas, overlay)

    if safe_zone:
        guide = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(guide)
        top_y = int(h * 0.215)
        bot_y = int(h * 0.69)

        # Semi-transparent tint for top UI & bottom flap reference
        gdraw.rectangle((0, 0, w, top_y), fill=(255, 200, 0, 36))
        gdraw.rectangle((0, bot_y, w, h), fill=(255, 50, 50, 42))

        # Dashed horizontal safe-zone lines
        for x in range(0, w, 24):
            gdraw.line([(x, top_y), (min(x + 14, w), top_y)], fill=(255, 215, 0, 230), width=3)
            gdraw.line([(x, bot_y), (min(x + 14, w), bot_y)], fill=(255, 80, 80, 230), width=3)

        tag_font = load_font(font_file, 22)
        top_label = "安全视觉区上沿（避开顶部头像/文字）"
        tb = gdraw.textbbox((0, 0), top_label, font=tag_font)
        top_w = (tb[2] - tb[0]) + 28
        gdraw.rounded_rectangle((16, top_y + 8, 16 + top_w, top_y + 44), radius=8, fill=(20, 20, 20, 205))
        gdraw.text((30, top_y + 26), top_label, font=tag_font, fill=(255, 224, 102, 255), anchor="lm")

        bot_label = "安全视觉区下沿（下方将被弧形腰封遮挡）"
        bb = gdraw.textbbox((0, 0), bot_label, font=tag_font)
        bot_w = (bb[2] - bb[0]) + 28
        gdraw.rounded_rectangle((16, bot_y - 44, 16 + bot_w, bot_y - 8), radius=8, fill=(20, 20, 20, 205))
        gdraw.text((30, bot_y - 26), bot_label, font=tag_font, fill=(255, 130, 130, 255), anchor="lm")

        canvas = Image.alpha_composite(canvas, guide)

    return canvas


def render_bubble_preview(
    cover_rgba: Image.Image,
    greeting: str,
    font_file: Optional[str],
    centering: tuple[float, float] = (0.5, 0.42),
) -> Image.Image:
    """Render an illustrative chat red-packet bubble (720x264)."""
    bw, bh = 720, 264
    bubble_bg = ImageOps.fit(cover_rgba, (bw, bh), method=Image.Resampling.LANCZOS, centering=centering).convert("RGBA")

    # Left & bottom subtle dark-warm gradient for chat bubble text readability
    overlay = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    for x in range(440):
        alpha = int(145 * ((1 - x / 440) ** 1.3))
        odraw.line([(x, 0), (x, bh)], fill=(120, 24, 18, alpha))

    # Bottom bar ("微信红包")
    bar_h = 56
    odraw.rectangle((0, bh - bar_h, bw, bh), fill=(35, 16, 14, 175))
    odraw.line([(0, bh - bar_h), (bw, bh - bar_h)], fill=(255, 255, 255, 45), width=1)

    # Classic red packet icon on the left
    ix0, iy0, ix1, iy1 = 30, 44, 122, 162
    odraw.rounded_rectangle((ix0, iy0, ix1, iy1), radius=12, fill=(235, 92, 68, 255))
    odraw.arc((ix0 - 10, iy0 + 10, ix1 + 10, iy0 + 76), start=15, end=165, fill=(247, 210, 128, 255), width=4)
    icx, icy = (ix0 + ix1) // 2, iy0 + 52
    odraw.ellipse((icx - 16, icy - 16, icx + 16, icy + 16), fill=(247, 210, 128, 255))

    font_title = load_font(font_file, 34)
    font_sub = load_font(font_file, 22)
    odraw.text(
        (146, 102),
        greeting[:14],
        font=font_title,
        fill=(255, 255, 255, 255),
        anchor="lm",
        stroke_width=2,
        stroke_fill=(55, 18, 12, 195),
    )
    odraw.text((30, bh - bar_h // 2), "微信红包", font=font_sub, fill=(245, 236, 230, 240), anchor="lm")

    combined = Image.alpha_composite(bubble_bg, overlay)

    # Rounded mask for chat bubble
    mask = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, bw, bh), radius=20, fill=255)
    rounded = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    rounded.paste(combined, (0, 0), mask)
    return rounded


def render_detail_collapsed_preview(
    cover_rgba: Image.Image,
    name: str,
    greeting: str,
    font_file: Optional[str],
) -> Image.Image:
    """Render an illustrative detail page BEFORE pull-down (official -321px upward offset)."""
    w, h = 720, 620
    # Official detail page is 957x1278 and shifted upward by 321px before pull-down.
    scale = w / 957.0
    scaled_cover = cover_rgba.resize((w, int(round(1278 * scale))), Image.Resampling.LANCZOS)
    shift_y = int(round(321 * scale))

    card = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    # Paste cover shifted upward by official offset
    visible_banner_h = 330
    banner = Image.new("RGBA", (w, visible_banner_h), (200, 42, 42, 255))
    banner.paste(scaled_cover, (0, -shift_y))

    # Draw bottom convex red-to-white curve simulating detail page header
    draw = ImageDraw.Draw(card)
    card.paste(banner, (0, 0))

    curve_pts = []
    for x in range(w + 1):
        t = (x - w / 2) / (w / 2)
        y = int(visible_banner_h - 38 + 38 * t * t)
        curve_pts.append((x, y))
    draw.polygon(curve_pts + [(w, h), (0, h)], fill=(255, 255, 255, 255))
    draw.line(curve_pts, fill=(235, 185, 110, 220), width=3)

    cx = w // 2
    font_sender = load_font(font_file, 26)
    font_greet = load_font(font_file, 22)
    font_amount = load_font(font_file, 54)
    font_note = load_font(font_file, 20)

    draw.text((cx, 378), f"{name[:14]}发出的红包", font=font_sender, fill=(40, 40, 40, 255), anchor="mm")
    draw.text((cx, 418), greeting[:20], font=font_greet, fill=(135, 135, 135, 255), anchor="mm")
    draw.text((cx, 496), "88.88 元", font=font_amount, fill=(198, 146, 72, 255), anchor="mm")
    draw.text((cx, 562), "详情页展开前示意（创作区向上偏移 321px）", font=font_note, fill=(160, 160, 160, 255), anchor="mm")

    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w, h), radius=20, fill=255)
    rounded = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rounded.paste(card, (0, 0), mask)
    return rounded


def build_preview(
    source: Path,
    target: Path,
    name: str,
    greeting: str,
    font_arg: Optional[str],
    anchor: str,
    safe_zone: bool,
) -> int:
    ensure_distinct_paths(source, target)
    if target.suffix.lower() != ".png":
        raise ValueError("Preview output must end in .png")
    font_file = find_font(font_arg)
    if not font_file:
        print("[WARN] No CJK font auto-detected; Chinese text may not render. Supply --font if needed.")
    centering = parse_anchor(anchor)
    cover = load_fitted_rgba(source, (957, 1278), centering=centering)
    preview_img = render_open_page_preview(cover, name, greeting, font_file, safe_zone=safe_zone)
    target.parent.mkdir(parents=True, exist_ok=True)
    preview_img.convert("RGB").save(target, format="PNG", optimize=True)
    print(f"Preview saved: {target} (957x1278, safe_zone={safe_zone}; illustrative only)")
    return 0


def build_showcase(
    source: Path,
    target: Path,
    name: str,
    greeting: str,
    font_arg: Optional[str],
    anchor: str,
    safe_zone: bool,
) -> int:
    """Create a 3-in-1 multi-scene visual board: Open Page + Chat Bubble + Detail Page (collapsed)."""
    ensure_distinct_paths(source, target)
    if target.suffix.lower() != ".png":
        raise ValueError("Showcase output must end in .png")
    font_file = find_font(font_arg)
    if not font_file:
        print("[WARN] No CJK font auto-detected; Chinese text may not render. Supply --font if needed.")

    centering = parse_anchor(anchor)
    cover = load_fitted_rgba(source, (957, 1278), centering=centering)

    open_full = render_open_page_preview(cover, name, greeting, font_file, safe_zone=safe_zone)
    # Resize open page cleanly to 720x961 for balanced board layout
    open_panel = open_full.resize((720, 961), Image.Resampling.LANCZOS)
    open_mask = Image.new("L", open_panel.size, 0)
    ImageDraw.Draw(open_mask).rounded_rectangle((0, 0, open_panel.width, open_panel.height), radius=24, fill=255)

    bubble_panel = render_bubble_preview(cover, greeting, font_file)
    detail_panel = render_detail_collapsed_preview(cover, name, greeting, font_file)

    # Compose board (1600 x 1160)
    board_w, board_h = 1600, 1160
    board = Image.new("RGBA", (board_w, board_h), (24, 24, 28, 255))
    draw = ImageDraw.Draw(board)

    font_header = load_font(font_file, 34)
    font_label = load_font(font_file, 24)
    font_footer = load_font(font_file, 20)

    draw.text((60, 44), "微信红包封面多场景模拟预览看板", font=font_header, fill=(248, 248, 250, 255), anchor="lm")
    draw.text(
        (board_w - 60, 44),
        "957×1278 封面模拟 · 仅供参考，请勿直接上传预览图",
        font=font_footer,
        fill=(170, 172, 180, 255),
        anchor="rm",
    )

    # Left: Open Page
    draw.text((60, 96), "① 拆红包页效果" + ("（含安全区参考线）" if safe_zone else ""), font=font_label, fill=(235, 205, 145, 255), anchor="lm")
    board.paste(open_panel, (60, 122), open_mask)

    # Right top: Chat Bubble
    draw.text((820, 96), "② 聊天红包气泡露出效果（720×264）", font=font_label, fill=(235, 205, 145, 255), anchor="lm")
    board.paste(bubble_panel, (820, 122), bubble_panel)

    # Right bottom: Detail Page (before pull-down)
    draw.text((820, 434), "③ 详情页展开前效果（官方偏移 -321px）", font=font_label, fill=(235, 205, 145, 255), anchor="lm")
    board.paste(detail_panel, (820, 462), detail_panel)

    draw.text(
        (board_w // 2, board_h - 32),
        "提示：实际 UI 裁切与展示效果以微信红包封面开放平台 (cover.weixin.qq.com) 为准",
        font=font_footer,
        fill=(145, 148, 158, 255),
        anchor="mm",
    )

    target.parent.mkdir(parents=True, exist_ok=True)
    board.convert("RGB").save(target, format="PNG", optimize=True)
    print(f"Showcase board saved: {target} ({board_w}x{board_h}; illustrative only)")
    return 0


def verify_static(kind: str, path: Path, report: Report) -> None:
    dimensions, extensions, max_size, _ = STATIC_SPECS[kind]
    report.check(path.is_file(), "File exists", f"File does not exist: {path}")
    if not path.is_file():
        return
    report.check(
        path.suffix.lower() in extensions,
        f"Extension is allowed: {path.suffix}",
        f"Expected extensions {sorted(extensions)}, got '{path.suffix}'",
    )
    size_bytes = path.stat().st_size
    report.check(
        size_bytes <= max_size,
        f"File size {size_bytes:,} bytes is within {max_size:,} bytes",
        f"File size {size_bytes:,} bytes exceeds {max_size:,} bytes",
    )
    try:
        with Image.open(path) as image:
            image.load()
            report.check(
                image.size == dimensions,
                f"Dimensions are {image.size[0]}x{image.size[1]}",
                f"Expected {dimensions[0]}x{dimensions[1]}, got {image.size[0]}x{image.size[1]}",
            )
            allowed_formats = {"PNG"} if extensions == {".png"} else {"PNG", "JPEG"}
            report.check(
                image.format in allowed_formats,
                f"Image format is {image.format}",
                f"Expected {sorted(allowed_formats)}, got {image.format}",
            )
            if kind in ("cover-pendant", "bubble-pendant"):
                rgba = image.convert("RGBA")
                alpha = rgba.getchannel("A")
                min_alpha, max_alpha = alpha.getextrema()
                report.check(
                    min_alpha < 255,
                    "Image contains transparent background pixels",
                    "Pendant image has no transparent pixels (opaque background is not allowed)",
                )
                if max_alpha == 0:
                    report.warn("Pendant image appears completely transparent (no visible artwork)")
                if kind == "bubble-pendant":
                    forbidden = rgba.crop(BUBBLE_PENDANT_FORBIDDEN).getchannel("A")
                    report.check(
                        forbidden.getextrema()[1] == 0,
                        f"Forbidden middle region {BUBBLE_PENDANT_FORBIDDEN} is completely transparent",
                        f"Forbidden middle region {BUBBLE_PENDANT_FORBIDDEN} contains non-transparent pixels",
                    )
    except Exception as exc:
        report.check(False, "", f"Cannot decode image: {exc}")


def verify_sequence(kind: str, path: Path, report: Report) -> None:
    dimensions, max_size = SEQUENCE_SPECS[kind]
    report.check(path.is_file(), "Archive exists", f"Archive does not exist: {path}")
    if not path.is_file():
        return
    report.check(path.suffix.lower() == ".zip", "Archive has .zip extension", "Expected a .zip archive")
    size_bytes = path.stat().st_size
    report.check(
        size_bytes <= max_size,
        f"ZIP size {size_bytes:,} bytes is within {max_size:,} bytes",
        f"ZIP size {size_bytes:,} bytes exceeds {max_size:,} bytes",
    )
    try:
        with zipfile.ZipFile(path) as archive:
            files = [info for info in archive.infolist() if not info.is_dir()]
            report.check(
                24 <= len(files) <= 72,
                f"Archive contains {len(files)} frames",
                f"Expected 24-72 frames, got {len(files)}",
            )
            report.check(
                sum(info.file_size for info in files) <= 2 * 1024 * MB,
                "Uncompressed archive size is within safety limit",
                "Uncompressed archive exceeds 2GiB safety limit",
            )
            names = sorted(info.filename for info in files)
            expected = [f"{idx:05d}.png" for idx in range(1, len(files) + 1)]
            report.check(
                names == expected,
                "Frame names are continuous 5-digit PNG filenames at archive root",
                f"Expected {expected[0] if expected else '00001.png'}..{expected[-1] if expected else '00024.png'} at root",
            )
            frame_errors = 0
            for info in files:
                if PurePosixPath(info.filename).name != info.filename:
                    report.check(False, "", f"Nested frame path is not allowed: {info.filename}")
                    frame_errors += 1
                    continue
                try:
                    with Image.open(io.BytesIO(archive.read(info))) as image:
                        image.load()
                        if image.format != "PNG" or image.size != dimensions:
                            report.check(
                                False,
                                "",
                                f"{info.filename}: expected PNG {dimensions}, got {image.format} {image.size}",
                            )
                            frame_errors += 1
                except Exception as exc:
                    report.check(False, "", f"{info.filename}: cannot decode frame: {exc}")
                    frame_errors += 1
            if files and frame_errors == 0:
                report.check(True, f"All {len(files)} frames decode as PNG {dimensions[0]}x{dimensions[1]}", "")
    except zipfile.BadZipFile as exc:
        report.check(False, "", f"Invalid ZIP archive: {exc}")


def _frame_rate(stream: dict) -> float:
    val = stream.get("avg_frame_rate") or stream.get("r_frame_rate") or "0/1"
    try:
        return float(Fraction(val))
    except (ValueError, ZeroDivisionError):
        return 0.0


def _probe_video(path: Path) -> dict:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe is required for video validation (install FFmpeg)")
    completed = subprocess.run(
        [ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(completed.stdout)


def verify_video(kind: str, path: Path, report: Report) -> None:
    report.check(path.is_file(), "Video exists", f"Video does not exist: {path}")
    if not path.is_file():
        return
    report.check(path.suffix.lower() == ".mp4", "Video has .mp4 extension", "Expected an .mp4 file")
    try:
        data = _probe_video(path)
        stream = next(item for item in data["streams"] if item.get("codec_type") == "video")
        duration = float(stream.get("duration") or data["format"].get("duration") or 0)
        width, height = int(stream["width"]), int(stream["height"])
        bit_rate_raw = stream.get("bit_rate") or data["format"].get("bit_rate")
        bit_rate = int(bit_rate_raw) if bit_rate_raw else None

        report.check(
            stream.get("codec_name") == "h264",
            f"Video codec is {stream.get('codec_name')}",
            f"Expected H.264/AVC (h264), got {stream.get('codec_name')}",
        )
        if kind == "story-video":
            report.check(path.stat().st_size <= 10 * MB, "Video size is within 10MiB", "Video exceeds 10MiB")
            report.check(0 < duration <= 15, f"Duration is {duration:.2f}s (<=15s)", f"Expected <=15s, got {duration:.2f}s")
            report.check(width >= 720, f"Width is {width}px (>=720px)", f"Expected width >=720px, got {width}px")
            ratio = width / height
            report.check(3 / 5 <= ratio <= 16 / 9, f"Aspect ratio is {ratio:.4f}", f"Aspect ratio {ratio:.4f} outside 3:5..16:9")
            report.check(
                bit_rate is not None and bit_rate <= 1_600_000,
                f"Bit rate is {bit_rate} bit/s (<=1600kbit/s)",
                f"Expected <=1600kbit/s, got {bit_rate}",
            )
        else:
            report.check(path.stat().st_size <= 20 * MB, "Video size is within 20MiB", "Video exceeds 20MiB")
            report.check(1 <= duration <= 3, f"Duration is {duration:.2f}s (1-3s)", f"Expected 1-3s, got {duration:.2f}s")
            fps = _frame_rate(stream)
            report.check(0 < fps <= 30, f"Frame rate is {fps:.2f}fps (<=30fps)", f"Expected <=30fps, got {fps:.2f}fps")
            report.check(
                stream.get("pix_fmt") == "yuv420p",
                "Pixel format is yuv420p",
                f"Expected yuv420p, got {stream.get('pix_fmt')}",
            )
            report.check(
                bit_rate is not None and bit_rate <= 3_000_000,
                f"Bit rate is {bit_rate} bit/s (<=3000kbit/s)",
                f"Expected <=3000kbit/s, got {bit_rate}",
            )
            report.check(
                width * height <= 2160 * 3840,
                f"Resolution is {width}x{height} (within 4K pixel budget)",
                f"Resolution {width}x{height} exceeds 4K pixel budget",
            )
            if not math.isclose(width / height, 3 / 4, abs_tol=0.015):
                report.warn(f"Aspect ratio {width / height:.4f} differs from the recommended 3:4")
    except Exception as exc:
        report.check(False, "", f"Cannot inspect video: {exc}")


def run_verify_command(kind: str, path: Path) -> int:
    report = Report()
    if kind in STATIC_SPECS:
        verify_static(kind, path, report)
    elif kind in SEQUENCE_SPECS:
        verify_sequence(kind, path, report)
    else:
        verify_video(kind, path, report)
    report.print(path)
    return 1 if report.failures else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    # export
    exp = sub.add_parser("export", help="Crop, resize, compress, and auto-verify a static WeChat red packet asset")
    exp.add_argument("kind", choices=sorted(STATIC_SPECS.keys()), help="Target asset type")
    exp.add_argument("input", type=Path, help="Source artwork path")
    exp.add_argument("output", type=Path, help="Destination file path")
    exp.add_argument("--anchor", default="center", help="Crop anchor: center|top|bottom|left|right or 'x,y' (0..1)")
    exp.add_argument("--bg", default="white", help="Background color when exporting transparent artwork to JPEG")
    exp.add_argument(
        "--clean-forbidden",
        action="store_true",
        help="For bubble-pendant: automatically clear the forbidden middle strip (0,96)-(480,312) to transparent",
    )
    exp.add_argument("--no-verify", action="store_true", help="Skip automatic verification after export")

    # preview
    prev = sub.add_parser("preview", help="Render an illustrative red-packet opening page preview (.png)")
    prev.add_argument("input", type=Path, help="Source cover artwork path")
    prev.add_argument("output", type=Path, help="Destination preview .png path")
    prev.add_argument("--name", default="微信用户", help="Sender nickname")
    prev.add_argument("--greeting", default="恭喜发财，大吉大利", help="Greeting message")
    prev.add_argument("--anchor", default="center", help="Crop anchor: center|top|bottom|left|right or 'x,y'")
    prev.add_argument("--safe-zone", action="store_true", help="Overlay official top/bottom safe-zone guides")
    prev.add_argument("--font", help="Optional path to a CJK .ttf/.ttc/.otf font file")

    # showcase
    show = sub.add_parser("showcase", help="Render a 3-in-1 multi-scene preview board (.png)")
    show.add_argument("input", type=Path, help="Source cover artwork path")
    show.add_argument("output", type=Path, help="Destination board .png path")
    show.add_argument("--name", default="微信用户", help="Sender nickname")
    show.add_argument("--greeting", default="恭喜发财，大吉大利", help="Greeting message")
    show.add_argument("--anchor", default="center", help="Crop anchor: center|top|bottom|left|right or 'x,y'")
    show.add_argument("--safe-zone", action="store_true", help="Overlay safe-zone guides on the opening page")
    show.add_argument("--font", help="Optional path to a CJK .ttf/.ttc/.otf font file")

    # verify
    ver = sub.add_parser("verify", help="Validate static images, PNG sequence ZIPs, or MP4 videos")
    ver.add_argument(
        "kind",
        choices=sorted([*STATIC_SPECS.keys(), *SEQUENCE_SPECS.keys(), *VIDEO_KINDS]),
        help="Asset specification to validate against",
    )
    ver.add_argument("path", type=Path, help="Asset file to validate")

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "export":
            return export_asset(
                kind=args.kind,
                source=args.input,
                target=args.output,
                anchor=args.anchor,
                background=args.bg,
                clean_forbidden=args.clean_forbidden,
                run_verify=not args.no_verify,
            )
        if args.command == "preview":
            return build_preview(
                source=args.input,
                target=args.output,
                name=args.name,
                greeting=args.greeting,
                font_arg=args.font,
                anchor=args.anchor,
                safe_zone=args.safe_zone,
            )
        if args.command == "showcase":
            return build_showcase(
                source=args.input,
                target=args.output,
                name=args.name,
                greeting=args.greeting,
                font_arg=args.font,
                anchor=args.anchor,
                safe_zone=args.safe_zone,
            )
        if args.command == "verify":
            return run_verify_command(args.kind, args.path)
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
