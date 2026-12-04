"""Offline make.fun entry: validate and write the prebuilt editorial image."""
import os
from pathlib import Path
import struct
import zlib

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_BYTES = 1_048_576


def validate_png(data):
    """Reject corrupt, incomplete or incorrectly sized noninterlaced PNGs."""
    if not 57 <= len(data) <= MAX_BYTES:
        raise ValueError("PNG size is outside the permitted range")
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("Invalid PNG signature")
    offset = 8
    chunks = []
    compressed = bytearray()
    palette_entries = 0
    header = None
    ended = False
    while offset < len(data):
        if offset + 12 > len(data):
            raise ValueError("Truncated PNG chunk")
        length = struct.unpack_from(">I", data, offset)[0]
        kind = data[offset + 4:offset + 8]
        end = offset + 12 + length
        if end > len(data):
            raise ValueError("Truncated PNG payload")
        body = data[offset + 8:offset + 8 + length]
        actual = struct.unpack_from(">I", data, end - 4)[0]
        if zlib.crc32(kind + body) & 0xFFFFFFFF != actual:
            raise ValueError("PNG CRC mismatch")
        if not chunks and kind != b"IHDR":
            raise ValueError("PNG must begin with IHDR")
        if kind == b"IHDR":
            if header is not None or length != 13:
                raise ValueError("Invalid PNG IHDR")
            header = struct.unpack(">IIBBBBB", body)
            width, height, depth, color, compression, filtering, interlace = header
            if (width, height) != (1024, 1024):
                raise ValueError("PNG must be exactly 1024 by 1024")
            depths = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
            if color not in depths or depth not in depths[color]:
                raise ValueError("Unsupported PNG color/depth")
            if compression or filtering or interlace:
                raise ValueError("PNG must use standard noninterlaced encoding")
        elif kind == b"PLTE":
            if palette_entries or b"IDAT" in chunks or length == 0 or length % 3 or length > 768:
                raise ValueError("Invalid PNG palette")
            palette_entries = length // 3
        elif kind == b"IDAT":
            if b"IDAT" in chunks and chunks[-1] != b"IDAT":
                raise ValueError("Noncontiguous PNG image data")
            compressed.extend(body)
        elif kind == b"IEND":
            if length or not compressed:
                raise ValueError("PNG has no complete image data")
            if end != len(data):
                raise ValueError("PNG has trailing bytes")
            ended = True
            break
        elif not kind[0] & 32:
            raise ValueError("Unknown critical PNG chunk")
        chunks.append(kind)
        offset = end
    if not ended or header is None:
        raise ValueError("PNG has no IEND")
    width, height, depth, color, *_ = header
    if color == 3 and (not palette_entries or palette_entries > 2 ** depth):
        raise ValueError("Indexed PNG has no valid palette")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    stride = (width * channels * depth + 7) // 8 + 1
    expected = stride * height
    decoder = zlib.decompressobj()
    try:
        pixels = decoder.decompress(bytes(compressed), expected + 1)
    except zlib.error as error:
        raise ValueError("Invalid compressed PNG data") from error
    if len(pixels) != expected or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise ValueError("PNG decoded extent or compressed stream is invalid")
    if any(pixels[row * stride] > 4 for row in range(height)):
        raise ValueError("Invalid PNG scanline filter")


def main():
    source = Path(__file__).resolve().parent / "entry.png"
    data = source.read_bytes()
    validate_png(data)
    output = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    missing = []
    parent = output
    while not parent.exists():
        missing.append(parent)
        parent = parent.parent
    for directory in reversed(missing):
        directory.mkdir(mode=0o755)
        directory.chmod(0o755)
    destination = output / "entry.png"
    destination.write_bytes(data)
    destination.chmod(0o644)


if __name__ == "__main__":
    main()
