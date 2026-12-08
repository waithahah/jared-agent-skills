"""Prepare local WeChat sticker files and validate the encoded deliverables."""

import argparse
from collections import deque
import csv
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
MAIN_SIZE = (240, 240)
THUMB_SIZE = (120, 120)
TRANSPARENT_INDEX = 255
DEFAULT_DURATIONS = (240, 140, 240, 140)
RESAMPLE = Image.Resampling.LANCZOS


def source_images(path, extensions):
    if path.is_file():
        if path.suffix.lower() not in extensions:
            raise ValueError(f"Unsupported input type: {path}")
        files = [path]
    elif path.is_dir():
        files = sorted(
            (p for p in path.iterdir() if p.is_file() and p.suffix.lower() in extensions),
            key=lambda p: (p.name.casefold(), p.name),
        )
    else:
        raise ValueError(f"Input does not exist: {path}")
    if not files:
        raise ValueError(f"No supported images in: {path}")
    if len({p.stem.casefold() for p in files}) != len(files):
        raise ValueError("Input files must have distinct basenames, ignoring extension and case.")
    return files


def load_still(path):
    with Image.open(path) as image:
        if getattr(image, "n_frames", 1) != 1:
            raise ValueError(f"Expected a single image: {path.name}")
        return ImageOps.exif_transpose(image).convert("RGBA")


def fit_image(image, size, fit="contain"):
    if fit == "cover":
        return ImageOps.fit(image, size, method=RESAMPLE)
    resized = ImageOps.contain(image, size, method=RESAMPLE)
    canvas = Image.new("RGBA", size)
    canvas.alpha_composite(resized, (
        (size[0] - resized.width) // 2, (size[1] - resized.height) // 2,
    ))
    return canvas


def check_limit(data, name, limit):
    if limit is not None and len(data) > limit:
        raise ValueError(f"{name}: {len(data):,} bytes exceeds the {limit:,}-byte limit.")


def write_still(image, destination, fmt, limit=None):
    output = BytesIO()
    if fmt == "PNG":
        image.save(output, format="PNG", optimize=True)
    else:
        matte = Image.new("RGBA", image.size, "white")
        matte.alpha_composite(image)
        rgb = matte.convert("RGB")
        for quality in (96, 92, 88, 84, 80, 75, 70, 65, 60, 55):
            output.seek(0)
            output.truncate()
            rgb.save(output, format="JPEG", quality=quality, subsampling=0, optimize=True)
            if limit is None or output.tell() <= limit:
                break
    data = output.getvalue()
    check_limit(data, destination.name, limit)
    destination.write_bytes(data)


def clean_alpha(image):
    """Remove isolated specks and faint haze, retaining edges of larger components."""
    alpha = image.getchannel("A")
    width, height = alpha.size
    candidates = bytearray(alpha.point(lambda value: int(value >= 128)).tobytes())
    kept = bytearray(len(candidates))
    minimum = max(24, round(width * height * 0.0012))
    for start, present in enumerate(candidates):
        if not present:
            continue
        queue = deque([start])
        candidates[start] = 0
        component = []
        while queue:
            pixel = queue.popleft()
            component.append(pixel)
            y, x = divmod(pixel, width)
            neighbors = (
                pixel - 1 if x else -1,
                pixel + 1 if x + 1 < width else -1,
                pixel - width if y else -1,
                pixel + width if y + 1 < height else -1,
            )
            for neighbor in neighbors:
                if neighbor >= 0 and candidates[neighbor]:
                    candidates[neighbor] = 0
                    queue.append(neighbor)
        if len(component) >= minimum:
            for pixel in component:
                kept[pixel] = 255
    support = Image.frombytes("L", alpha.size, bytes(kept)).filter(ImageFilter.MaxFilter(3))
    image.putalpha(ImageChops.multiply(alpha, support))
    return image


