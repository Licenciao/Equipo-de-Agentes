#!/usr/bin/env python3
"""
Suite de pruebas unitarias, invariantes matemáticos y casos hostiles OOD (Ultron)
para gutenberg_auditor.py (100% biblioteca estándar unittest).

Ejecución local:
    python3 -m unittest AGENTES_IA/tools/test_gutenberg_auditor.py -v
"""

from __future__ import annotations

import json
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gutenberg_auditor import (
    BoundingBox,
    CMYK,
    RGB,
    apca_contrast_lc,
    audit_color_pair,
    audit_digital_layout,
    audit_print_spec,
    ciede2000,
    parse_hex_color,
    run_full_audit,
    simulate_cvd,
    srgb_to_lab,
    srgb_to_oklch,
    wcag_contrast_ratio,
)


class TestColorimetryAndInvariants(unittest.TestCase):
    def test_wcag_black_white_exact_bounds(self) -> None:
        cr = wcag_contrast_ratio(parse_hex_color("#000000"), parse_hex_color("#FFFFFF"))
        self.assertAlmostEqual(cr, 21.0, places=4)
        self.assertAlmostEqual(
            wcag_contrast_ratio(parse_hex_color("#176B58"), parse_hex_color("#176B58")),
            1.0,
            places=6,
        )

    def test_repo_valhalla_colors_regression(self) -> None:
        # Casos reales documentados en STITCH_FRONTEND_GUIDE.md
        m_primary, f_primary = audit_color_pair("#176B58", "#FFFFFF", role="valhalla_primary")
        self.assertAlmostEqual(m_primary["wcag_cr"], 6.40, delta=0.05)
        self.assertTrue(m_primary["wcag_aa_normal"])
        self.assertFalse(any(f.severity in ("CRITICA", "ALTA") for f in f_primary))

        m_accent, f_accent = audit_color_pair("#D97706", "#FFFFFF", role="valhalla_accent")
        self.assertAlmostEqual(m_accent["wcag_cr"], 3.19, delta=0.05)
        self.assertFalse(m_accent["wcag_aa_normal"])
        self.assertTrue(any(f.id == "COL-WCAG-valhalla_accent" and f.severity == "ALTA" for f in f_accent))

    def test_neon_green_gamut_clipping_and_contrast(self) -> None:
        m_white, f_white = audit_color_pair("#00E5A0", "#FFFFFF", role="neon_on_white")
        self.assertAlmostEqual(m_white["wcag_cr"], 1.65, delta=0.05)
        self.assertEqual(m_white["gamut_cmyk_risk"], "ALTO")
        self.assertTrue(any(f.severity == "CRITICA" for f in f_white))
        self.assertTrue(any(f.id == "COL-GAMUT-neon_on_white" for f in f_white))

        m_dark, _ = audit_color_pair("#00E5A0", "#111827", role="neon_on_dark")
        self.assertAlmostEqual(m_dark["wcag_cr"], 10.74, delta=0.10)
        self.assertTrue(m_dark["wcag_aaa_normal"])

    def test_apca_polarity_asymmetry(self) -> None:
        lc_bow, pol_bow = apca_contrast_lc(parse_hex_color("#000000"), parse_hex_color("#FFFFFF"))
        lc_wob, pol_wob = apca_contrast_lc(parse_hex_color("#FFFFFF"), parse_hex_color("#000000"))
        self.assertEqual(pol_bow, "BoW")
        self.assertEqual(pol_wob, "WoB")
        self.assertGreater(lc_bow, 100.0)
        self.assertLess(lc_wob, -100.0)

    def test_oklch_and_ciede2000_invariants(self) -> None:
        L_w, C_w, _ = srgb_to_oklch(parse_hex_color("#FFFFFF"))
        self.assertAlmostEqual(L_w, 1.0, places=4)
        self.assertAlmostEqual(C_w, 0.0, places=4)

        lab1 = srgb_to_lab(parse_hex_color("#176B58"))
        lab2 = srgb_to_lab(parse_hex_color("#D97706"))
        self.assertAlmostEqual(ciede2000(lab1, lab1), 0.0, places=6)
        self.assertAlmostEqual(ciede2000(lab1, lab2), ciede2000(lab2, lab1), places=6)
        self.assertGreater(ciede2000(lab1, lab2), 30.0)

    def test_cvd_preserves_white_and_black(self) -> None:
        for def_name in ("protanopia", "deuteranopia", "tritanopia"):
            self.assertEqual(simulate_cvd(RGB(255, 255, 255), def_name), RGB(255, 255, 255))
            self.assertEqual(simulate_cvd(RGB(0, 0, 0), def_name), RGB(0, 0, 0))

    def test_cmyk_tac_and_four_ink_small_text(self) -> None:
        _, findings = audit_color_pair(
            "#111111",
            "#FFFFFF",
            role="small_legal",
            declared_cmyk=CMYK(80, 80, 80, 90),
            substrate="coated",
            font_pt=9.0,
        )
        ids = {f.id for f in findings}
        self.assertIn("COL-TAC-small_legal", ids)
        self.assertIn("COL-BLACK-small_legal", ids)


