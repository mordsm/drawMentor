from __future__ import annotations

import math
from typing import Any

from drawmentor.schemas.assessment import VisualFinding
from drawmentor.skill_graph import normalize_skill_id


def _lerp(p1: tuple[float, float], p2: tuple[float, float], t: float) -> tuple[float, float]:
    return (round(p1[0] + (p2[0] - p1[0]) * t, 2), round(p1[1] + (p2[1] - p1[1]) * t, 2))


def generate_perspective_1pt_svg(
    *,
    width: int = 360,
    height: int = 220,
    horizon_y: float = 82.0,
    vp_x: float = 180.0,
) -> dict[str, Any]:
    """Exact 1-point perspective geometric SVG where ALL depth edges converge to (vp_x, horizon_y)."""
    vp = (vp_x, horizon_y)
    # Front face of cube below and left of VP
    f_tl = (70.0, 122.0)
    f_tr = (146.0, 122.0)
    f_br = (146.0, 188.0)
    f_bl = (70.0, 188.0)
    depth_t = 0.38
    b_tl = _lerp(f_tl, vp, depth_t)
    b_tr = _lerp(f_tr, vp, depth_t)
    b_br = _lerp(f_br, vp, depth_t)

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="1-Point Perspective Geometric Demo">
  <rect x="0" y="0" width="{width}" height="{height}" fill="#faf8f3" rx="10" />
  <!-- Horizon line -->
  <line x1="16" y1="{horizon_y}" x2="{width - 16}" y2="{horizon_y}" stroke="#256f68" stroke-width="1.5" stroke-dasharray="6 4" data-guide="horizon" />
  <text x="{width - 22}" y="{horizon_y - 6}" font-size="11" fill="#256f68" text-anchor="end">קו אופק</text>
  <!-- Convergence guide rays to exact VP -->
  <line x1="{f_tl[0]}" y1="{f_tl[1]}" x2="{vp[0]}" y2="{vp[1]}" stroke="#b65b33" stroke-width="1" stroke-dasharray="3 3" data-guide="vp-ray" />
  <line x1="{f_tr[0]}" y1="{f_tr[1]}" x2="{vp[0]}" y2="{vp[1]}" stroke="#b65b33" stroke-width="1" stroke-dasharray="3 3" data-guide="vp-ray" />
  <line x1="{f_br[0]}" y1="{f_br[1]}" x2="{vp[0]}" y2="{vp[1]}" stroke="#b65b33" stroke-width="1" stroke-dasharray="3 3" data-guide="vp-ray" />
  <!-- Top face -->
  <polygon points="{f_tl[0]},{f_tl[1]} {f_tr[0]},{f_tr[1]} {b_tr[0]},{b_tr[1]} {b_tl[0]},{b_tl[1]}" fill="#e9e2d2" stroke="#1f2937" stroke-width="2" />
  <!-- Right face -->
  <polygon points="{f_tr[0]},{f_tr[1]} {b_tr[0]},{b_tr[1]} {b_br[0]},{b_br[1]} {f_br[0]},{f_br[1]}" fill="#d6cbb6" stroke="#1f2937" stroke-width="2" />
  <!-- Front face -->
  <polygon points="{f_tl[0]},{f_tl[1]} {f_tr[0]},{f_tr[1]} {f_br[0]},{f_br[1]} {f_bl[0]},{f_bl[1]}" fill="#f4efe4" stroke="#1f2937" stroke-width="2.4" />
  <!-- Vanishing point marker -->
  <circle cx="{vp[0]}" cy="{vp[1]}" r="5" fill="#b65b33" data-vp="VP1" />
  <text x="{vp[0]}" y="{vp[1] - 10}" font-size="11" font-weight="bold" fill="#b65b33" text-anchor="middle">נקודת מגוז (VP1)</text>
