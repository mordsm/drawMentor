from __future__ import annotations

import hashlib
import io
import math
import struct
import zlib
from dataclasses import dataclass, field
from typing import Literal

try:
    from PIL import Image as _PILImage

    HAS_PILLOW = True
except ImportError:  # pragma: no cover
    _PILImage = None
    HAS_PILLOW = False

QualityStatus = Literal["ok", "blurry", "poor_lighting", "distorted_angle", "partial", "occluded"]


@dataclass
class ImageQualityReport:
    status: QualityStatus
    is_readable: bool
    width: int | None = None
    height: int | None = None
    mean_brightness: float | None = None
    contrast_std: float | None = None
    edge_energy: float | None = None
    center_dark_ratio: float | None = None
    issue_he: str | None = None
    metrics_source: str = "header_only"
    warnings: list[str] = field(default_factory=list)


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png_grayscale(data: bytes, max_dim: int = 160) -> tuple[int, int, list[list[float]]] | None:
    """Pure-Python PNG decoder returning downsampled grayscale grid (0..255).

    Supports standard 8-bit grayscale (0), RGB (2), grayscale+alpha (4), RGBA (6)
    non-interlaced PNGs (including Canvas snapshots & synthetic test drawings).
    """
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    idat_chunks: list[bytes] = []
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        chunk_type = data[pos + 4 : pos + 8]
        chunk_data = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if chunk_type == b"IHDR" and len(chunk_data) >= 13:
            width, height, bit_depth, color_type, _comp, _filt, interlace = struct.unpack(
                ">IIBBBBB", chunk_data[:13]
            )
        elif chunk_type == b"IDAT":
            idat_chunks.append(chunk_data)
        elif chunk_type == b"IEND":
            break

    if width <= 0 or height <= 0 or bit_depth != 8 or interlace != 0:
        return None
    bpp_map = {0: 1, 2: 3, 4: 2, 6: 4}
    bpp = bpp_map.get(color_type)
    if bpp is None:
        return None

    try:
        raw = zlib.decompress(b"".join(idat_chunks))
    except zlib.error:
        return None

    stride = width * bpp
    expected = height * (stride + 1)
    if len(raw) < expected:
        return None

    step_x = max(1, width // max_dim)
    step_y = max(1, height // max_dim)

    prev_row = bytearray(stride)
    grid: list[list[float]] = []
    idx = 0
    for y in range(height):
        filt = raw[idx]
        idx += 1
        scan = bytearray(raw[idx : idx + stride])
        idx += stride
        if filt == 1:
            for i in range(bpp, stride):
                scan[i] = (scan[i] + scan[i - bpp]) & 0xFF
        elif filt == 2:
            for i in range(stride):
                scan[i] = (scan[i] + prev_row[i]) & 0xFF
        elif filt == 3:
            for i in range(stride):
                left = scan[i - bpp] if i >= bpp else 0
                scan[i] = (scan[i] + ((left + prev_row[i]) >> 1)) & 0xFF
        elif filt == 4:
            for i in range(stride):
                left = scan[i - bpp] if i >= bpp else 0
                up = prev_row[i]
                up_left = prev_row[i - bpp] if i >= bpp else 0
                scan[i] = (scan[i] + _paeth(left, up, up_left)) & 0xFF
        prev_row = scan

        if y % step_y == 0:
            row_vals: list[float] = []
            for x in range(0, width, step_x):
                off = x * bpp
                if color_type in (0, 4):
                    lum = float(scan[off])
                else:
                    lum = 0.299 * scan[off] + 0.587 * scan[off + 1] + 0.114 * scan[off + 2]
                row_vals.append(lum)
            grid.append(row_vals)
    return width, height, grid


def parse_image_dimensions(data: bytes) -> tuple[int, int] | None:
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", data[16:24])
        return w, h
    if len(data) >= 4 and data[:2] == b"\xff\xd8":
        i = 2
        while i + 4 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                if i + 9 < len(data):
                    h, w = struct.unpack(">HH", data[i + 5 : i + 9])
                    return w, h
                return None
            if marker == 0xD9 or marker == 0xDA:
                break
            seg_len = struct.unpack(">H", data[i + 2 : i + 4])[0]
            if seg_len < 2:
                break
            i += 2 + seg_len
    return None


def decode_image_grayscale(data: bytes, max_dim: int = 160) -> tuple[int, int, list[list[float]], str] | None:
    """Decode PNG, JPEG, or WebP to a downsampled grayscale grid (0..255).

    Uses Pillow when installed (full JPEG/WebP/PNG support) and falls back cleanly
    to the built-in pure-Python PNG decoder when Pillow is absent.
    """
    if HAS_PILLOW and _PILImage is not None and len(data) >= 12:
        try:
            with _PILImage.open(io.BytesIO(data)) as img:
                orig_w, orig_h = img.size
                if orig_w <= 0 or orig_h <= 0:
                    return None
                gray = img.convert("L")
                scale = max(1.0, max(orig_w, orig_h) / float(max_dim))
                new_w = max(1, int(round(orig_w / scale)))
                new_h = max(1, int(round(orig_h / scale)))
                if new_w != orig_w or new_h != orig_h:
                    gray = gray.resize((new_w, new_h))
                pixel_getter = getattr(gray, "get_flattened_data", gray.getdata)
                pixels = list(pixel_getter())
                grid = [
                    [float(pixels[r * new_w + c]) for c in range(new_w)]
                    for r in range(new_h)
                ]
                return orig_w, orig_h, grid, "pillow_pixels"
        except Exception:
            pass

    png_dec = decode_png_grayscale(data, max_dim=max_dim)
    if png_dec is not None:
        w, h, grid = png_dec
        return w, h, grid, "png_pixels"
    return None


def analyze_image_quality(
    image_bytes: bytes | None,
    *,
    image_quality_hint: str | None = None,
    client_metrics: dict | None = None,
) -> ImageQualityReport:
    """Assess whether an image is readable before sending/scoring."""
    hint = (image_quality_hint or "").strip().lower()
    if hint in ("blurry", "poor_lighting", "distorted_angle", "occluded"):
        issues = {
            "blurry": "הצילום מטושטש מדי ולא ניתן להבחין בקווים בבירור. אנא צלם שוב בפוקוס יציב.",
            "poor_lighting": "התאורה חלשה או מסונוורת מדי ולא ניתן לקרוא את הצללים והקווים. אנא צלם שוב באור אחיד.",
            "distorted_angle": "הצילום מזווית חדה מדי שמעוותת פרופורציות ופרספקטיבה. אנא צלם שוב מלמעלה במקביל לדף.",
            "occluded": "חלק מהציור מוסתר (למשל על ידי היד או חפץ). הזז את היד וצלם שוב.",
        }
        return ImageQualityReport(
            status=hint,  # type: ignore[arg-type]
            is_readable=False,
            issue_he=issues[hint],
            metrics_source="explicit_hint",
        )
    if hint == "partial":
        return ImageQualityReport(
            status="partial",
            is_readable=True,
            issue_he="הציור נראה חלקי או בשלב התחלתי.",
            metrics_source="explicit_hint",
        )

    # Check client-provided Canvas metrics first (from real-time camera levels 2 & 3)
    if client_metrics:
        brightness = client_metrics.get("mean_brightness")
        sharpness = client_metrics.get("edge_energy")
        occluded_ratio = client_metrics.get("center_dark_ratio")
        if brightness is not None and (brightness < 35 or brightness > 248):
            return ImageQualityReport(
                status="poor_lighting",
                is_readable=False,
                mean_brightness=float(brightness),
                issue_he="התאורה בפריים כהה או מסנוורת מדי לניתוח אמין.",
                metrics_source="client_metrics",
            )
        if occluded_ratio is not None and occluded_ratio > 0.55:
            return ImageQualityReport(
                status="occluded",
                is_readable=False,
                center_dark_ratio=float(occluded_ratio),
                issue_he="זוהה כיסוי במרכז הדף (ייתכן שהיד מסתירה את הציור).",
                metrics_source="client_metrics",
            )
        if sharpness is not None and sharpness < 1.2:
            return ImageQualityReport(
                status="blurry",
                is_readable=False,
                edge_energy=float(sharpness),
                issue_he="הפריים מטושטש מדי או ריק מקווים ברורים.",
                metrics_source="client_metrics",
            )

    if not image_bytes:
        return ImageQualityReport(status="ok", is_readable=True, metrics_source="no_bytes")

    # Decode pixels (PNG, JPEG, WebP via Pillow; or built-in pure-Python PNG fallback)
    decoded = decode_image_grayscale(image_bytes)
    if decoded is not None:
        w, h, grid, metrics_source = decoded
        if w < 64 or h < 64:
            return ImageQualityReport(
                status="blurry",
                is_readable=False,
                width=w,
                height=h,
                issue_he="רזולוציית התמונה נמוכה מדי לניתוח ציור אמין. צלם שוב מקרוב יותר.",
                metrics_source=metrics_source,
            )
        aspect = max(w, h) / max(1, min(w, h))
        if aspect > 4.0:
            return ImageQualityReport(
                status="distorted_angle",
                is_readable=False,
                width=w,
                height=h,
                issue_he="יחס ממדי הצילום מעוות מאוד; צלם את הדף ישר מלמעלה.",
                metrics_source=metrics_source,
            )

        flat = [v for row in grid for v in row]
        n = max(1, len(flat))
        mean_lum = sum(flat) / n
        var = sum((v - mean_lum) ** 2 for v in flat) / n
        std = math.sqrt(var)

        # Edge gradient energy
        rows = len(grid)
        cols = len(grid[0]) if rows else 0
        grad_sum = 0.0
        grad_count = 0
        for r in range(rows - 1):
            for c in range(cols - 1):
                gx = abs(grid[r][c + 1] - grid[r][c])
                gy = abs(grid[r + 1][c] - grid[r][c])
                grad_sum += gx + gy
                grad_count += 1
        edge_energy = grad_sum / max(1, grad_count)

        # Center occlusion check (middle 50% very dark blob)
        r0, r1 = rows // 4, max(rows // 4 + 1, (3 * rows) // 4)
        c0, c1 = cols // 4, max(cols // 4 + 1, (3 * cols) // 4)
        center_pixels = [grid[r][c] for r in range(r0, r1) for c in range(c0, c1)]
        center_dark_ratio = sum(1 for v in center_pixels if v < 45.0) / max(1, len(center_pixels))

        if mean_lum < 32.0 or mean_lum > 252.5:
            return ImageQualityReport(
                status="poor_lighting",
                is_readable=False,
                width=w,
                height=h,
                mean_brightness=round(mean_lum, 2),
                contrast_std=round(std, 2),
                edge_energy=round(edge_energy, 2),
                center_dark_ratio=round(center_dark_ratio, 3),
                issue_he="הצילום כהה מדי או בהיר/ריק מדי ולא ניתן להבחין בציור. שפר תאורה וצלם שוב.",
                metrics_source=metrics_source,
            )
        if center_dark_ratio > 0.65 and mean_lum > 70.0:
            return ImageQualityReport(
                status="occluded",
                is_readable=False,
                width=w,
                height=h,
                mean_brightness=round(mean_lum, 2),
                contrast_std=round(std, 2),
                edge_energy=round(edge_energy, 2),
                center_dark_ratio=round(center_dark_ratio, 3),
                issue_he="מרכז הדף מוסתר (למשל על ידי היד). פנה את שדה הראייה וצלם שוב.",
                metrics_source=metrics_source,
            )
        if std < 3.5 or edge_energy < 0.8:
            return ImageQualityReport(
                status="blurry",
                is_readable=False,
                width=w,
                height=h,
                mean_brightness=round(mean_lum, 2),
                contrast_std=round(std, 2),
                edge_energy=round(edge_energy, 2),
                center_dark_ratio=round(center_dark_ratio, 3),
                issue_he="הצילום מטושטש מדי או חסר קווים ברורים לניתוח אמין. צלם שוב בפוקוס חד.",
                metrics_source=metrics_source,
            )
        return ImageQualityReport(
            status="ok",
            is_readable=True,
            width=w,
            height=h,
            mean_brightness=round(mean_lum, 2),
            contrast_std=round(std, 2),
            edge_energy=round(edge_energy, 2),
            center_dark_ratio=round(center_dark_ratio, 3),
            metrics_source=metrics_source,
        )

    dims = parse_image_dimensions(image_bytes)
    if dims is not None:
        w, h = dims
        if w < 64 or h < 64:
            return ImageQualityReport(
                status="blurry",
                is_readable=False,
                width=w,
                height=h,
                issue_he="רזולוציית התמונה נמוכה מדי לניתוח ציור.",
                metrics_source="header_only",
            )
        return ImageQualityReport(status="ok", is_readable=True, width=w, height=h, metrics_source="header_only")

    return ImageQualityReport(status="ok", is_readable=True, metrics_source="unparsed_bytes")


def compute_frame_fingerprint(image_bytes: bytes) -> str:
    return hashlib.sha256(image_bytes).hexdigest()[:16]


def compute_frame_change_score(prev_bytes: bytes | None, curr_bytes: bytes) -> float:
    """Return normalized visual change magnitude in [0.0, 1.0].

    Uses decoded grayscale pixel MAD when both frames are PNGs; otherwise falls back
    to deterministic byte-block diff so non-PNG frames are still meaningfully compared.
    """
    if prev_bytes is None:
        return 1.0
    if prev_bytes == curr_bytes:
        return 0.0

    dec_prev = decode_image_grayscale(prev_bytes, max_dim=48)
    dec_curr = decode_image_grayscale(curr_bytes, max_dim=48)
    if dec_prev is not None and dec_curr is not None:
        _, _, g1, _ = dec_prev
        _, _, g2, _ = dec_curr
        rows = min(len(g1), len(g2))
        cols = min(len(g1[0]) if rows else 0, len(g2[0]) if rows else 0)
        if rows > 0 and cols > 0:
            diff_sum = 0.0
            changed_cells = 0
            total = rows * cols
            for r in range(rows):
                for c in range(cols):
                    d = abs(g1[r][c] - g2[r][c])
                    diff_sum += d
                    if d > 18.0:
                        changed_cells += 1
            mad_norm = (diff_sum / total) / 255.0
            ratio_changed = changed_cells / total
            return round(min(1.0, max(mad_norm * 2.5, ratio_changed)), 4)

    # Fallback deterministic byte comparison
    min_len = min(len(prev_bytes), len(curr_bytes))
    max_len = max(len(prev_bytes), len(curr_bytes), 1)
    sample_step = max(1, min_len // 1024)
    diffs = sum(1 for i in range(0, min_len, sample_step) if prev_bytes[i] != curr_bytes[i])
    sampled = max(1, len(range(0, min_len, sample_step)))
    len_delta = abs(len(prev_bytes) - len(curr_bytes)) / max_len
    return round(min(1.0, max(diffs / sampled, len_delta)), 4)
