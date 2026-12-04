"""Behavioral checks for the offline entry and its generated PNG."""
import contextlib
import hashlib
import importlib.util
import io
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parent
SCRATCH = Path(os.environ.get("MAKEFUN_TEST_SCRATCH", ROOT.parent.parent / "local" / "news-image-20261203" / "test-runs"))


def chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def png_fixture(width=1024, height=1024, pixels=True):
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    result = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
    if pixels:
        result += chunk(b"IDAT", zlib.compress((b"\0" * (width + 1)) * height, 9))
    return result + chunk(b"IEND", b"")


def runtime_module():
    spec = importlib.util.spec_from_file_location("entry_runtime", ROOT / "main.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RuntimeTests(unittest.TestCase):
    def test_entrypoint_exists(self):
        self.assertTrue((ROOT / "main.py").is_file(), "entry must ship main.py")

    def test_validator_accepts_complete_image(self):
        self.assertIsNone(runtime_module().validate_png(png_fixture()))

    def test_validator_rejects_corrupt_crc(self):
        data = bytearray(png_fixture())
        data[29] ^= 1
        with self.assertRaisesRegex(ValueError, "CRC"):
            runtime_module().validate_png(bytes(data))

    def test_validator_rejects_wrong_dimensions(self):
        with self.assertRaisesRegex(ValueError, "1024"):
            runtime_module().validate_png(png_fixture(32, 32))

    def test_validator_rejects_missing_pixels(self):
        with self.assertRaises(ValueError):
            runtime_module().validate_png(png_fixture(pixels=False))

    def test_validator_rejects_trailing_bytes(self):
        with self.assertRaisesRegex(ValueError, "trailing"):
            runtime_module().validate_png(png_fixture() + b"extra")

    def test_validator_rejects_truncated_chunk(self):
        with self.assertRaises(ValueError):
            runtime_module().validate_png(png_fixture()[:-3])

    def test_validator_rejects_invalid_decoded_extent(self):
        header = struct.pack(">IIBBBBB", 1024, 1024, 8, 0, 0, 0, 0)
        data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
        data += chunk(b"IDAT", zlib.compress(b"\0short")) + chunk(b"IEND", b"")
        with self.assertRaises(ValueError):
            runtime_module().validate_png(data)

    def test_validator_rejects_oversized_image(self):
        with self.assertRaisesRegex(ValueError, "size"):
            runtime_module().validate_png(png_fixture() + b"x" * 1048576)

    def test_bad_source_leaves_no_output(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=SCRATCH) as directory:
            path = Path(directory)
            source = path / "source"
            source.mkdir()
            (source / "main.py").write_bytes((ROOT / "main.py").read_bytes())
            (source / "entry.png").write_bytes(b"not a PNG")
            output = path / "result"
            env = dict(os.environ, MAKEFUN_OUTPUT_DIR=str(output))
            result = subprocess.run([sys.executable, "-I", "-S", str(source / "main.py")], cwd=path, env=env, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((output / "entry.png").exists())

    @unittest.skipIf(os.name == "nt", "POSIX permissions are exercised in the pinned Linux container")
    def test_output_is_publicly_readable_under_restrictive_umask(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=SCRATCH) as directory:
            path = Path(directory)
            output = path / "new" / "nested"
            env = dict(os.environ, MAKEFUN_OUTPUT_DIR=str(output))
            result = subprocess.run(
                [sys.executable, "-I", "-S", str(ROOT / "main.py")],
                cwd=path, env=env, capture_output=True,
                preexec_fn=lambda: os.umask(0o077),
            )
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertEqual((output / "entry.png").stat().st_mode & 0o777, 0o644)
            self.assertEqual(output.stat().st_mode & 0o777, 0o755)
            self.assertEqual(output.parent.stat().st_mode & 0o777, 0o755)

    def test_runs_from_other_cwd_without_site_packages(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=SCRATCH) as directory:
            path = Path(directory)
            expected = (ROOT / "entry.png").read_bytes()
            digests = []
            for name in ("first", "second"):
                output = path / name / "nested"
                env = dict(os.environ, MAKEFUN_OUTPUT_DIR=str(output))
                result = subprocess.run([sys.executable, "-I", "-S", str(ROOT / "main.py")], cwd=path, env=env, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
                data = (output / "entry.png").read_bytes()
                self.assertEqual(data, expected)
                self.assertEqual(list(output.iterdir()), [output / "entry.png"])
                digests.append(hashlib.sha256(data).hexdigest())
            self.assertEqual(digests[0], digests[1])


class PosterTests(unittest.TestCase):
    def test_generated_asset_is_complete_and_under_target(self):
        asset = ROOT / "entry.png"
        self.assertTrue(asset.is_file(), "generator must create entry.png")
        data = asset.read_bytes()
        self.assertLessEqual(len(data), 150000)
        runtime_module().validate_png(data)
        from PIL import Image
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            self.assertEqual(image.size, (1024, 1024))

    def test_art_clipping_keeps_parent_outside_panel_unchanged(self):
        from PIL import Image, ImageDraw
        import build_poster
        image = Image.new("RGB", (200, 140), "white")
        def overflowing(art):
            ImageDraw.Draw(art).ellipse((-100, -100, 400, 400), fill="blue")
        build_poster.paste_clipped_art(image, overflowing, 40, 20, 80, 60)
        self.assertEqual(image.getpixel((39, 50)), (255, 255, 255))
        self.assertEqual(image.getpixel((80, 80)), (255, 255, 255))
        self.assertEqual(image.getpixel((40, 20)), (0, 0, 255))


if __name__ == "__main__":
    unittest.main(verbosity=2)