def caption_layer(caption, font_path):
    layer = Image.new("RGBA", (960, 960))
    if not caption:
        return layer.resize(MAIN_SIZE, RESAMPLE)
    draw = ImageDraw.Draw(layer)
    for size in range(44, 15, -1):
        font = ImageFont.truetype(str(font_path), size * 4)
        box = draw.textbbox((0, 0), caption, font=font, stroke_width=8)
        width = box[2] - box[0]
        if width <= 224 * 4 and box[3] - box[1] <= 42 * 4:
            break
    else:
        raise ValueError(f"Caption is too long for a readable single line: {caption}")
    draw.text(
        ((layer.width - width) // 2 - box[0], 16 - box[1]),
        caption, font=font, fill="#284507", stroke_width=8, stroke_fill="white",
    )
    return layer.resize(MAIN_SIZE, RESAMPLE)


def compose_frames(poses, caption, font_path):
    boxes = [pose.getchannel("A").getbbox() for pose in poses]
    if any(box is None for box in boxes):
        raise ValueError("An animation cell or source image is empty after transparency cleanup.")
    common = (
        min(box[0] for box in boxes), min(box[1] for box in boxes),
        max(box[2] for box in boxes), max(box[3] for box in boxes),
    )
    width, height = common[2] - common[0], common[3] - common[1]
    scale = min(226 / width, (188 if caption else 228) / height)
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    position = ((240 - size[0]) // 2, 236 - size[1] if caption else (240 - size[1]) // 2)
    lettering = caption_layer(caption, font_path)
    frames = []
    for pose in poses:
        frame = Image.new("RGBA", MAIN_SIZE)
        frame.alpha_composite(pose.crop(common).resize(size, RESAMPLE), position)
        frame.alpha_composite(lettering)
        frames.append(frame)
    return frames


def sprite_poses(sheet):
    if sheet.width != sheet.height or sheet.width % 2:
        raise ValueError("Expected an even-sided, square 2×2 sprite sheet.")
    half = sheet.width // 2
    poses = []
    for x, y in ((0, 0), (half, 0), (0, half), (half, half)):
        pose = clean_alpha(sheet.crop((x, y, x + half, y + half)))
        box = pose.getchannel("A").point(lambda value: 255 if value >= 128 else 0).getbbox()
        if box and (box[0] == 0 or box[1] == 0 or box[2] == half or box[3] == half):
            raise ValueError("Artwork touches a cell edge. Check the sprite grid and safe margins.")
        poses.append(pose)
    return poses


def indexed_frames(frames):
    sample = Image.new("RGB", (240 * len(frames), 240), "white")
    rgb_frames = []
    for index, frame in enumerate(frames):
        matte = Image.new("RGBA", MAIN_SIZE, "white")
        matte.alpha_composite(frame)
        rgb = matte.convert("RGB")
        rgb_frames.append(rgb)
        sample.paste(rgb, (index * 240, 0))
    palette = sample.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    colors = palette.getpalette()[:765]
    colors += colors[:3] * ((768 - len(colors)) // 3)
    palette.putpalette(colors)
    indexed = []
    for frame, rgb in zip(frames, rgb_frames):
        quantized = rgb.quantize(palette=palette, dither=Image.Dither.NONE)
        # Slot 255 duplicates slot 0 in the RGB palette, then becomes transparent.
        opaque = bytes(quantized.tobytes()).replace(b"\xff", b"\x00")
        result = Image.frombytes("P", MAIN_SIZE, opaque)
        result.putpalette(colors)
        mask = frame.getchannel("A").point(lambda value: 255 if value < 128 else 0)
        result.paste(TRANSPARENT_INDEX, (0, 0, 240, 240), mask)
        result.info["transparency"] = TRANSPARENT_INDEX
        indexed.append(result)
    return indexed


def comparable(image):
    """Compare displayed colors and alpha, ignoring the RGB of invisible pixels."""
    alpha = image.getchannel("A")
    rgb = Image.new("RGB", image.size)
    rgb.paste(image.convert("RGB"), (0, 0), alpha)
    return alpha.tobytes(), rgb.tobytes()


def encode_gif(frames, durations):
    indexed = indexed_frames(frames)
    # Pillow may attach the transparent index to the palette while converting.
    expected = [comparable(frame.copy().convert("RGBA")) for frame in indexed]
    if len(set(expected)) != 4:
        raise ValueError("The four poses must remain distinct at 240 pixels.")
    stream = BytesIO()
    indexed[0].save(
        stream, format="GIF", save_all=True, append_images=indexed[1:],
        duration=list(durations), loop=0, disposal=2, background=TRANSPARENT_INDEX,
        transparency=TRANSPARENT_INDEX, optimize=False,
    )
    with Image.open(stream) as gif:
        if gif.size != MAIN_SIZE or gif.n_frames != 4 or gif.info.get("loop") != 0:
            raise ValueError("Encoded GIF lost its expected dimensions, four frames or loop setting.")
        for index, duration in enumerate(durations):
            gif.seek(index)
            decoded = gif.convert("RGBA")
            box = decoded.getchannel("A").getbbox()
            if comparable(decoded) != expected[index] or gif.info.get("duration") != duration:
                raise ValueError(f"Frame {index + 1} changed during GIF encoding.")
            if not box or min(box[0], box[1], 240 - box[2], 240 - box[3]) < 2:
                raise ValueError(f"Frame {index + 1} lacks the 2-pixel safety margin.")
    return stream.getvalue()


def read_manifest(path, files, mode, font):
    entries = json.loads(path.read_text(encoding="utf-8-sig")) if path else {}
    if not isinstance(entries, dict) or set(entries) - {p.name for p in files}:
        raise ValueError("The manifest must map exact input filenames to settings.")
    for name, entry in entries.items():
        if not isinstance(entry, dict) or set(entry) - {"meaning", "caption", "duration_ms"}:
            raise ValueError(f"Unexpected manifest fields for {name}.")
        for key in ("meaning", "caption"):
            value = entry.get(key, "")
            if not isinstance(value, str) or any(char in value for char in "\t\r\n"):
                raise ValueError(f"{name}: {key} must be one line of text.")
        if entry.get("caption") and not font:
            raise ValueError("--font is required when any manifest entry includes caption.")
        if "duration_ms" in entry:
            durations = entry["duration_ms"]
            if mode != "animated" or not isinstance(durations, list) or len(durations) != 4:
                raise ValueError(f"{name}: duration_ms requires four values in animated mode.")
            if any(type(ms) != int or ms < 80 or ms > 60000 or ms % 10 for ms in durations):
                raise ValueError(f"{name}: durations must be 80–60000 ms in 10 ms increments.")
    if font and not font.is_file():
        raise ValueError(f"Font file does not exist: {font}")
    return entries


def export_pack(args, stage):
    extensions = {".png"} if args.mode == "animated" else IMAGE_EXTENSIONS
    files = source_images(args.input, extensions)
    if len(files) > 24 or (len(files) < 8 and not (args.sample and len(files) == 1)):
        raise ValueError("Export one sample with --sample, or supply 8–24 matching images.")
    entries = read_manifest(args.manifest, files, args.mode, args.font)
    (stage / "main-240").mkdir()
    (stage / "thumb-120").mkdir()
    rows = []
    for path in files:
        entry = entries.get(path.name, {})
        caption = entry.get("caption", "")
        image = load_still(path)
        try:
            if args.mode == "animated":
                frames = compose_frames(sprite_poses(image), caption, args.font)
                durations = entry.get("duration_ms", DEFAULT_DURATIONS)
                main = stage / "main-240" / (path.stem + ".gif")
                data = encode_gif(frames, durations)
                check_limit(data, main.name, args.main_max_bytes)
                main.write_bytes(data)
                representative, cycle = frames[1], sum(durations)
            else:
                main = stage / "main-240" / (path.stem + ".png")
                representative = (compose_frames([image], caption, args.font)[0]
                                  if caption else fit_image(image, MAIN_SIZE))
                write_still(representative, main, "PNG", args.main_max_bytes)
                cycle = 0
            thumb = stage / "thumb-120" / (path.stem + ".png")
            write_still(representative.resize(THUMB_SIZE, RESAMPLE), thumb, "PNG", args.thumb_max_bytes)
        except (OSError, ValueError) as error:
            raise ValueError(f"{path.name}: {error}") from error
        default_meaning = path.stem.split("_", 1)
        meaning = default_meaning[1] if len(default_meaning) == 2 and default_meaning[0].isdigit() else path.stem
        rows.append((path.name, entry.get("meaning") or caption or meaning, main.relative_to(stage).as_posix(),
                     thumb.relative_to(stage).as_posix(), cycle, main.stat().st_size, thumb.stat().st_size))
    with (stage / "清单.tsv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["输入", "含义词", "主图", "缩略图", "循环毫秒", "主图字节", "缩略图字节"])
        writer.writerows(rows)
    return len(files)


def export_resized(args, stage):
    files = source_images(args.input, IMAGE_EXTENSIONS)
    for path in files:
        resized = fit_image(load_still(path), (args.width, args.height), args.fit)
        if args.require_alpha and resized.getchannel("A").getextrema()[0] == 255:
            raise ValueError(f"{path.name}: the resized image has no transparent pixels.")
        fmt = "PNG" if args.format == "png" else "JPEG"
        write_still(resized, stage / (path.stem + "." + args.format), fmt, args.max_bytes)
    return len(files)


def positive_int(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("Expected a positive integer.")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    pack = subcommands.add_parser("pack", help="export matching sticker and thumbnail folders")
    pack.add_argument("--mode", choices=("static", "animated"), required=True)
    pack.add_argument("--manifest", type=Path)
    pack.add_argument("--font", type=Path, help="local font with glyphs for optional captions")
    pack.add_argument("--sample", action="store_true", help="allow a one-image proof")
    pack.add_argument("--main-max-bytes", type=positive_int, default=500000)
    pack.add_argument("--thumb-max-bytes", type=positive_int, default=50000)
    pack.set_defaults(export=export_pack)
    resize = subcommands.add_parser("resize", help="resize single-frame album assets")
    resize.add_argument("--width", type=positive_int, required=True)
    resize.add_argument("--height", type=positive_int, required=True)
    resize.add_argument("--format", choices=("png", "jpg"), required=True)
    resize.add_argument("--fit", choices=("contain", "cover"), default="contain")
    resize.add_argument("--max-bytes", type=positive_int)
    resize.add_argument("--require-alpha", action="store_true", help="require transparency in the resulting PNG")
    resize.set_defaults(export=export_resized)
    for command in (pack, resize):
        command.add_argument("--input", type=Path, required=True)
        command.add_argument("--output", type=Path, required=True, help="a new output directory")
    args = parser.parse_args()
    if args.command == "resize" and args.require_alpha and args.format != "png":
        parser.error("--require-alpha requires --format png.")
    try:
        output = args.output.absolute()
        if output.exists() or output.is_symlink():
            raise ValueError(f"Output directory already exists: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)
        # Validate the whole batch before placing any files in the requested directory.
        with TemporaryDirectory(prefix=".sticker-", dir=output.parent) as temporary:
            stage = Path(temporary)
            count = args.export(args, stage)
            output.mkdir(exist_ok=False)
            for part in stage.iterdir():
                part.rename(output / part.name)
    except (OSError, ValueError) as error:
        parser.exit(2, f"Error: {error}\n")
    print(f"Exported {count} item(s) to {output}")


if __name__ == "__main__":
    main()