class TestPrepressAndLargeFormat(unittest.TestCase):
    def test_commercial_a4_valid_passes(self) -> None:
        m, findings = audit_print_spec(
            name="volante_a4",
            width_mm=210,
            height_mm=297,
            dpi=300,
            color_mode="CMYK",
            bleed_mm=3.0,
            safe_margin_mm=8.0,
            large_format=False,
        )
        self.assertEqual(m["trim_px"], [2480, 3508])
        self.assertEqual(m["bleed_px"], [2551, 3579])
        self.assertEqual(findings, [])

    def test_large_format_300dpi_trap_and_missing_hem(self) -> None:
        m, findings = audit_print_spec(
            name="lona_3x1m",
            width_mm=3000,
            height_mm=1000,
            dpi=300,
            color_mode="RGB",
            bleed_mm=0.0,
            safe_margin_mm=20.0,
            large_format=True,
            viewing_distance_m=15.0,
            cap_height_mm=40.0,
            has_grommets_or_hem=True,
            hem_mm=0.0,
        )
        self.assertGreater(m["estimated_uncompressed_mb"], 1000.0)
        ids = {f.id for f in findings}
        self.assertIn("PRT-MODE-lona_3x1m", ids)
        self.assertIn("PRT-LFDPI-TRAP-lona_3x1m", ids)
        self.assertIn("PRT-LEGIB-lona_3x1m", ids)
        self.assertIn("PRT-HEM-lona_3x1m", ids)
        self.assertIn("PRT-LFSAFE-lona_3x1m", ids)


class TestDigitalSafeZonesAndDistortion(unittest.TestCase):
    def test_reels_right_and_bottom_overlay_invasion(self) -> None:
        _, findings = audit_digital_layout(
            name="reel_promo",
            platform="reels_9_16",
            width_px=1080,
            height_px=1920,
            boxes=[
                BoundingBox(label="CTA", x=850, y=1550, w=200, h=120),
                BoundingBox(label="Logo", x=120, y=400, w=300, h=100, is_logo_or_photo=True, original_ratio=2.0),
            ],
            hierarchy_levels=4,
            competing_text_blocks=6,
        )
        ids = {f.id for f in findings}
        self.assertIn("DIG-SAFE-reel_promo-CTA", ids)
        self.assertIn("DIG-DISTORT-reel_promo-Logo", ids)
        self.assertIn("DIG-COG-LVL-reel_promo", ids)
        self.assertIn("DIG-COG-BLK-reel_promo", ids)

    def test_sample_campaign_json_runs_cleanly(self) -> None:
        sample_path = Path(__file__).with_name("sample_campaign_audit.json")
        spec = json.loads(sample_path.read_text(encoding="utf-8"))
        report = run_full_audit(spec)
        self.assertIn(report.verdict(), ("CHANGES_REQUESTED", "REJECTED_REDESIGN"))
        self.assertGreater(len(report.findings), 0)


class TestUltronHostileOODInputs(unittest.TestCase):
    def test_rejects_malformed_hex_and_non_finite_values(self) -> None:
        for bad in ("#FFF", "176B58", "#GGGGGG", "#12345678", ""):
            with self.assertRaises(ValueError):
                parse_hex_color(bad)

        with self.assertRaises(ValueError):
            CMYK(math.nan, 0, 0, 0)
        with self.assertRaises(ValueError):
            CMYK(105, 0, 0, 0)
        with self.assertRaises(ValueError):
            audit_print_spec("bad", width_mm=0, height_mm=100, dpi=300, color_mode="CMYK", bleed_mm=3, safe_margin_mm=5)
        with self.assertRaises(ValueError):
            audit_print_spec("inf", width_mm=100, height_mm=100, dpi=math.inf, color_mode="CMYK", bleed_mm=3, safe_margin_mm=5)
        with self.assertRaises(ValueError):
            BoundingBox("zero", x=0, y=0, w=0, h=50)


if __name__ == "__main__":
    unittest.main()
