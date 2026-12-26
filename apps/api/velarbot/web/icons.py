"""Fallback PWA icons (pure-Python PNG, no Pillow). Your own icons in static/icons always win."""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path


class IconFactory:
    TOP, BOTTOM, HALF_WIDTH = (59, 130, 246), (29, 78, 216), 0.045

    @staticmethod
    def _png(size: int, pixel) -> bytes:
        raw = bytearray()
        for y in range(size):
            raw.append(0)
            for x in range(size):
                raw.extend(pixel(x, y))

        def chunk(tag: bytes, data: bytes) -> bytes:
            body = tag + data
            return (
                struct.pack(">I", len(data))
                + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
            )

        return (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b"")
        )

    @staticmethod
    def _seg_dist(px, py, ax, ay, bx, by) -> float:
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
        return math.hypot(px - (ax + t * dx), py - (ay + t * dy))

    def make(self, size: int) -> bytes:
        """Full-bleed blue gradient with a white 'V' (safe for maskable icons)."""
        top, bot = self.TOP, self.BOTTOM

        def pixel(x, y):
            u, v = (x + 0.5) / size, (y + 0.5) / size
            d = min(
                self._seg_dist(u, v, 0.28, 0.30, 0.50, 0.72),
                self._seg_dist(u, v, 0.72, 0.30, 0.50, 0.72),
            )
            a = max(0.0, min(1.0, 0.5 + (self.HALF_WIDTH - d) * size))
            r = [top[i] + (bot[i] - top[i]) * v for i in range(3)]
            return bytes(int(r[i] * (1 - a) + 255 * a) for i in range(3)) + b"\xff"

        return self._png(size, pixel)

    def ensure(self, icon_dir: Path) -> None:
        icon_dir.mkdir(parents=True, exist_ok=True)
        for size in (192, 512):
            f = icon_dir / f"icon-{size}.png"
            if not f.exists():
                f.write_bytes(self.make(size))