</svg>'''

    return {
        "svg": svg,
        "geometry": {
            "type": "perspective_1pt",
            "horizon_y": horizon_y,
            "vanishing_points": [{"id": "VP1", "x": vp[0], "y": vp[1]}],
            "front_face": [f_tl, f_tr, f_br, f_bl],
            "back_points": [b_tl, b_tr, b_br],
        },
    }


def generate_perspective_2pt_svg(
    *,
    width: int = 360,
    height: int = 220,
    horizon_y: float = 88.0,
) -> dict[str, Any]:
    """Exact 2-point perspective geometric SVG with VP1 (left) and VP2 (right) on one horizon line."""
    vp1 = (32.0, horizon_y)
    vp2 = (328.0, horizon_y)
    # Front vertical edge
    top_c = (180.0, 118.0)
    bot_c = (180.0, 186.0)
    t_l = 0.42
    t_r = 0.42
    top_l = _lerp(top_c, vp1, t_l)
    bot_l = _lerp(bot_c, vp1, t_l)
    top_r = _lerp(top_c, vp2, t_r)
    bot_r = _lerp(bot_c, vp2, t_r)
    # Back top corner = exact intersection of (top_l -> vp2) and (top_r -> vp1)
    back_top = _line_intersection(top_l, vp2, top_r, vp1)

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="2-Point Perspective Geometric Demo">
  <rect x="0" y="0" width="{width}" height="{height}" fill="#faf8f3" rx="10" />
  <line x1="12" y1="{horizon_y}" x2="{width - 12}" y2="{horizon_y}" stroke="#256f68" stroke-width="1.5" stroke-dasharray="6 4" data-guide="horizon" />
  <!-- Rays to VP1 and VP2 -->
  <line x1="{top_c[0]}" y1="{top_c[1]}" x2="{vp1[0]}" y2="{vp1[1]}" stroke="#b65b33" stroke-width="1" stroke-dasharray="3 3" data-guide="vp1-ray" />
  <line x1="{bot_c[0]}" y1="{bot_c[1]}" x2="{vp1[0]}" y2="{vp1[1]}" stroke="#b65b33" stroke-width="1" stroke-dasharray="3 3" data-guide="vp1-ray" />
  <line x1="{top_c[0]}" y1="{top_c[1]}" x2="{vp2[0]}" y2="{vp2[1]}" stroke="#256f68" stroke-width="1" stroke-dasharray="3 3" data-guide="vp2-ray" />
  <line x1="{bot_c[0]}" y1="{bot_c[1]}" x2="{vp2[0]}" y2="{vp2[1]}" stroke="#256f68" stroke-width="1" stroke-dasharray="3 3" data-guide="vp2-ray" />
  <!-- Top face -->
  <polygon points="{top_c[0]},{top_c[1]} {top_r[0]},{top_r[1]} {back_top[0]},{back_top[1]} {top_l[0]},{top_l[1]}" fill="#efe9dc" stroke="#1f2937" stroke-width="2" />
  <!-- Left face -->
  <polygon points="{top_c[0]},{top_c[1]} {top_l[0]},{top_l[1]} {bot_l[0]},{bot_l[1]} {bot_c[0]},{bot_c[1]}" fill="#e4dac7" stroke="#1f2937" stroke-width="2" />
  <!-- Right face -->
  <polygon points="{top_c[0]},{top_c[1]} {top_r[0]},{top_r[1]} {bot_r[0]},{bot_r[1]} {bot_c[0]},{bot_c[1]}" fill="#cfc3ad" stroke="#1f2937" stroke-width="2" />
  <!-- Vertical guides check -->
  <line x1="{top_c[0]}" y1="{top_c[1]}" x2="{bot_c[0]}" y2="{bot_c[1]}" stroke="#1f2937" stroke-width="2.6" />
  <circle cx="{vp1[0]}" cy="{vp1[1]}" r="4.5" fill="#b65b33" data-vp="VP1" />
  <circle cx="{vp2[0]}" cy="{vp2[1]}" r="4.5" fill="#256f68" data-vp="VP2" />
  <text x="{vp1[0]}" y="{vp1[1] - 10}" font-size="10" font-weight="bold" fill="#b65b33" text-anchor="middle">VP1</text>
  <text x="{vp2[0]}" y="{vp2[1] - 10}" font-size="10" font-weight="bold" fill="#256f68" text-anchor="middle">VP2</text>
</svg>'''

    return {
        "svg": svg,
        "geometry": {
            "type": "perspective_2pt",
            "horizon_y": horizon_y,
            "vanishing_points": [
                {"id": "VP1", "x": vp1[0], "y": vp1[1]},
                {"id": "VP2", "x": vp2[0], "y": vp2[1]},
            ],
            "back_top": back_top,
        },
    }


