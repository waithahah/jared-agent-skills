#!/usr/bin/env python3
"""Unit tests for redpacket_tool.py."""

import io
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import redpacket_tool as tool


class RedPacketToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _create_artwork(self, name: str, size: tuple[int, int] = (1200, 1600), color=(210, 48, 42, 255)) -> Path:
        path = self.tmp / name
        img = Image.new("RGBA", size, color)
        if path.suffix.lower() in (".jpg", ".jpeg"):
            img = img.convert("RGB")
        img.save(path)
        return path

    def test_export_cover_jpeg_and_auto_verify(self) -> None:
        src = self._create_artwork("raw.png", size=(1200, 1800))
        out = self.tmp / "cover.jpg"
        code = tool.main(["export", "cover", str(src), str(out), "--anchor", "top"])
        self.assertEqual(code, 0)
        self.assertTrue(out.is_file())
        self.assertLessEqual(out.stat().st_size, 500_000)
        with Image.open(out) as exported:
            self.assertEqual(exported.size, (957, 1278))
            self.assertEqual(exported.format, "JPEG")

    def test_export_story_and_detail(self) -> None:
        src = self._create_artwork("story_raw.png", size=(1000, 1600))
        story_out = self.tmp / "story.jpg"
        self.assertEqual(tool.main(["export", "story", str(src), str(story_out)]), 0)
        with Image.open(story_out) as img:
            self.assertEqual(img.size, (750, 1250))
        self.assertLessEqual(story_out.stat().st_size, 300_000)

    def test_bubble_pendant_forbidden_region_detection_and_clean(self) -> None:
        # Artwork with pixels across entire 480x384 canvas (violates middle forbidden strip)
        src = self.tmp / "pendant_bad.png"
        img = Image.new("RGBA", (480, 384), (0, 0, 0, 0))
        for x in range(100, 200):
            for y in range(20, 150):
                img.putpixel((x, y), (255, 200, 0, 255))
        img.save(src)

        # Direct verify should fail
        self.assertEqual(tool.main(["verify", "bubble-pendant", str(src)]), 1)

        # Export with --clean-forbidden should fix and pass
        fixed = self.tmp / "pendant_fixed.png"
        self.assertEqual(
            tool.main(["export", "bubble-pendant", str(src), str(fixed), "--clean-forbidden"]),
            0,
        )
        self.assertEqual(tool.main(["verify", "bubble-pendant", str(fixed)]), 0)

    def test_cover_pendant_requires_transparency(self) -> None:
        opaque = self._create_artwork("opaque.png", size=(1053, 1746), color=(255, 0, 0, 255))
        self.assertEqual(tool.main(["verify", "cover-pendant", str(opaque)]), 1)

        transparent = self.tmp / "good_pendant.png"
        img = Image.new("RGBA", (1053, 1746), (0, 0, 0, 0))
        for x in range(200, 400):
            for y in range(200, 400):
                img.putpixel((x, y), (255, 215, 0, 255))
        img.save(transparent)
        self.assertEqual(tool.main(["verify", "cover-pendant", str(transparent)]), 0)

    def test_preview_and_showcase_generation(self) -> None:
        src = self._create_artwork("art.png", size=(957, 1278))
        preview_out = self.tmp / "preview.png"
        showcase_out = self.tmp / "showcase.png"

        self.assertEqual(
            tool.main(["preview", str(src), str(preview_out), "--safe-zone", "--name", "测试", "--greeting", "新年快乐"]),
            0,
        )
        with Image.open(preview_out) as img:
            self.assertEqual(img.size, (957, 1278))

        self.assertEqual(
            tool.main(["showcase", str(src), str(showcase_out), "--safe-zone", "--name", "测试", "--greeting", "新年快乐"]),
            0,
        )
        with Image.open(showcase_out) as img:
            self.assertEqual(img.size, (1600, 1160))

    def test_verify_sequence_zip(self) -> None:
        valid_zip = self.tmp / "frames_ok.zip"
        frame_bytes = io.BytesIO()
        Image.new("RGB", (957, 1278), (180, 30, 30)).save(frame_bytes, format="PNG")
        payload = frame_bytes.getvalue()
        with zipfile.ZipFile(valid_zip, "w") as zf:
            for i in range(1, 25):
                zf.writestr(f"{i:05d}.png", payload)
        self.assertEqual(tool.main(["verify", "cover-sequence", str(valid_zip)]), 0)

        # Too few frames should fail
        bad_zip = self.tmp / "frames_short.zip"
        with zipfile.ZipFile(bad_zip, "w") as zf:
            for i in range(1, 10):
                zf.writestr(f"{i:05d}.png", payload)
        self.assertEqual(tool.main(["verify", "cover-sequence", str(bad_zip)]), 1)

    def test_same_input_and_output_rejected(self) -> None:
        src = self._create_artwork("same.jpg", size=(957, 1278))
        self.assertEqual(tool.main(["export", "cover", str(src), str(src)]), 1)

    def test_animate_pendant_sequence_and_contact_sheet(self) -> None:
        pendant = self.tmp / "pendant.png"
        img = Image.new("RGBA", (1053, 1746), (0, 0, 0, 0))
        for x in range(80, 260):
            for y in range(80, 260):
                img.putpixel((x, y), (240, 195, 75, 255))
        img.save(pendant)

        out_zip = self.tmp / "pendant_anim.zip"
        sheet = self.tmp / "sheet.png"
        code = tool.main(
            [
                "animate",
                "cover-pendant-sequence",
                str(pendant),
                str(out_zip),
                "--effect",
                "sway",
                "--duration",
                "1.0",
                "--contact-sheet",
                str(sheet),
            ]
        )
        self.assertEqual(code, 0)
        self.assertTrue(out_zip.is_file())
        self.assertTrue(sheet.is_file())

    def test_export_sequence_from_directory(self) -> None:
        frames_dir = self.tmp / "frames"
        frames_dir.mkdir()
        img = Image.new("RGB", (600, 800), (190, 40, 40))
        for i in range(1, 25):
            img.save(frames_dir / f"frame_{i:02d}.png")
        out_zip = self.tmp / "from_dir.zip"
        self.assertEqual(tool.main(["export-sequence", "cover-sequence", str(frames_dir), str(out_zip)]), 0)

    def test_animate_and_export_video_with_ffmpeg(self) -> None:
        if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
            self.skipTest("ffmpeg/ffprobe not installed")
        src = self._create_artwork("art_vid.png", size=(960, 1280))
        cover_mp4 = self.tmp / "cover_anim.mp4"
        self.assertEqual(
            tool.main(["animate", "cover-video", str(src), str(cover_mp4), "--effect", "firefly", "--duration", "1.5"]),
            0,
        )
        re_mp4 = self.tmp / "cover_reencoded.mp4"
        self.assertEqual(
            tool.main(["export-video", "cover-video", str(cover_mp4), str(re_mp4), "--duration", "1.2"]),
            0,
        )
        seq_zip = self.tmp / "from_video.zip"
        self.assertEqual(
            tool.main(["export-sequence", "cover-sequence", str(cover_mp4), str(seq_zip), "--duration", "1.0"]),
            0,
        )
        story_mp4 = self.tmp / "story_anim.mp4"
        self.assertEqual(
            tool.main(["animate", "story-video", str(src), str(story_mp4), "--effect", "snow", "--duration", "2.0"]),
            0,
        )

    def test_animate_keyframes_stop_motion(self) -> None:
        f1 = self._create_artwork("kf1.png", size=(600, 800), color=(200, 30, 30, 255))
        f2 = self._create_artwork("kf2.png", size=(600, 800), color=(215, 50, 40, 255))
        f3 = self._create_artwork("kf3.png", size=(600, 800), color=(195, 25, 35, 255))
        seq_out = self.tmp / "kf_seq.zip"
        sheet = self.tmp / "kf_sheet.png"
        self.assertEqual(
            tool.main(
                [
                    "animate-frames",
                    "cover-sequence",
                    str(f1),
                    str(f2),
                    str(f3),
                    "-o",
                    str(seq_out),
                    "--duration",
                    "1.5",
                    "--loops",
                    "2",
                    "--contact-sheet",
                    str(sheet),
                ]
            ),
            0,
        )
        self.assertTrue(sheet.is_file())
        if shutil.which("ffmpeg") and shutil.which("ffprobe"):
            mp4_out = self.tmp / "kf_cover.mp4"
            self.assertEqual(
                tool.main(
                    [
                        "animate-frames",
                        "cover-video",
                        str(f1),
                        str(f2),
                        str(f3),
                        "-o",
                        str(mp4_out),
                        "--duration",
                        "2.0",
                        "--loops",
                        "2",
                        "--effect",
                        "sparkle",
                    ]
                ),
                0,
            )


if __name__ == "__main__":
    unittest.main()
