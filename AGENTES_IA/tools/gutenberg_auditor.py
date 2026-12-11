#!/usr/bin/env python3
"""
gutenberg_auditor.py — Validador Automático de Colorimetría, Pre-Prensa y Zonas Seguras
Ecosistema Multiagente Licenciao | Agente: Gutenberg (soporte numérico: viernes + Matematico)

Características:
- 100% Biblioteca Estándar de Python 3.10+ (cero dependencias externas obligatorias, 100% offline).
- Colorimetría exacta: WCAG 2.1, APCA-W3 (0.0.98G-4g), OKLab/OKLCH, CIE Lab + CIEDE2000,
  simulación de daltonismo (Machado 2009: protanopía, deuteranopía, tritanopía),
  control CMYK (TAC, negro técnico) y alerta transparente de gamut clipping sRGB -> CMYK.
- Pre-Prensa física: impresión comercial (300 DPI, sangrado >=3 mm, margen >=5 mm, CMYK) y
  gran formato (DPI óptimo por distancia, alerta de sobredimensionado, altura mínima legible,
  dobladillo/ojillos).
- Formatos digitales: proporciones sin distorsión (<=1% en logos/fotos), zonas seguras
  asimétricas en 9:16 (Reels/TikTok/Shorts/Stories) y control de carga cognitiva (Sweller).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple

Severity = Literal["CRITICA", "ALTA", "MEDIA", "BAJA"]
Verdict = Literal[
    "APPROVED",
    "APPROVED_WITH_CONDITIONS",
    "CHANGES_REQUESTED",
    "REJECTED_REDESIGN",
]

HEX_RE = re.compile(r"^#([0-9A-Fa-f]{6})$")

# Matrices de simulación CVD (Machado et al. 2009, severidad 1.0 en sRGB lineal)
CVD_MATRICES: Dict[str, Tuple[Tuple[float, float, float], ...]] = {
    "protanopia": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "deuteranopia": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
    "tritanopia": (
        (1.255528, -0.076749, -0.178779),
        (-0.078411, 0.930809, 0.147602),
        (0.004733, 0.691367, 0.303900),
    ),
}

# Zonas seguras digitales expresadas como fracciones (top, bottom, left, right)
DIGITAL_SAFE_ZONES: Dict[str, Dict[str, float]] = {
    "reels_9_16": {
        "ratio": 9.0 / 16.0,
        "top": 250.0 / 1920.0,
        "bottom": 420.0 / 1920.0,
        "left": 60.0 / 1080.0,
        "right": 150.0 / 1080.0,
    },
    "tiktok_9_16": {
        "ratio": 9.0 / 16.0,
        "top": 220.0 / 1920.0,
        "bottom": 440.0 / 1920.0,
        "left": 60.0 / 1080.0,
        "right": 160.0 / 1080.0,
    },
    "stories_9_16": {
        "ratio": 9.0 / 16.0,
        "top": 250.0 / 1920.0,
        "bottom": 340.0 / 1920.0,
        "left": 60.0 / 1080.0,
        "right": 60.0 / 1080.0,
    },
    "feed_1_1": {
        "ratio": 1.0,
        "top": 0.06,
        "bottom": 0.06,
        "left": 0.06,
        "right": 0.06,
    },
    "feed_4_5": {
        "ratio": 4.0 / 5.0,
        "top": 0.06,
        "bottom": 0.06,
        "left": 0.06,
        "right": 0.06,
    },
    "landscape_16_9": {
        "ratio": 16.0 / 9.0,
        "top": 0.06,
        "bottom": 0.06,
        "left": 0.06,
        "right": 0.06,
    },
    "banner_1_91_1": {
        "ratio": 1.91,
        "top": 0.06,
        "bottom": 0.06,
        "left": 0.06,
        "right": 0.06,
    },
}


@dataclass(frozen=True)
class RGB:
    r: int
    g: int
    b: int

    def __post_init__(self) -> None:
        for name, val in (("r", self.r), ("g", self.g), ("b", self.b)):
            if not isinstance(val, int) or isinstance(val, bool) or not (0 <= val <= 255):
                raise ValueError(f"Canal RGB '{name}' inválido ({val}); debe ser entero en [0, 255].")

    def to_hex(self) -> str:
        return f"#{self.r:02X}{self.g:02X}{self.b:02X}"


@dataclass(frozen=True)
class CMYK:
    c: float
    m: float
    y: float
    k: float

    def __post_init__(self) -> None:
        for name, val in (("c", self.c), ("m", self.m), ("y", self.y), ("k", self.k)):
            _require_finite(val, name)
            if not (0.0 <= val <= 100.0):
                raise ValueError(f"Canal CMYK '{name}' inválido ({val}); debe estar en [0, 100].")

    @property
    def tac(self) -> float:
        return self.c + self.m + self.y + self.k


@dataclass(frozen=True)
class BoundingBox:
    label: str
    x: float
    y: float
    w: float
    h: float
    is_logo_or_photo: bool = False
    original_ratio: Optional[float] = None

    def __post_init__(self) -> None:
        for name, val in (("x", self.x), ("y", self.y), ("w", self.w), ("h", self.h)):
            _require_finite(val, f"{self.label}.{name}")
        if self.w <= 0.0 or self.h <= 0.0:
            raise ValueError(f"BoundingBox '{self.label}' debe tener w > 0 y h > 0.")
        if self.original_ratio is not None:
            _require_positive_finite(self.original_ratio, f"{self.label}.original_ratio")


@dataclass
class Finding:
    id: str
    module: str
    severity: Severity
    target: str
    message: str
    evidence: str
    mitigation: str


@dataclass
class AuditReport:
    findings: List[Finding] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    epistemic_limits: List[str] = field(default_factory=list)

    def severity_counts(self) -> Dict[str, int]:
        counts = {"CRITICA": 0, "ALTA": 0, "MEDIA": 0, "BAJA": 0}
        for f in self.findings:
            counts[f.severity] += 1
        return counts

    def verdict(self) -> Verdict:
        counts = self.severity_counts()
        if counts["CRITICA"] >= 3:
            return "REJECTED_REDESIGN"
        if counts["CRITICA"] > 0 or counts["ALTA"] > 0:
            return "CHANGES_REQUESTED"
        if counts["MEDIA"] > 0 or counts["BAJA"] > 0:
            return "APPROVED_WITH_CONDITIONS"
        return "APPROVED"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "verdict": self.verdict(),
            "severity_counts": self.severity_counts(),
            "metrics": self.metrics,
            "findings": [asdict(f) for f in self.findings],
            "epistemic_limits": self.epistemic_limits,
        }


# ==============================================================================
# UTILIDADES DE VALIDACIÓN DEFENSIVA
# ==============================================================================


def _require_finite(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"El parámetro '{name}' debe ser un número finito válido; recibido: {value!r}")
    return float(value)


def _require_positive_finite(value: float, name: str) -> float:
    val = _require_finite(value, name)
    if val <= 0.0:
        raise ValueError(f"El parámetro '{name}' debe ser estrictamente positivo (> 0); recibido: {val}")
    return val


def _require_non_negative_finite(value: float, name: str) -> float:
    val = _require_finite(value, name)
    if val < 0.0:
        raise ValueError(f"El parámetro '{name}' no puede ser negativo; recibido: {val}")
    return val


def _cbrt(x: float) -> float:
    return math.copysign(abs(x) ** (1.0 / 3.0), x)


def parse_hex_color(hex_str: str) -> RGB:
    if not isinstance(hex_str, str):
        raise ValueError(f"Color HEX debe ser cadena '#RRGGBB'; recibido: {type(hex_str).__name__}")
    cleaned = hex_str.strip()
    match = HEX_RE.match(cleaned)
    if not match:
        raise ValueError(f"Color HEX inválido '{hex_str}'. Usa estrictamente formato '#RRGGBB'.")
    raw = match.group(1)
    return RGB(int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16))


# ==============================================================================
# MÓDULO 1: COLORIMETRÍA EXACTA, WCAG 2.1, APCA-W3, OKLCH, CIEDE2000 Y DALTONISMO
# ==============================================================================


def srgb_channel_to_linear(channel_255: int) -> float:
    c = channel_255 / 255.0
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb_channel(c_lin: float) -> int:
    clamped = min(1.0, max(0.0, c_lin))
    if clamped <= 0.0031308:
        c = 12.92 * clamped
    else:
        c = 1.055 * (clamped ** (1.0 / 2.4)) - 0.055
    return int(round(min(1.0, max(0.0, c)) * 255.0))


def srgb_to_linear(rgb: RGB) -> Tuple[float, float, float]:
    return (
        srgb_channel_to_linear(rgb.r),
        srgb_channel_to_linear(rgb.g),
        srgb_channel_to_linear(rgb.b),
    )


def wcag_relative_luminance(rgb: RGB) -> float:
    r, g, b = srgb_to_linear(rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def wcag_contrast_ratio(fg: RGB, bg: RGB) -> float:
    y1 = wcag_relative_luminance(fg)
    y2 = wcag_relative_luminance(bg)
    hi = max(y1, y2)
    lo = min(y1, y2)
    return (hi + 0.05) / (lo + 0.05)


def apca_contrast_lc(fg: RGB, bg: RGB) -> Tuple[float, str]:
    """
    Calcula contraste perceptual APCA-W3 (0.0.98G-4g).
    Retorna (Lc, polaridad) donde polaridad es 'BoW' (texto oscuro en fondo claro)
    o 'WoB' (texto claro en fondo oscuro).
    """
    y_txt = (
        0.2126729 * ((fg.r / 255.0) ** 2.4)
        + 0.7151522 * ((fg.g / 255.0) ** 2.4)
        + 0.0721750 * ((fg.b / 255.0) ** 2.4)
    )
    y_bg = (
        0.2126729 * ((bg.r / 255.0) ** 2.4)
        + 0.7151522 * ((bg.g / 255.0) ** 2.4)
        + 0.0721750 * ((bg.b / 255.0) ** 2.4)
    )

    if y_txt < 0.022:
        y_txt += (0.022 - y_txt) ** 1.414
    if y_bg < 0.022:
        y_bg += (0.022 - y_bg) ** 1.414

    if abs(y_bg - y_txt) < 0.0005:
        return 0.0, "NEUTRAL"

    if y_bg > y_txt:
        sapc = ((y_bg ** 0.56) - (y_txt ** 0.57)) * 1.14
        lc = 0.0 if sapc < 0.1 else (sapc - 0.027) * 100.0
        return lc, "BoW"

    sapc = ((y_bg ** 0.65) - (y_txt ** 0.62)) * 1.14
    lc = 0.0 if sapc > -0.1 else (sapc + 0.027) * 100.0
    return lc, "WoB"


def srgb_to_oklch(rgb: RGB) -> Tuple[float, float, float]:
    """Convierte sRGB a OKLCH (L en [0,1], C >= 0, h en [0, 360))."""
    r, g, b = srgb_to_linear(rgb)
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_ = _cbrt(l)
    m_ = _cbrt(m)
    s_ = _cbrt(s)

    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    b_ok = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_

    C = math.hypot(a, b_ok)
    h = 0.0 if C < 1e-12 else (math.degrees(math.atan2(b_ok, a)) % 360.0)
    return L, C, h


def srgb_to_lab(rgb: RGB) -> Tuple[float, float, float]:
    """Convierte sRGB a CIE Lab (iluminante D65)."""
    r, g, b = srgb_to_linear(rgb)
    X = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    Y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    Z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b

    xn, yn, zn = 0.95047, 1.00000, 1.08883
    eps = (6.0 / 29.0) ** 3
    kappa = (29.0 / 3.0) ** 3

    def f(t: float) -> float:
        return _cbrt(t) if t > eps else (kappa * t + 16.0) / 116.0

    fx, fy, fz = f(X / xn), f(Y / yn), f(Z / zn)
    L = 116.0 * fy - 16.0
    a = 500.0 * (fx - fy)
    b_lab = 200.0 * (fy - fz)
    return L, a, b_lab


def ciede2000(lab1: Tuple[float, float, float], lab2: Tuple[float, float, float]) -> float:
    """Distancia perceptual oficial CIEDE2000 (Sharma, Wu & Dalal 2005)."""
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2

    C1 = math.hypot(a1, b1)
    C2 = math.hypot(a2, b2)
    C_bar = 0.5 * (C1 + C2)
    C_bar7 = C_bar ** 7
    pow25_7 = 25.0 ** 7
    G = 0.5 * (1.0 - math.sqrt(C_bar7 / (C_bar7 + pow25_7)))

    a1p = (1.0 + G) * a1
    a2p = (1.0 + G) * a2
    C1p = math.hypot(a1p, b1)
    C2p = math.hypot(a2p, b2)

    h1p = 0.0 if C1p < 1e-12 else (math.degrees(math.atan2(b1, a1p)) % 360.0)
    h2p = 0.0 if C2p < 1e-12 else (math.degrees(math.atan2(b2, a2p)) % 360.0)

    dLp = L2 - L1
    dCp = C2p - C1p

    if C1p * C2p < 1e-12:
        dhp = 0.0
    else:
        diff = h2p - h1p
        if abs(diff) <= 180.0:
            dhp = diff
        elif diff > 180.0:
            dhp = diff - 360.0
        else:
            dhp = diff + 360.0

    dHp = 2.0 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp / 2.0))

    Lp_bar = 0.5 * (L1 + L2)
    Cp_bar = 0.5 * (C1p + C2p)

    if C1p * C2p < 1e-12:
        hp_bar = h1p + h2p
    else:
        if abs(h1p - h2p) <= 180.0:
            hp_bar = 0.5 * (h1p + h2p)
        elif (h1p + h2p) < 360.0:
            hp_bar = 0.5 * (h1p + h2p + 360.0)
        else:
            hp_bar = 0.5 * (h1p + h2p - 360.0)

    T = (
        1.0
        - 0.17 * math.cos(math.radians(hp_bar - 30.0))
        + 0.24 * math.cos(math.radians(2.0 * hp_bar))
        + 0.32 * math.cos(math.radians(3.0 * hp_bar + 6.0))
        - 0.20 * math.cos(math.radians(4.0 * hp_bar - 63.0))
    )

    d_theta = 30.0 * math.exp(-(((hp_bar - 275.0) / 25.0) ** 2))
    Cp_bar7 = Cp_bar ** 7
    RC = 2.0 * math.sqrt(Cp_bar7 / (Cp_bar7 + pow25_7))
    Lp_m50_sq = (Lp_bar - 50.0) ** 2
    SL = 1.0 + (0.015 * Lp_m50_sq) / math.sqrt(20.0 + Lp_m50_sq)
    SC = 1.0 + 0.045 * Cp_bar
    SH = 1.0 + 0.015 * Cp_bar * T
    RT = -math.sin(math.radians(2.0 * d_theta)) * RC

    term_l = dLp / SL
    term_c = dCp / SC
    term_h = dHp / SH
    val = term_l * term_l + term_c * term_c + term_h * term_h + RT * term_c * term_h
    return math.sqrt(max(0.0, val))


def simulate_cvd(rgb: RGB, deficiency: str) -> RGB:
    if deficiency not in CVD_MATRICES:
        raise ValueError(f"Deficiencia CVD desconocida '{deficiency}'. Usa: {list(CVD_MATRICES)}")
    r, g, b = srgb_to_linear(rgb)
    m = CVD_MATRICES[deficiency]
    r2 = m[0][0] * r + m[0][1] * g + m[0][2] * b
    g2 = m[1][0] * r + m[1][1] * g + m[1][2] * b
    b2 = m[2][0] * r + m[2][1] * g + m[2][2] * b
    return RGB(
        linear_to_srgb_channel(r2),
        linear_to_srgb_channel(g2),
        linear_to_srgb_channel(b2),
    )


def evaluate_cmyk_gamut_risk(rgb: RGB) -> Tuple[str, str]:
    """
    Heurística transparente en OKLCH para anticipar riesgo de gamut clipping sRGB -> CMYK.
    NO sustituye un perfil ICC real (FOGRA39/GRACoL); emite alerta temprana.
    """
    L, C, h = srgb_to_oklch(rgb)
    if (125.0 <= h <= 205.0 and C >= 0.14 and L >= 0.65):
        return "ALTO", f"Verde/cian neón de alta luminancia y croma (OKLCH L={L:.3f}, C={C:.3f}, h={h:.1f}°)."
    if (240.0 <= h <= 295.0 and C >= 0.18):
        return "ALTO", f"Azul ultramarino/violeta eléctrico fuera de gama CMYK estándar (OKLCH L={L:.3f}, C={C:.3f}, h={h:.1f}°)."
    if (315.0 <= h <= 355.0 and C >= 0.20 and L >= 0.55):
        return "ALTO", f"Magenta/rosa fluorescente fuera de gama CMYK estándar (OKLCH L={L:.3f}, C={C:.3f}, h={h:.1f}°)."
    if C >= 0.23:
        return "ALTO", f"Croma sRGB extremo (OKLCH C={C:.3f}) con alto riesgo de apagamiento en cuatricromía."
    if (20.0 <= h <= 65.0 and C >= 0.20 and L >= 0.62) or C >= 0.16:
        return "MEDIO", f"Croma elevado (OKLCH L={L:.3f}, C={C:.3f}, h={h:.1f}°); revisar prueba de color ICC."
    return "BAJO", f"Color dentro de zona moderada (OKLCH L={L:.3f}, C={C:.3f}, h={h:.1f}°)."


def audit_color_pair(
    fg_hex: str,
    bg_hex: str,
    role: str = "body_text",
    is_large_text: bool = False,
    declared_cmyk: Optional[CMYK] = None,
    substrate: str = "coated",
    font_pt: Optional[float] = None,
    check_print_gamut: bool = True,
) -> Tuple[Dict[str, Any], List[Finding]]:
    fg = parse_hex_color(fg_hex)
    bg = parse_hex_color(bg_hex)
    findings: List[Finding] = []
    pair_label = f"{role} ({fg.to_hex()} sobre {bg.to_hex()})"

    cr = wcag_contrast_ratio(fg, bg)
    lc, polarity = apca_contrast_lc(fg, bg)
    oklch_fg = srgb_to_oklch(fg)
    oklch_bg = srgb_to_oklch(bg)
    de_base = ciede2000(srgb_to_lab(fg), srgb_to_lab(bg))

    # 1. Contraste WCAG 2.1
    min_aa = 3.0 if is_large_text else 4.5
    if cr < 3.0:
        findings.append(
            Finding(
                id=f"COL-WCAG-{role}",
                module="colorimetry",
                severity="CRITICA",
                target=pair_label,
                message=f"Contraste WCAG 2.1 severamente insuficiente ({cr:.2f}:1 < 3.0:1).",
                evidence=f"Y_fg={wcag_relative_luminance(fg):.4f}, Y_bg={wcag_relative_luminance(bg):.4f}, CR={cr:.2f}:1.",
                mitigation="Oscurecer/aclarar el primer plano o fondo hasta alcanzar >=4.5:1 (texto normal) o >=3.0:1 (texto grande/UI).",
            )
        )
    elif cr < min_aa:
        findings.append(
            Finding(
                id=f"COL-WCAG-{role}",
                module="colorimetry",
                severity="ALTA",
                target=pair_label,
                message=f"Incumple WCAG 2.1 AA para texto normal ({cr:.2f}:1 < {min_aa:.1f}:1).",
                evidence=f"CR={cr:.2f}:1 (solo pasa texto grande/componentes UI >=3.0:1).",
                mitigation="Ajustar luminancia L en OKLCH del color de texto o restringir su uso a titulares >=18pt/14pt bold.",
            )
        )

    # 2. Contraste Perceptual APCA-W3
    min_apca = 45.0 if is_large_text else 60.0
    if abs(lc) < min_apca:
        findings.append(
            Finding(
                id=f"COL-APCA-{role}",
                module="colorimetry",
                severity="ALTA" if abs(lc) < 45.0 else "MEDIA",
                target=pair_label,
                message=f"Contraste perceptual APCA-W3 bajo (Lc={lc:+.1f}, polaridad={polarity}, mínimo esperado |Lc|>={min_apca:.0f}).",
                evidence=f"APCA Lc={lc:+.2f} ({polarity}).",
                mitigation="Incrementar separación perceptual de luminancia respetando polaridad (BoW vs WoB).",
            )
        )

    # 3. Daltonismo (CVD)
    cvd_results: Dict[str, Dict[str, Any]] = {}
    for def_name in ("protanopia", "deuteranopia", "tritanopia"):
        fg_sim = simulate_cvd(fg, def_name)
        bg_sim = simulate_cvd(bg, def_name)
        cr_sim = wcag_contrast_ratio(fg_sim, bg_sim)
        de_sim = ciede2000(srgb_to_lab(fg_sim), srgb_to_lab(bg_sim))
        cvd_results[def_name] = {
            "fg_sim": fg_sim.to_hex(),
            "bg_sim": bg_sim.to_hex(),
            "wcag_cr": round(cr_sim, 2),
            "delta_e2000": round(de_sim, 2),
        }
        if cr >= 3.0 and (cr_sim < 2.5 or de_sim < 10.0):
            findings.append(
                Finding(
                    id=f"COL-CVD-{def_name[:4].upper()}-{role}",
                    module="colorimetry",
                    severity="MEDIA",
                    target=pair_label,
                    message=f"Colapso de diferenciación bajo {def_name} (CR={cr_sim:.2f}:1, dE00={de_sim:.1f}).",
                    evidence=f"Simulación {def_name}: {fg_sim.to_hex()} sobre {bg_sim.to_hex()}.",
                    mitigation="Añadir separación de luminancia o señal redundante (ícono, subrayado, borde o patrón).",
                )
            )

    # 4. Riesgo heurístico de gamut clipping sRGB -> CMYK
    gamut_risk, gamut_detail = evaluate_cmyk_gamut_risk(fg)
    if check_print_gamut and gamut_risk == "ALTO":
        findings.append(
            Finding(
                id=f"COL-GAMUT-{role}",
                module="colorimetry",
                severity="ALTA",
                target=pair_label,
                message="Alto riesgo de gamut clipping al imprimir en CMYK estándar.",
                evidence=gamut_detail,
                mitigation="Especificar tinta plana Pantone o reajustar el color dentro de la intersección sRGB∩CMYK y validar con perfil ICC (FOGRA39/GRACoL).",
            )
        )
    elif check_print_gamut and gamut_risk == "MEDIO":
        findings.append(
            Finding(
                id=f"COL-GAMUT-{role}",
                module="colorimetry",
                severity="MEDIA",
                target=pair_label,
                message="Riesgo moderado de desplazamiento cromático en impresión CMYK.",
                evidence=gamut_detail,
                mitigation="Realizar prueba de color soft-proof con perfil ICC del proveedor de imprenta.",
            )
        )

    # 5. Control CMYK declarado (TAC y negro técnico)
    cmyk_info: Optional[Dict[str, Any]] = None
    if declared_cmyk is not None:
        max_tac = 300.0 if substrate == "coated" else 250.0
        cmyk_info = {
            "c": declared_cmyk.c,
            "m": declared_cmyk.m,
            "y": declared_cmyk.y,
            "k": declared_cmyk.k,
            "tac": round(declared_cmyk.tac, 1),
            "substrate": substrate,
            "max_tac": max_tac,
        }
        if declared_cmyk.tac > max_tac:
            findings.append(
                Finding(
                    id=f"COL-TAC-{role}",
                    module="colorimetry",
                    severity="ALTA",
                    target=pair_label,
                    message=f"Cobertura Total de Tinta excedida (TAC={declared_cmyk.tac:.1f}% > {max_tac:.0f}% en sustrato {substrate}).",
                    evidence=f"CMYK=({declared_cmyk.c}, {declared_cmyk.m}, {declared_cmyk.y}, {declared_cmyk.k}) suma {declared_cmyk.tac:.1f}%.",
                    mitigation=f"Reducir tintas con GCR/UCR hasta TAC <= {max_tac:.0f}% para evitar repinte y secado defectuoso.",
                )
            )
        if font_pt is not None:
            _require_positive_finite(font_pt, "font_pt")
            if font_pt < 14.0 and declared_cmyk.k >= 50.0 and (declared_cmyk.c + declared_cmyk.m + declared_cmyk.y) > 0.0:
                findings.append(
                    Finding(
                        id=f"COL-BLACK-{role}",
                        module="colorimetry",
                        severity="ALTA",
                        target=pair_label,
                        message=f"Texto pequeño ({font_pt:.1f} pt) en negro de 4 tintas (riesgo de desregistro en imprenta).",
                        evidence=f"CMYK=({declared_cmyk.c}, {declared_cmyk.m}, {declared_cmyk.y}, {declared_cmyk.k}) en cuerpo < 14 pt.",
                        mitigation="Cambiar texto pequeño a negro puro C0 M0 Y0 K100 con sobreimpresión (overprint); reservar Rich Black solo para masas grandes.",
                    )
                )

    metrics = {
        "role": role,
        "fg": fg.to_hex(),
        "bg": bg.to_hex(),
        "wcag_cr": round(cr, 2),
        "wcag_aa_normal": cr >= 4.5,
        "wcag_aa_large": cr >= 3.0,
        "wcag_aaa_normal": cr >= 7.0,
        "apca_lc": round(lc, 2),
        "apca_polarity": polarity,
        "oklch_fg": {"L": round(oklch_fg[0], 4), "C": round(oklch_fg[1], 4), "h": round(oklch_fg[2], 2)},
        "oklch_bg": {"L": round(oklch_bg[0], 4), "C": round(oklch_bg[1], 4), "h": round(oklch_bg[2], 2)},
        "delta_e2000": round(de_base, 2),
        "gamut_cmyk_risk": gamut_risk,
        "cvd": cvd_results,
        "declared_cmyk": cmyk_info,
    }
    return metrics, findings


# ==============================================================================
# MÓDULO 2: PRE-PRENSA COMERCIAL Y GRAN FORMATO
# ==============================================================================


def audit_print_spec(
    name: str,
    width_mm: float,
    height_mm: float,
    dpi: float,
    color_mode: str,
    bleed_mm: float,
    safe_margin_mm: float,
    large_format: bool = False,
    viewing_distance_m: Optional[float] = None,
    cap_height_mm: Optional[float] = None,
    has_grommets_or_hem: bool = False,
    hem_mm: float = 0.0,
    fast_traffic: bool = False,
    fonts_outlined_or_embedded: bool = True,
) -> Tuple[Dict[str, Any], List[Finding]]:
    _require_positive_finite(width_mm, "width_mm")
    _require_positive_finite(height_mm, "height_mm")
    _require_positive_finite(dpi, "dpi")
    _require_non_negative_finite(bleed_mm, "bleed_mm")
    _require_non_negative_finite(safe_margin_mm, "safe_margin_mm")
    _require_non_negative_finite(hem_mm, "hem_mm")

    findings: List[Finding] = []
    mode_norm = color_mode.strip().upper()
    trim_w_px = round(width_mm * dpi / 25.4)
    trim_h_px = round(height_mm * dpi / 25.4)
    doc_w_mm = width_mm + 2.0 * bleed_mm
    doc_h_mm = height_mm + 2.0 * bleed_mm
    bleed_w_px = round(doc_w_mm * dpi / 25.4)
    bleed_h_px = round(doc_h_mm * dpi / 25.4)
    channels = 4 if mode_norm == "CMYK" else 3
    uncompressed_mb = (bleed_w_px * bleed_h_px * channels) / (1024.0 * 1024.0)

    if mode_norm not in ("CMYK", "SPOT_PANTONE", "GRAYSCALE"):
        findings.append(
            Finding(
                id=f"PRT-MODE-{name}",
                module="prepress",
                severity="CRITICA",
                target=name,
                message=f"Modo de color '{mode_norm}' no apto para salida a imprenta.",
                evidence=f"Se declaró color_mode='{mode_norm}' para soporte físico {width_mm:.0f}x{height_mm:.0f} mm.",
                mitigation="Convertir a CMYK con perfil ICC del impresor (FOGRA39/GRACoL) o tintas planas Pantone.",
            )
        )

    if not fonts_outlined_or_embedded:
        findings.append(
            Finding(
                id=f"PRT-FONTS-{name}",
                module="prepress",
                severity="ALTA",
                target=name,
                message="Fuentes no trazadas ni embebidas en PDF/X.",
                evidence="fonts_outlined_or_embedded=False.",
                mitigation="Convertir fuentes a curvas/trazados o exportar en PDF/X-1a / PDF/X-4 con fuentes embebidas.",
            )
        )

    recommended_dpi_range: Tuple[float, float]
    min_cap_height_mm: Optional[float] = None

    if not large_format:
        recommended_dpi_range = (300.0, 300.0)
        if bleed_mm < 3.0:
            findings.append(
                Finding(
                    id=f"PRT-BLEED-{name}",
                    module="prepress",
                    severity="CRITICA",
                    target=name,
                    message=f"Sangrado insuficiente para impresión comercial ({bleed_mm:.1f} mm < 3.0 mm).",
                    evidence=f"bleed_mm={bleed_mm:.1f} mm en pieza {width_mm:.0f}x{height_mm:.0f} mm.",
                    mitigation="Añadir al menos 3 mm de sangrado perimetral (5 mm en encuadernado o troquel).",
                )
            )
        if safe_margin_mm < 5.0:
            findings.append(
                Finding(
                    id=f"PRT-SAFE-{name}",
                    module="prepress",
                    severity="ALTA",
                    target=name,
                    message=f"Margen interno de seguridad muy ajustado ({safe_margin_mm:.1f} mm < 5.0 mm).",
                    evidence=f"safe_margin_mm={safe_margin_mm:.1f} mm.",
                    mitigation="Mantener textos y logotipos al menos a 5–10 mm dentro de la línea de corte.",
                )
            )
        if dpi < 150.0:
            findings.append(
                Finding(
                    id=f"PRT-DPI-{name}",
                    module="prepress",
                    severity="CRITICA",
                    target=name,
                    message=f"Resolución críticamente baja para lectura cercana ({dpi:.0f} DPI < 150 DPI).",
                    evidence=f"dpi={dpi:.0f} a 1:1 produce pixelación severa.",
                    mitigation="Reemplazar gráficos rasterizados a 300 DPI efectivos a tamaño final 1:1 o usar vectores.",
                )
            )
        elif dpi < 250.0:
            findings.append(
                Finding(
                    id=f"PRT-DPI-{name}",
                    module="prepress",
                    severity="ALTA",
                    target=name,
                    message=f"Resolución debajo del estándar comercial ({dpi:.0f} DPI < 300 DPI).",
                    evidence=f"dpi={dpi:.0f} a tamaño final.",
                    mitigation="Escalar recursos a 300 DPI a tamaño real 1:1.",
                )
            )
    else:
        dist_m = _require_positive_finite(viewing_distance_m if viewing_distance_m is not None else 5.0, "viewing_distance_m")
        optical_dpi = 87.33 / dist_m
        if dist_m >= 3.0:
            recommended_dpi_range = (max(36.0, round(optical_dpi, 1)), 72.0)
            min_ok_dpi = 36.0
        else:
            recommended_dpi_range = (72.0, 150.0)
            min_ok_dpi = 72.0

        if dpi < min_ok_dpi:
            findings.append(
                Finding(
                    id=f"PRT-LFDPI-LOW-{name}",
                    module="prepress",
                    severity="ALTA",
                    target=name,
                    message=f"Resolución insuficiente para gran formato a {dist_m:.1f} m ({dpi:.0f} DPI < {min_ok_dpi:.0f} DPI).",
                    evidence=f"DPI óptico mínimo ≈ {optical_dpi:.1f}, piso operativo = {min_ok_dpi:.0f} DPI a 1:1.",
                    mitigation=f"Ajustar a {recommended_dpi_range[0]:.0f}–{recommended_dpi_range[1]:.0f} DPI a escala 1:1 (o 300 DPI a escala 1:10).",
                )
            )
        if max(width_mm, height_mm) >= 1500.0 and dpi >= 200.0 and uncompressed_mb > 400.0:
            findings.append(
                Finding(
                    id=f"PRT-LFDPI-TRAP-{name}",
                    module="prepress",
                    severity="ALTA",
                    target=name,
                    message=f"Trampa de sobredimensionado en gran formato ({dpi:.0f} DPI a 1:1 ≈ {uncompressed_mb:.0f} MB sin comprimir).",
                    evidence=f"Lienzo {bleed_w_px}x{bleed_h_px} px para distancia de lectura de {dist_m:.1f} m.",
                    mitigation="Trabajar a 50–72 DPI a escala 1:1 (o 300 DPI a escala 1:10) manteniendo texto/logotipos en vector.",
                )
            )

        factor = 7.0 if fast_traffic else 5.0
        min_cap_height_mm = round(dist_m * factor, 1)
        if cap_height_mm is not None:
            _require_positive_finite(cap_height_mm, "cap_height_mm")
            if cap_height_mm < min_cap_height_mm:
                findings.append(
                    Finding(
                        id=f"PRT-LEGIB-{name}",
                        module="prepress",
                        severity="ALTA",
                        target=name,
                        message=f"Altura de mayúsculas insuficiente para {dist_m:.1f} m ({cap_height_mm:.1f} mm < {min_cap_height_mm:.1f} mm).",
                        evidence=f"Distancia={dist_m:.1f} m ({'tránsito rápido' if fast_traffic else 'estándar'}): mínimo recomendado {min_cap_height_mm:.1f} mm.",
                        mitigation=f"Aumentar tamaño del titular principal a >= {min_cap_height_mm:.0f} mm de altura de mayúscula y limitar a 5–7 palabras.",
                    )
                )

        if has_grommets_or_hem and hem_mm < 40.0:
            findings.append(
                Finding(
                    id=f"PRT-HEM-{name}",
                    module="prepress",
                    severity="CRITICA",
                    target=name,
                    message=f"Reserva física de dobladillo/ojillos insuficiente ({hem_mm:.0f} mm < 40 mm).",
                    evidence=f"Acabado con ojillos/dobladillo declarado pero hem_mm={hem_mm:.1f} mm.",
                    mitigation="Reservar 40–50 mm perimetrales de extensión/dobladillo y 80–100 mm internos libres de texto donde perforan los ojillos.",
                )
            )
        if has_grommets_or_hem and safe_margin_mm < 60.0:
            findings.append(
                Finding(
                    id=f"PRT-LFSAFE-{name}",
                    module="prepress",
                    severity="ALTA",
                    target=name,
                    message=f"Margen interno insuficiente para proteger el arte contra perforación de ojillos ({safe_margin_mm:.0f} mm < 60 mm).",
                    evidence=f"safe_margin_mm={safe_margin_mm:.1f} mm con acabado de ojillos.",
                    mitigation="Mantener texto y logotipos al menos a 60–100 mm del borde de la lona.",
                )
            )

    metrics = {
        "name": name,
        "large_format": large_format,
        "trim_mm": [width_mm, height_mm],
        "doc_with_bleed_mm": [doc_w_mm, doc_h_mm],
        "aspect_ratio": round(width_mm / height_mm, 4),
        "dpi": dpi,
        "recommended_dpi_range": list(recommended_dpi_range),
        "trim_px": [trim_w_px, trim_h_px],
        "bleed_px": [bleed_w_px, bleed_h_px],
        "estimated_uncompressed_mb": round(uncompressed_mb, 1),
        "min_cap_height_mm": min_cap_height_mm,
        "color_mode": mode_norm,
    }
    return metrics, findings


# ==============================================================================
# MÓDULO 3: FORMATOS DIGITALES, PROPORCIÓN, ZONAS SEGURAS Y CARGA COGNITIVA
# ==============================================================================


def audit_digital_layout(
    name: str,
    platform: str,
    width_px: int,
    height_px: int,
    boxes: Sequence[BoundingBox] = (),
    hierarchy_levels: Optional[int] = None,
    competing_text_blocks: Optional[int] = None,
) -> Tuple[Dict[str, Any], List[Finding]]:
    _require_positive_finite(width_px, "width_px")
    _require_positive_finite(height_px, "height_px")
    if platform not in DIGITAL_SAFE_ZONES:
        raise ValueError(f"Plataforma '{platform}' no soportada. Opciones: {list(DIGITAL_SAFE_ZONES)}")

    findings: List[Finding] = []
    cfg = DIGITAL_SAFE_ZONES[platform]
    actual_ratio = width_px / height_px
    expected_ratio = cfg["ratio"]
    ratio_err = abs(actual_ratio - expected_ratio) / expected_ratio

    if ratio_err > 0.02:
        findings.append(
            Finding(
                id=f"DIG-RATIO-{name}",
                module="digital_layout",
                severity="ALTA",
                target=name,
                message=f"Relación de aspecto desalineada para {platform} ({actual_ratio:.4f} vs {expected_ratio:.4f}, desvío {ratio_err*100:.1f}%).",
                evidence=f"Lienzo declarado: {width_px}x{height_px} px.",
                mitigation=f"Ajustar el lienzo a la proporción oficial de {platform} para evitar recortes automáticos de la plataforma.",
            )
        )

    safe_top = cfg["top"] * height_px
    safe_bottom = height_px * (1.0 - cfg["bottom"])
    safe_left = cfg["left"] * width_px
    safe_right = width_px * (1.0 - cfg["right"])

    invasions: List[Dict[str, Any]] = []
    for box in boxes:
        x1, y1, x2, y2 = box.x, box.y, box.x + box.w, box.y + box.h
        if x1 < 0 or y1 < 0 or x2 > width_px or y2 > height_px:
            findings.append(
                Finding(
                    id=f"DIG-OOB-{name}-{box.label}",
                    module="digital_layout",
                    severity="CRITICA",
                    target=f"{name}:{box.label}",
                    message=f"Elemento '{box.label}' sobresale fuera del lienzo {width_px}x{height_px} px.",
                    evidence=f"BBox=({x1:.0f}, {y1:.0f})->({x2:.0f}, {y2:.0f}).",
                    mitigation="Reubicar o escalar proporcionalmente dentro del lienzo y de la zona segura.",
                )
            )

        if box.is_logo_or_photo and box.original_ratio is not None:
            box_ratio = box.w / box.h
            dist = abs(box_ratio - box.original_ratio) / box.original_ratio
            if dist > 0.01:
                findings.append(
                    Finding(
                        id=f"DIG-DISTORT-{name}-{box.label}",
                        module="digital_layout",
                        severity="CRITICA",
                        target=f"{name}:{box.label}",
                        message=f"Deformación proporcional en logo/foto '{box.label}' ({dist*100:.2f}% > 1.0%).",
                        evidence=f"Ratio actual={box_ratio:.4f} vs original={box.original_ratio:.4f}.",
                        mitigation="Bloquear relación de aspecto y reencuadrar/recortar sin estirar ejes independientes.",
                    )
                )

        inv_top = max(0.0, safe_top - y1)
        inv_bottom = max(0.0, y2 - safe_bottom)
        inv_left = max(0.0, safe_left - x1)
        inv_right = max(0.0, x2 - safe_right)
        if any(v > 0.0 for v in (inv_top, inv_bottom, inv_left, inv_right)):
            inv_detail = {
                "label": box.label,
                "top_px": round(inv_top, 1),
                "bottom_px": round(inv_bottom, 1),
                "left_px": round(inv_left, 1),
                "right_px": round(inv_right, 1),
            }
            invasions.append(inv_detail)
            sides = ", ".join(f"{k}={v:.0f}px" for k, v in (
                ("superior", inv_top), ("inferior", inv_bottom), ("izquierda", inv_left), ("derecha", inv_right)
            ) if v > 0.0)
            findings.append(
                Finding(
                    id=f"DIG-SAFE-{name}-{box.label}",
                    module="digital_layout",
                    severity="CRITICA" if platform.endswith("9_16") else "ALTA",
                    target=f"{name}:{box.label}",
                    message=f"Elemento crítico '{box.label}' invade zona muerta/overlay de {platform} ({sides}).",
                    evidence=f"Zona segura útil: x=[{safe_left:.0f}, {safe_right:.0f}], y=[{safe_top:.0f}, {safe_bottom:.0f}]; bbox=({x1:.0f},{y1:.0f},{box.w:.0f},{box.h:.0f}).",
                    mitigation="Desplazar el elemento al rectángulo seguro útil evitando iconos derechos y barra inferior de plataforma.",
                )
            )

    if hierarchy_levels is not None:
        _require_positive_finite(hierarchy_levels, "hierarchy_levels")
        if hierarchy_levels > 3:
            findings.append(
                Finding(
                    id=f"DIG-COG-LVL-{name}",
                    module="digital_layout",
                    severity="MEDIA",
                    target=name,
                    message=f"Exceso de niveles jerárquicos ({hierarchy_levels} > 3) según Teoría de Carga Cognitiva (Sweller).",
                    evidence=f"hierarchy_levels={hierarchy_levels} en pieza de escaneo rápido.",
                    mitigation="Consolidar a máximo 3 niveles claros: 1) Titular/Gancho, 2) Propuesta/Oferta, 3) CTA/Marca.",
                )
            )

    if competing_text_blocks is not None:
        _require_non_negative_finite(competing_text_blocks, "competing_text_blocks")
        if competing_text_blocks > 5:
            findings.append(
                Finding(
                    id=f"DIG-COG-BLK-{name}",
                    module="digital_layout",
                    severity="ALTA" if competing_text_blocks > 7 else "MEDIA",
                    target=name,
                    message=f"Saturación visual: {competing_text_blocks} bloques textuales compitiendo (> 5).",
                    evidence=f"competing_text_blocks={competing_text_blocks}.",
                    mitigation="Podar mensajes secundarios y ampliar espacio negativo para superar la prueba de lectura en 3 segundos.",
                )
            )

    metrics = {
        "name": name,
        "platform": platform,
        "canvas_px": [width_px, height_px],
        "actual_ratio": round(actual_ratio, 4),
        "safe_rect_px": {
            "x_min": round(safe_left, 1),
            "y_min": round(safe_top, 1),
            "x_max": round(safe_right, 1),
            "y_max": round(safe_bottom, 1),
            "width": round(safe_right - safe_left, 1),
            "height": round(safe_bottom - safe_top, 1),
        },
        "invasions": invasions,
    }
    return metrics, findings


# ==============================================================================
# MÓDULO 4: ORQUESTADOR DE AUDITORÍA JSON Y FORMATEO DE REPORTE
# ==============================================================================


def run_full_audit(spec: Dict[str, Any]) -> AuditReport:
    report = AuditReport(
        epistemic_limits=[
            "La alerta de gamut clipping sRGB->CMYK es una heurística perceptual en OKLCH; la separación definitiva a imprenta requiere perfil ICC real (ej. ISOcoated_v2_300_eci.icc o GRACoL) y prueba física/soft-proof.",
            "Esta herramienta verifica métricas numéricas y geométricas sobre la especificación declarada; no sustituye la inspección visual humana del arte final renderizado.",
        ]
    )

    color_metrics: List[Dict[str, Any]] = []
    for item in spec.get("color_pairs", []):
        cmyk_raw = item.get("declared_cmyk")
        cmyk_obj = CMYK(**cmyk_raw) if cmyk_raw is not None else None
        m, f = audit_color_pair(
            fg_hex=item["fg"],
            bg_hex=item["bg"],
            role=item.get("role", "unnamed"),
            is_large_text=bool(item.get("is_large_text", False)),
            declared_cmyk=cmyk_obj,
            substrate=item.get("substrate", "coated"),
            font_pt=item.get("font_pt"),
            check_print_gamut=bool(item.get("check_print_gamut", True)),
        )
        color_metrics.append(m)
        report.findings.extend(f)

    print_metrics: List[Dict[str, Any]] = []
    for item in spec.get("print_specs", []):
        m, f = audit_print_spec(
            name=item["name"],
            width_mm=item["width_mm"],
            height_mm=item["height_mm"],
            dpi=item["dpi"],
            color_mode=item["color_mode"],
            bleed_mm=item.get("bleed_mm", 0.0),
            safe_margin_mm=item.get("safe_margin_mm", 0.0),
            large_format=bool(item.get("large_format", False)),
            viewing_distance_m=item.get("viewing_distance_m"),
            cap_height_mm=item.get("cap_height_mm"),
            has_grommets_or_hem=bool(item.get("has_grommets_or_hem", False)),
            hem_mm=item.get("hem_mm", 0.0),
            fast_traffic=bool(item.get("fast_traffic", False)),
            fonts_outlined_or_embedded=bool(item.get("fonts_outlined_or_embedded", True)),
        )
        print_metrics.append(m)
        report.findings.extend(f)

    digital_metrics: List[Dict[str, Any]] = []
    for item in spec.get("digital_layouts", []):
        boxes = [
            BoundingBox(
                label=b["label"],
                x=b["x"],
                y=b["y"],
                w=b["w"],
                h=b["h"],
                is_logo_or_photo=bool(b.get("is_logo_or_photo", False)),
                original_ratio=b.get("original_ratio"),
            )
            for b in item.get("boxes", [])
        ]
        m, f = audit_digital_layout(
            name=item["name"],
            platform=item["platform"],
            width_px=item["width_px"],
            height_px=item["height_px"],
            boxes=boxes,
            hierarchy_levels=item.get("hierarchy_levels"),
            competing_text_blocks=item.get("competing_text_blocks"),
        )
        digital_metrics.append(m)
        report.findings.extend(f)

    report.metrics = {
        "color_pairs": color_metrics,
        "print_specs": print_metrics,
        "digital_layouts": digital_metrics,
    }
    return report


def format_markdown_report(report: AuditReport) -> str:
    counts = report.severity_counts()
    lines = [
        "# Reporte de Auditoría Técnica — `Gutenberg`",
        "",
        f"- **Veredicto Oficial:** `{report.verdict()}`",
        f"- **Resumen de Hallazgos:** CRITICA=`{counts['CRITICA']}` | ALTA=`{counts['ALTA']}` | MEDIA=`{counts['MEDIA']}` | BAJA=`{counts['BAJA']}`",
        "",
    ]
    if report.findings:
        lines.extend([
            "## Hallazgos Detectados",
            "",
            "| ID | Severidad | Módulo | Objetivo | Hallazgo | Evidencia | Mitigación |",
            "| :--- | :---: | :--- | :--- | :--- | :--- | :--- |",
        ])
        for f in report.findings:
            lines.append(
                f"| `{f.id}` | **`{f.severity}`** | `{f.module}` | {f.target} | {f.message} | {f.evidence} | {f.mitigation} |"
            )
    else:
        lines.append("## Hallazgos Detectados\n\nSin defectos detectados dentro de los criterios verificados.")

    lines.append("")
    lines.append("## Límites Epistémicos Declarados")
    for lim in report.epistemic_limits:
        lines.append(f"- {lim}")
    return "\n".join(lines)


def _parse_cli_box(raw: str) -> BoundingBox:
    """Formato CLI: 'LABEL:x,y,w,h' o 'LABEL:x,y,w,h:ratio'."""
    parts = raw.split(":")
    if len(parts) not in (2, 3):
        raise ValueError(f"Formato --box inválido '{raw}'. Usa 'LABEL:x,y,w,h' o 'LABEL:x,y,w,h:orig_ratio'.")
    label = parts[0].strip()
    coords = [float(v.strip()) for v in parts[1].split(",")]
    if len(coords) != 4:
        raise ValueError(f"Se esperan 4 coordenadas x,y,w,h en '{raw}'.")
    orig_ratio = float(parts[2]) if len(parts) == 3 else None
    return BoundingBox(
        label=label,
        x=coords[0],
        y=coords[1],
        w=coords[2],
        h=coords[3],
        is_logo_or_photo=orig_ratio is not None,
        original_ratio=orig_ratio,
    )


def build_arg_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--format", choices=("markdown", "json"), default="markdown", help="Formato de salida.")

    parser = argparse.ArgumentParser(
        prog="gutenberg_auditor",
        description="Validador numérico de colorimetría, pre-prensa y zonas seguras digitales (Gutenberg).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_col = sub.add_parser("color", parents=[common], help="Audita un par de colores (WCAG 2.1, APCA, OKLCH, CVD y CMYK).")
    p_col.add_argument("--fg", required=True, help="Color primer plano '#RRGGBB'.")
    p_col.add_argument("--bg", required=True, help="Color fondo '#RRGGBB'.")
    p_col.add_argument("--role", default="text", help="Etiqueta del rol.")
    p_col.add_argument("--large-text", action="store_true", help="Indica texto grande (>=18pt / 14pt bold) o UI.")
    p_col.add_argument("--cmyk", help="CMYK declarado 'C,M,Y,K' en 0..100.")
    p_col.add_argument("--substrate", choices=("coated", "uncoated"), default="coated")
    p_col.add_argument("--font-pt", type=float, default=None, help="Tamaño tipográfico en puntos.")
    p_col.add_argument("--no-print-gamut", action="store_true", help="Desactiva alerta de gamut clipping CMYK.")

    p_pre = sub.add_parser("prepress", parents=[common], help="Audita soporte impreso comercial o gran formato.")
    p_pre.add_argument("--name", default="pieza_impresa")
    p_pre.add_argument("--width-mm", type=float, required=True)
    p_pre.add_argument("--height-mm", type=float, required=True)
    p_pre.add_argument("--dpi", type=float, required=True)
    p_pre.add_argument("--color-mode", default="CMYK")
    p_pre.add_argument("--bleed-mm", type=float, default=0.0)
    p_pre.add_argument("--safe-margin-mm", type=float, default=5.0)
    p_pre.add_argument("--large-format", action="store_true")
    p_pre.add_argument("--distance-m", type=float, default=None)
    p_pre.add_argument("--cap-height-mm", type=float, default=None)
    p_pre.add_argument("--grommets", action="store_true")
    p_pre.add_argument("--hem-mm", type=float, default=0.0)
    p_pre.add_argument("--fast-traffic", action="store_true")

    p_dig = sub.add_parser("digital", parents=[common], help="Audita proporciones, zonas seguras y carga cognitiva digital.")
    p_dig.add_argument("--name", default="pieza_digital")
    p_dig.add_argument("--platform", choices=tuple(DIGITAL_SAFE_ZONES.keys()), required=True)
    p_dig.add_argument("--width", type=int, required=True)
    p_dig.add_argument("--height", type=int, required=True)
    p_dig.add_argument("--box", action="append", default=[], help="Elemento 'LABEL:x,y,w,h' o 'LABEL:x,y,w,h:orig_ratio'.")
    p_dig.add_argument("--hierarchy-levels", type=int, default=None)
    p_dig.add_argument("--text-blocks", type=int, default=None)

    p_json = sub.add_parser("audit-json", parents=[common], help="Ejecuta auditoría integral desde un archivo JSON.")
    p_json.add_argument("json_path", type=Path, help="Ruta del JSON de especificación.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.command == "color":
        cmyk_dict = None
        if args.cmyk:
            vals = [float(v.strip()) for v in args.cmyk.split(",")]
            if len(vals) != 4:
                raise ValueError("--cmyk debe tener exactamente 4 valores: C,M,Y,K")
            cmyk_dict = {"c": vals[0], "m": vals[1], "y": vals[2], "k": vals[3]}
        spec = {
            "color_pairs": [
                {
                    "fg": args.fg,
                    "bg": args.bg,
                    "role": args.role,
                    "is_large_text": args.large_text,
                    "declared_cmyk": cmyk_dict,
                    "substrate": args.substrate,
                    "font_pt": args.font_pt,
                    "check_print_gamut": not args.no_print_gamut,
                }
            ]
        }
    elif args.command == "prepress":
        spec = {
            "print_specs": [
                {
                    "name": args.name,
                    "width_mm": args.width_mm,
                    "height_mm": args.height_mm,
                    "dpi": args.dpi,
                    "color_mode": args.color_mode,
                    "bleed_mm": args.bleed_mm,
                    "safe_margin_mm": args.safe_margin_mm,
                    "large_format": args.large_format,
                    "viewing_distance_m": args.distance_m,
                    "cap_height_mm": args.cap_height_mm,
                    "has_grommets_or_hem": args.grommets,
                    "hem_mm": args.hem_mm,
                    "fast_traffic": args.fast_traffic,
                }
            ]
        }
    elif args.command == "digital":
        boxes = [_parse_cli_box(b) for b in args.box]
        spec = {
            "digital_layouts": [
                {
                    "name": args.name,
                    "platform": args.platform,
                    "width_px": args.width,
                    "height_px": args.height,
                    "boxes": [asdict(b) for b in boxes],
                    "hierarchy_levels": args.hierarchy_levels,
                    "competing_text_blocks": args.text_blocks,
                }
            ]
        }
    else:
        spec = json.loads(args.json_path.read_text(encoding="utf-8"))

    report = run_full_audit(spec)
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(format_markdown_report(report))

    return 0 if report.verdict() in ("APPROVED", "APPROVED_WITH_CONDITIONS") else 2


if __name__ == "__main__":
    sys.exit(main())