def generate_perspective_3pt_svg(*, width: int = 360, height: int = 230) -> dict[str, Any]:
    """Exact 3-point perspective (bird's-eye view) with VP1, VP2 on horizon and VP3 below."""
    horizon_y = 48.0
    vp1 = (30.0, horizon_y)
    vp2 = (330.0, horizon_y)
    vp3 = (180.0, 222.0)

    top_c = (180.0, 88.0)
    bot_c = _lerp(top_c, vp3, 0.56)
    top_l = _lerp(top_c, vp1, 0.40)
    top_r = _lerp(top_c, vp2, 0.40)
    back_top = _line_intersection(top_l, vp2, top_r, vp1)
    bot_l = _line_intersection(top_l, vp3, bot_c, vp1)
    bot_r = _line_intersection(top_r, vp3, bot_c, vp2)

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="3-Point Perspective Geometric Demo">
  <rect x="0" y="0" width="{width}" height="{height}" fill="#faf8f3" rx="10" />
  <line x1="12" y1="{horizon_y}" x2="{width - 12}" y2="{horizon_y}" stroke="#256f68" stroke-width="1.4" stroke-dasharray="6 4" data-guide="horizon" />
  <!-- Rays to VP1, VP2, VP3 -->
  <line x1="{top_c[0]}" y1="{top_c[1]}" x2="{vp1[0]}" y2="{vp1[1]}" stroke="#b65b33" stroke-width="1" stroke-dasharray="3 3" />
  <line x1="{top_c[0]}" y1="{top_c[1]}" x2="{vp2[0]}" y2="{vp2[1]}" stroke="#256f68" stroke-width="1" stroke-dasharray="3 3" />
  <line x1="{top_l[0]}" y1="{top_l[1]}" x2="{vp3[0]}" y2="{vp3[1]}" stroke="#6b46c1" stroke-width="1" stroke-dasharray="3 3" />
  <line x1="{top_c[0]}" y1="{top_c[1]}" x2="{vp3[0]}" y2="{vp3[1]}" stroke="#6b46c1" stroke-width="1" stroke-dasharray="3 3" />
  <line x1="{top_r[0]}" y1="{top_r[1]}" x2="{vp3[0]}" y2="{vp3[1]}" stroke="#6b46c1" stroke-width="1" stroke-dasharray="3 3" />
  <polygon points="{top_c[0]},{top_c[1]} {top_r[0]},{top_r[1]} {back_top[0]},{back_top[1]} {top_l[0]},{top_l[1]}" fill="#f1eadb" stroke="#1f2937" stroke-width="2" />
  <polygon points="{top_c[0]},{top_c[1]} {top_l[0]},{top_l[1]} {bot_l[0]},{bot_l[1]} {bot_c[0]},{bot_c[1]}" fill="#e1d6c1" stroke="#1f2937" stroke-width="2" />
  <polygon points="{top_c[0]},{top_c[1]} {top_r[0]},{top_r[1]} {bot_r[0]},{bot_r[1]} {bot_c[0]},{bot_c[1]}" fill="#cbbda6" stroke="#1f2937" stroke-width="2" />
  <circle cx="{vp1[0]}" cy="{vp1[1]}" r="4.5" fill="#b65b33" data-vp="VP1" />
  <circle cx="{vp2[0]}" cy="{vp2[1]}" r="4.5" fill="#256f68" data-vp="VP2" />
  <circle cx="{vp3[0]}" cy="{vp3[1]}" r="4.5" fill="#6b46c1" data-vp="VP3" />
  <text x="{vp1[0]}" y="{vp1[1] - 8}" font-size="10" fill="#b65b33" text-anchor="middle">VP1</text>
  <text x="{vp2[0]}" y="{vp2[1] - 8}" font-size="10" fill="#256f68" text-anchor="middle">VP2</text>
  <text x="{vp3[0] + 18}" y="{vp3[1] - 2}" font-size="10" fill="#6b46c1">VP3</text>
</svg>'''

    return {
        "svg": svg,
        "geometry": {
            "type": "perspective_3pt",
            "horizon_y": horizon_y,
            "vanishing_points": [
                {"id": "VP1", "x": vp1[0], "y": vp1[1]},
                {"id": "VP2", "x": vp2[0], "y": vp2[1]},
                {"id": "VP3", "x": vp3[0], "y": vp3[1]},
            ],
        },
    }


def generate_light_shadow_svg(light_source_position: str | None = None) -> dict[str, Any]:
    """Exact single-light-source directional vector + 3-value cube + physically consistent cast shadow."""
    light_text = (light_source_position or "upper left front").lower()
    from_right = any(w in light_text for w in ("right", "ימין", "ימנית"))

    if from_right:
        lamp = (310, 34)
        ray_end = (242, 82)
        left_fill = "#7d776c"   # shadow side (away from right light)
        right_fill = "#ebe5d8"  # mid-lit side (facing right light)
        top_fill = "#faf7f0"    # brightest top face
        cast_poly = "128,178 46,192 84,154 128,154"
        shadow_dir = "left"
    else:
        lamp = (50, 34)
        ray_end = (118, 82)
        left_fill = "#ebe5d8"   # mid-lit side (facing left light)
        right_fill = "#7d776c"  # shadow side (away from left light)
        top_fill = "#faf7f0"    # brightest top face
        cast_poly = "232,178 314,192 276,154 232,154"
        shadow_dir = "right"

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220" role="img" aria-label="Single Light Source and Shadow Planes">
  <rect x="0" y="0" width="360" height="220" fill="#faf8f3" rx="10" />
  <defs>
    <marker id="light-arrow" markerWidth="7" markerHeight="7" refX="5" refY="3.5" orient="auto">
      <path d="M0,0 L7,3.5 L0,7 z" fill="#d97706" />
    </marker>
  </defs>
  <!-- Cast shadow away from light -->
  <polygon points="{cast_poly}" fill="rgba(31,41,55,0.28)" data-shadow-direction="{shadow_dir}" />
  <!-- Top face -->
  <polygon points="180,76 232,102 180,128 128,102" fill="{top_fill}" stroke="#1f2937" stroke-width="2" />
  <!-- Left face -->
  <polygon points="128,102 180,128 180,192 128,166" fill="{left_fill}" stroke="#1f2937" stroke-width="2" />
  <!-- Right face -->
  <polygon points="180,128 232,102 232,166 180,192" fill="{right_fill}" stroke="#1f2937" stroke-width="2" />
  <!-- Light source + ray -->
  <circle cx="{lamp[0]}" cy="{lamp[1]}" r="12" fill="#fbbf24" stroke="#d97706" stroke-width="2" data-light-origin="{ 'right' if from_right else 'left' }" />
  <line x1="{lamp[0]}" y1="{lamp[1] + 12}" x2="{ray_end[0]}" y2="{ray_end[1]}" stroke="#d97706" stroke-width="2.5" marker-end="url(#light-arrow)" />
  <text x="180" y="210" font-size="11" fill="#374151" text-anchor="middle">מקור אור יחיד: אור (עליון) · חצי-טון · צל עצמי · צל מוטל</text>
</svg>'''

    return {
        "svg": svg,
        "geometry": {
            "type": "light_and_shadow",
            "light_origin": "right" if from_right else "left",
            "cast_shadow_direction": shadow_dir,
        },
    }


def generate_proportion_grid_svg(*, ratio_label: str = "2:3") -> dict[str, Any]:
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220" role="img" aria-label="Proportion Ratio Bounding Box">
  <rect x="0" y="0" width="360" height="220" fill="#faf8f3" rx="10" />
  <!-- Bounding box 100x150 (exact 2:3 ratio) -->
  <rect x="130" y="34" width="100" height="150" fill="#f3eee3" stroke="#256f68" stroke-width="1.8" stroke-dasharray="5 3" data-ratio="2:3" />
  <!-- Center axis -->
  <line x1="180" y1="24" x2="180" y2="194" stroke="#b65b33" stroke-width="1.2" stroke-dasharray="3 3" />
  <!-- Horizontal thirds -->
  <line x1="124" y1="84" x2="236" y2="84" stroke="#256f68" stroke-width="1" stroke-dasharray="2 3" />
  <line x1="124" y1="134" x2="236" y2="134" stroke="#256f68" stroke-width="1" stroke-dasharray="2 3" />
  <!-- Cup silhouette inside exact ratio box -->
  <ellipse cx="180" cy="48" rx="44" ry="12" fill="none" stroke="#1f2937" stroke-width="2.2" />
  <path d="M136,48 L142,172 Q180,186 218,172 L224,48" fill="none" stroke="#1f2937" stroke-width="2.2" />
  <!-- Dimension callouts -->
  <line x1="130" y1="202" x2="230" y2="202" stroke="#1f2937" stroke-width="1.4" />
  <text x="180" y="216" font-size="11" fill="#1f2937" text-anchor="middle">רוחב : גובה = {ratio_label}</text>
</svg>'''
    return {"svg": svg, "geometry": {"type": "proportion_grid", "box_width": 100, "box_height": 150, "ratio": ratio_label}}


def generate_line_control_svg() -> dict[str, Any]:
    svg = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220" role="img" aria-label="Line Control Ghosting Comparison">
  <rect x="0" y="0" width="360" height="220" fill="#faf8f3" rx="10" />
  <!-- Mistake: hairy segmented line -->
  <text x="340" y="34" font-size="11" font-weight="bold" fill="#b91c1c" text-anchor="end">שגיאה: קו פרוותי קטוע</text>
  <path d="M50,56 L92,51 M85,59 L136,53 M128,60 L185,52 M176,58 L240,54 M232,60 L306,55" stroke="#b91c1c" stroke-width="2" fill="none" />
  <!-- Fix: 2 points + ghosting + single confident stroke -->
  <text x="340" y="122" font-size="11" font-weight="bold" fill="#256f68" text-anchor="end">תיקון: 2 נקודות + Ghosting + קו רציף אחד</text>
  <line x1="50" y1="154" x2="306" y2="154" stroke="#9ca3af" stroke-width="1" stroke-dasharray="4 4" />
  <line x1="50" y1="154" x2="306" y2="154" stroke="#1f2937" stroke-width="2.4" />
  <circle cx="50" cy="154" r="4.5" fill="#256f68" />
  <circle cx="306" cy="154" r="4.5" fill="#b65b33" />
  <text x="50" y="176" font-size="10" fill="#256f68" text-anchor="middle">התחלה</text>
  <text x="306" y="176" font-size="10" fill="#b65b33" text-anchor="middle">נקודת מבט/יעד</text>
</svg>'''
    return {"svg": svg, "geometry": {"type": "line_control", "start": [50, 154], "end": [306, 154]}}


def generate_basic_shapes_svg() -> dict[str, Any]:
    svg = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220" role="img" aria-label="Basic Shapes Axis and Ellipses">
  <rect x="0" y="0" width="360" height="220" fill="#faf8f3" rx="10" />
  <!-- Center symmetry axis -->
  <line x1="180" y1="22" x2="180" y2="198" stroke="#256f68" stroke-width="1.4" stroke-dasharray="5 3" />
  <!-- Horizontal major axes -->
  <line x1="112" y1="58" x2="248" y2="58" stroke="#b65b33" stroke-width="1" stroke-dasharray="3 3" />
  <line x1="112" y1="164" x2="248" y2="164" stroke="#b65b33" stroke-width="1" stroke-dasharray="3 3" />
  <!-- Cylinder top and bottom ellipses -->
  <ellipse cx="180" cy="58" rx="56" ry="18" fill="#efe9dc" stroke="#1f2937" stroke-width="2.2" />
  <ellipse cx="180" cy="164" rx="56" ry="22" fill="none" stroke="#9ca3af" stroke-width="1.4" stroke-dasharray="4 3" />
  <path d="M124,164 A56,22 0 0,0 236,164" fill="none" stroke="#1f2937" stroke-width="2.2" />
  <line x1="124" y1="58" x2="124" y2="164" stroke="#1f2937" stroke-width="2.2" />
  <line x1="236" y1="58" x2="236" y2="164" stroke="#1f2937" stroke-width="2.2" />
  <text x="180" y="210" font-size="11" fill="#374151" text-anchor="middle">ציר סימטריה + אליפסה עליונה צרה יותר מהתחתונה</text>
</svg>'''
    return {"svg": svg, "geometry": {"type": "basic_shapes", "center_axis_x": 180}}


def generate_evidence_overlay_svg(
    findings: list[VisualFinding],
    *,
    light_source_position: str | None = None,
) -> dict[str, Any]:
    """Generate transparent 0..100 SVG overlay marking ONLY findings that have verified region coordinates."""
    markers: list[str] = []
    verified_regions: list[dict[str, Any]] = []
    for idx, finding in enumerate(findings):
        if finding.region is None:
            continue
        x = round(finding.region.x * 100, 2)
        y = round(finding.region.y * 100, 2)
        w = round(finding.region.width * 100, 2)
        h = round(finding.region.height * 100, 2)
        color = "#b65b33" if finding.severity in ("medium", "high") else "#256f68"
        markers.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{color}" '
            f'stroke-width="1.2" stroke-dasharray="2.5 1.5" rx="1.5" data-finding-id="{finding.finding_id}" />'
        )
        markers.append(
            f'<circle cx="{round(x + w / 2, 2)}" cy="{round(y + h / 2, 2)}" r="2.2" fill="{color}" />'
        )
        verified_regions.append(
            {
                "finding_id": finding.finding_id,
                "category": finding.category,
                "severity": finding.severity,
                "x": finding.region.x,
                "y": finding.region.y,
                "width": finding.region.width,
                "height": finding.region.height,
            }
        )

    light_arrow = ""
    if light_source_position:
        lower = light_source_position.lower()
        if any(w in lower for w in ("right", "ימין", "ימנית")):
            light_arrow = '<line x1="92" y1="10" x2="74" y2="26" stroke="#d97706" stroke-width="1.8" data-guide="light-vector" />'
        else:
            light_arrow = '<line x1="8" y1="10" x2="26" y2="26" stroke="#d97706" stroke-width="1.8" data-guide="light-vector" />'

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" aria-label="Evidence-backed Region Overlay">'
        + light_arrow
        + "".join(markers)
        + "</svg>"
    )
    return {
        "overlay_svg": svg,
        "verified_regions_count": len(verified_regions),
        "verified_regions": verified_regions,
    }


def _build_progressive_stages(
    canon_skill: str,
    final_svg: str,
    *,
    light_source_position: str | None = None,
) -> list[dict[str, Any]]:
    """Return 3 progressive geometric SVG stages (1: guides, 2: construction skeleton, 3: final)."""
    if canon_skill == "perspective.two_point":
        s1 = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220"><rect width="360" height="220" fill="#faf8f3" rx="10"/><line x1="12" y1="88" x2="348" y2="88" stroke="#256f68" stroke-width="1.6" stroke-dasharray="6 4"/><circle cx="32" cy="88" r="5" fill="#b65b33"/><circle cx="328" cy="88" r="5" fill="#256f68"/><line x1="180" y1="118" x2="180" y2="186" stroke="#1f2937" stroke-width="2.4"/><text x="180" y="208" font-size="11" fill="#374151" text-anchor="middle">שלב 1: קו אופק + VP1/VP2 + אנך קדמי אחד</text></svg>'''
        s2 = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220"><rect width="360" height="220" fill="#faf8f3" rx="10"/><line x1="12" y1="88" x2="348" y2="88" stroke="#256f68" stroke-width="1.4" stroke-dasharray="6 4"/><line x1="180" y1="118" x2="32" y2="88" stroke="#b65b33" stroke-width="1.2" stroke-dasharray="3 3"/><line x1="180" y1="186" x2="32" y2="88" stroke="#b65b33" stroke-width="1.2" stroke-dasharray="3 3"/><line x1="180" y1="118" x2="328" y2="88" stroke="#256f68" stroke-width="1.2" stroke-dasharray="3 3"/><line x1="180" y1="186" x2="328" y2="88" stroke="#256f68" stroke-width="1.2" stroke-dasharray="3 3"/><line x1="118" y1="105" x2="118" y2="145" stroke="#1f2937" stroke-width="1.8"/><line x1="242" y1="105" x2="242" y2="145" stroke="#1f2937" stroke-width="1.8"/><line x1="180" y1="118" x2="180" y2="186" stroke="#1f2937" stroke-width="2.4"/><text x="180" y="208" font-size="11" fill="#374151" text-anchor="middle">שלב 2: קרני התכנסות לשתי הנקודות וסגירת אנכים</text></svg>'''
    elif canon_skill == "perspective.three_point":
        s1 = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 230" width="360" height="230"><rect width="360" height="230" fill="#faf8f3" rx="10"/><line x1="12" y1="48" x2="348" y2="48" stroke="#256f68" stroke-width="1.5" stroke-dasharray="6 4"/><circle cx="30" cy="48" r="4.5" fill="#b65b33"/><circle cx="330" cy="48" r="4.5" fill="#256f68"/><circle cx="180" cy="222" r="4.5" fill="#6b46c1"/><text x="180" y="130" font-size="11" fill="#374151" text-anchor="middle">שלב 1: קו אופק גבוה + VP1, VP2 + VP3 בתחתית</text></svg>'''
        s2 = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 230" width="360" height="230"><rect width="360" height="230" fill="#faf8f3" rx="10"/><line x1="12" y1="48" x2="348" y2="48" stroke="#256f68" stroke-width="1.4" stroke-dasharray="6 4"/><line x1="180" y1="88" x2="30" y2="48" stroke="#b65b33" stroke-width="1.1" stroke-dasharray="3 3"/><line x1="180" y1="88" x2="330" y2="48" stroke="#256f68" stroke-width="1.1" stroke-dasharray="3 3"/><line x1="180" y1="88" x2="180" y2="222" stroke="#6b46c1" stroke-width="1.3" stroke-dasharray="3 3"/><line x1="120" y1="72" x2="180" y2="222" stroke="#6b46c1" stroke-width="1.1" stroke-dasharray="3 3"/><line x1="240" y1="72" x2="180" y2="222" stroke="#6b46c1" stroke-width="1.1" stroke-dasharray="3 3"/><text x="180" y="210" font-size="11" fill="#374151" text-anchor="middle">שלב 2: הובלת כל האנכים להתכנסות אחידה ב-VP3</text></svg>'''
    elif canon_skill in ("perspective", "perspective.one_point"):
        s1 = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220"><rect width="360" height="220" fill="#faf8f3" rx="10"/><line x1="16" y1="82" x2="344" y2="82" stroke="#256f68" stroke-width="1.6" stroke-dasharray="6 4"/><circle cx="180" cy="82" r="5" fill="#b65b33"/><rect x="70" y="122" width="76" height="66" fill="none" stroke="#1f2937" stroke-width="2.2"/><text x="180" y="208" font-size="11" fill="#374151" text-anchor="middle">שלב 1: קו אופק + נקודת מגוז (VP1) + פאה קדמית ישרה</text></svg>'''
        s2 = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220"><rect width="360" height="220" fill="#faf8f3" rx="10"/><line x1="16" y1="82" x2="344" y2="82" stroke="#256f68" stroke-width="1.4" stroke-dasharray="6 4"/><line x1="70" y1="122" x2="180" y2="82" stroke="#b65b33" stroke-width="1.2" stroke-dasharray="3 3"/><line x1="146" y1="122" x2="180" y2="82" stroke="#b65b33" stroke-width="1.2" stroke-dasharray="3 3"/><line x1="146" y1="188" x2="180" y2="82" stroke="#b65b33" stroke-width="1.2" stroke-dasharray="3 3"/><rect x="70" y="122" width="76" height="66" fill="none" stroke="#1f2937" stroke-width="2.2"/><circle cx="180" cy="82" r="5" fill="#b65b33"/><text x="180" y="208" font-size="11" fill="#374151" text-anchor="middle">שלב 2: חיבור כל הפינות בקווי עזר בהירים אל VP1</text></svg>'''
    elif canon_skill == "light_and_shadow":
        from_right = any(w in (light_source_position or "").lower() for w in ("right", "ימין", "ימנית"))
        lx = 310 if from_right else 50
        rx = 242 if from_right else 118
        s1 = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220"><rect width="360" height="220" fill="#faf8f3" rx="10"/><circle cx="{lx}" cy="34" r="11" fill="#fbbf24" stroke="#d97706" stroke-width="2"/><line x1="{lx}" y1="46" x2="{rx}" y2="82" stroke="#d97706" stroke-width="2.5"/><polygon points="180,76 232,102 180,128 128,102" fill="none" stroke="#1f2937" stroke-width="1.8"/><polygon points="128,102 180,128 180,192 128,166" fill="none" stroke="#1f2937" stroke-width="1.8"/><polygon points="180,128 232,102 232,166 180,192" fill="none" stroke="#1f2937" stroke-width="1.8"/><text x="180" y="210" font-size="11" fill="#374151" text-anchor="middle">שלב 1: קביעת חץ מקור אור יחיד לפני כל הצללה</text></svg>'''
        s2 = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220"><rect width="360" height="220" fill="#faf8f3" rx="10"/><circle cx="{lx}" cy="34" r="11" fill="#fbbf24" stroke="#d97706" stroke-width="2"/><polygon points="180,76 232,102 180,128 128,102" fill="#faf7f0" stroke="#1f2937" stroke-width="1.8"/><polygon points="128,102 180,128 180,192 128,166" fill="{'#8b857a' if from_right else '#faf7f0'}" stroke="#1f2937" stroke-width="1.8"/><polygon points="180,128 232,102 232,166 180,192" fill="{'#faf7f0' if from_right else '#8b857a'}" stroke="#1f2937" stroke-width="1.8"/><text x="180" y="210" font-size="11" fill="#374151" text-anchor="middle">שלב 2: הפרדה ברורה ל-2 משפחות בלבד (מואר מול צל עצמי)</text></svg>'''
    elif canon_skill in ("proportion", "composition", "observation"):
        s1 = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220"><rect width="360" height="220" fill="#faf8f3" rx="10"/><rect x="130" y="34" width="100" height="150" fill="#f3eee3" stroke="#256f68" stroke-width="2" stroke-dasharray="5 3"/><line x1="180" y1="24" x2="180" y2="194" stroke="#b65b33" stroke-width="1.4" stroke-dasharray="3 3"/><text x="180" y="212" font-size="11" fill="#374151" text-anchor="middle">שלב 1: תיבת מעטפת ביחס גובה-רוחב וציר מרכזי בלבד</text></svg>'''
        s2 = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220"><rect width="360" height="220" fill="#faf8f3" rx="10"/><rect x="130" y="34" width="100" height="150" fill="#f3eee3" stroke="#256f68" stroke-width="1.5" stroke-dasharray="5 3"/><line x1="124" y1="84" x2="236" y2="84" stroke="#256f68" stroke-width="1.2" stroke-dasharray="2 3"/><line x1="124" y1="134" x2="236" y2="134" stroke="#256f68" stroke-width="1.2" stroke-dasharray="2 3"/><ellipse cx="180" cy="48" rx="44" ry="12" fill="none" stroke="#9ca3af" stroke-width="1.8"/><text x="180" y="212" font-size="11" fill="#374151" text-anchor="middle">שלב 2: חלוקה לשלישים וסימון נקודות מפתח לפני מתאר</text></svg>'''
    else:
        s1 = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220"><rect width="360" height="220" fill="#faf8f3" rx="10"/><circle cx="50" cy="110" r="5" fill="#256f68"/><circle cx="310" cy="110" r="5" fill="#b65b33"/><text x="180" y="190" font-size="11" fill="#374151" text-anchor="middle">שלב 1: סימון שתי נקודות יעד ברורות לפני מתיחת הקו</text></svg>'''
        s2 = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="360" height="220"><rect width="360" height="220" fill="#faf8f3" rx="10"/><line x1="50" y1="110" x2="310" y2="110" stroke="#9ca3af" stroke-width="1.4" stroke-dasharray="5 4"/><circle cx="50" cy="110" r="5" fill="#256f68"/><circle cx="310" cy="110" r="5" fill="#b65b33"/><text x="180" y="190" font-size="11" fill="#374151" text-anchor="middle">שלב 2: תרגול תנועת Ghosting פעמיים באוויר מעל הקו</text></svg>'''

    return [
        {"stage_number": 1, "title_he": "שלב 1: קווי עזר וצירים", "svg": s1},
        {"stage_number": 2, "title_he": "שלב 2: בניית שלד ראשוני", "svg": s2},
        {"stage_number": 3, "title_he": "שלב 3: תוצר גאומטרי מאומת", "svg": final_svg},
    ]


def build_skill_demonstration(
    skill_id: str,
    *,
    light_source_position: str | None = None,
    findings: list[VisualFinding] | None = None,
) -> dict[str, Any]:
    """Build exact geometric SVG demonstration + 3 progressive stages + evidence overlay."""
    canon = normalize_skill_id(skill_id)
    if canon == "perspective.two_point":
        demo = generate_perspective_2pt_svg()
        title_he = "הדגמה גאומטרית: שתי נקודות מגוז (2-Point Perspective)"
    elif canon == "perspective.three_point":
        demo = generate_perspective_3pt_svg()
        title_he = "הדגמה גאומטרית: שלוש נקודות מגוז (3-Point Perspective)"
    elif canon in ("perspective", "perspective.one_point"):
        demo = generate_perspective_1pt_svg()
        title_he = "הדגמה גאומטרית: נקודת מגוז אחת וקו אופק"
    elif canon == "light_and_shadow":
        demo = generate_light_shadow_svg(light_source_position)
        title_he = "הדגמה גאומטרית: מקור אור יחיד וערכי צל"
    elif canon in ("proportion", "composition", "observation"):
        demo = generate_proportion_grid_svg()
        title_he = "הדגמה גאומטרית: מדידת יחסי גובה-רוחב וציר אמצע"
    elif canon == "basic_shapes":
        demo = generate_basic_shapes_svg()
        title_he = "הדגמה גאומטרית: בניית גליל ונפח סביב ציר סימטריה"
    else:
        demo = generate_line_control_svg()
        title_he = "הדגמה גאומטרית: קו רציף (Ghosting) לעומת קו קטוע"

    overlay = generate_evidence_overlay_svg(findings or [], light_source_position=light_source_position)
    stages = _build_progressive_stages(canon, demo["svg"], light_source_position=light_source_position)
    return {
        "skill_id": canon,
        "title_he": title_he,
        "svg": demo["svg"],
        "stages": stages,
        "geometry": demo["geometry"],
        "evidence_overlay": overlay,
    }


def _line_intersection(
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    p4: tuple[float, float],
) -> tuple[float, float]:
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    x4, y4 = p4
    denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(denom) < 1e-6:
        return ((x1 + x3) / 2.0, (y1 + y3) / 2.0)
    px = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / denom
    py = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / denom
    return (round(px, 2), round(py, 2))
