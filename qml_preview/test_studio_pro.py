"""Tests for v4.1.0 Studio Pro modules: archetypes, codec, PNG card, OBS overlay, matches & auto-reset."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import dbd_randomizer as core
import appearance
import companion
import build_codec
import build_card_export
import obs_overlay
from stats_engine import BuildStatistics


class StudioProUnitTests(unittest.TestCase):
    def setUp(self):
        self.db = core.db_defaults()

    def test_all_companion_archetypes_and_pairs_exist_in_real_db(self):
        for side in ("KILLER", "SURVIVOR"):
            valid = set(core.all_unique_perks(self.db, side))
            common_key = "killer_common_perks" if side == "KILLER" else "surv_common_perks"
            valid.update(self.db.get(common_key, []))
            for a, b, _note in companion.PAIRS[side]:
                self.assertIn(a, valid, f"Missing pair perk {a} ({side})")
                self.assertIn(b, valid, f"Missing pair perk {b} ({side})")
            for arch in companion.ARCHETYPES[side]:
                if arch["key"] == "any":
                    self.assertEqual(companion.archetype_perks(self.db, side, "any"), [])
                else:
                    pool = companion.archetype_perks(self.db, side, arch["key"])
                    self.assertGreaterEqual(len(pool), 4, f"Archetype {side}/{arch['key']} too small")
                    self.assertTrue(all(p in valid for p in pool))

    def test_build_codec_round_trip_and_validation(self):
        for side, maker in (("KILLER", core.make_killer_build), ("SURVIVOR", core.make_survivor_build)):
            roster = list(self.db["killers" if side == "KILLER" else "survivors"])
            build = maker(self.db, roster[:5], perk_mode="mixed", addons_enabled=True, skin_enabled=True)
            code = build_codec.encode_build(build, empty=core.EMPTY, no_addons=core.NO_ADDONS)
            self.assertTrue(code.startswith("DBD4:"))
            decoded = build_codec.decode_build(code, self.db, core)
            self.assertEqual(decoded["side"], build["side"])
            self.assertEqual(decoded["char"], build["char"])
            self.assertEqual(decoded["perks"], build["perks"])
        for bad in ("", "hello", "DBD3:abc", "DBD4:", "DBD4:!!!notbase64!!!"):
            with self.assertRaises(ValueError):
                build_codec.decode_build(bad, self.db, core)

    def test_png_build_card_and_obs_overlay_export(self):
        build = core.make_killer_build(self.db, list(self.db["killers"])[:3], perk_mode="mixed", addons_enabled=True, skin_enabled=False)
        detail = {
            "char": build["char"],
            "side": "KILLER",
            "power": build["power_or_item"],
            "hasSkin": False,
            "skin": "",
            "challenge": "Без палет",
            "addonDetails": [
                {"slot": 1, "name": build["addons"][0], "raw": build["addons"][0], "filled": True},
                {"slot": 2, "name": build["addons"][1], "raw": build["addons"][1], "filled": True},
            ],
        }
        perks = [{"name": p, "raw": p, "filled": True, "locked": i == 0} for i, p in enumerate(build["perks"])]
        analysis = companion.analyze(self.db, build, empty=(core.EMPTY,))
        palette = appearance.palette("crimson")

        with tempfile.TemporaryDirectory() as tmp:
            png_path = build_card_export.render_build_card(detail, perks, palette, analysis=analysis, output_dir=Path(tmp) / "exports")
            self.assertTrue(png_path.is_file())
            with Image.open(png_path) as im:
                self.assertEqual(im.size, (1200, 640))

            obs_dir = Path(tmp) / "obs"
            overlay_html = obs_overlay.write_obs_files(obs_dir, detail, perks, palette)
            self.assertTrue(overlay_html.is_file())
            self.assertIn(build["char"], (obs_dir / "current_build.txt").read_text(encoding="utf-8"))
            parsed = json.loads((obs_dir / "current_build.json").read_text(encoding="utf-8"))
            self.assertEqual(parsed["char"], build["char"])
            self.assertEqual(len(parsed["perks"]), 4)
            self.assertIn("DBD Randomizer OBS Overlay", overlay_html.read_text(encoding="utf-8"))

    def test_match_win_loss_tracker_and_backcompat(self):
        old_stats = BuildStatistics({"KILLER": {"generated": 5}})
        self.assertEqual(old_stats.match_summary("KILLER")["total"], 0)
        old_stats.record_match("KILLER", "Медсестра", True)
        old_stats.record_match("KILLER", "Медсестра", True)
        old_stats.record_match("KILLER", "Медсестра", False)
        old_stats.record_match("KILLER", "Охотник", True)
        s = old_stats.match_summary("KILLER")
        self.assertEqual((s["wins"], s["losses"], s["winrate"], s["streak"], s["bestStreak"]), (3, 1, 75, 1, 2))
        restored = BuildStatistics(old_stats.serialize())
        self.assertEqual(restored.match_summary("KILLER"), s)
        self.assertEqual(restored.match_summary("SURVIVOR")["total"], 0)


class BridgeStudioProTests(unittest.TestCase):
    def setUp(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        self._app = QApplication.instance() or QApplication([])
        import native_backend
        self.cfg = core.default_config()
        self.db = core.db_defaults()
        self._tmp = tempfile.TemporaryDirectory()
        self._patches = [
            patch.object(core, "load_config", return_value=(self.cfg, False)),
            patch.object(core, "load_db", return_value=self.db),
            patch.object(core, "save_config", lambda c: None),
            patch.object(core, "APP_DIR", Path(self._tmp.name)),
            patch.object(native_backend.IconDownloadQueue, "request", lambda *a, **k: False),
        ]
        for p in self._patches:
            p.start()
        self.bridge = native_backend.QtBridge()

    def tearDown(self):
        self.bridge.close()
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def test_auto_reset_triggers_when_all_killers_reached(self):
        killers = sorted(self.db["killers"])[:3]
        self.bridge._owned["K"] = set(killers)
        self.bridge.setRole("killer")
        self.bridge.setRotationEnabled(True)
        self.bridge.setRotationAutoReset(True)
        seen_cycle_reset = False
        for _ in range(3):
            self.bridge.generate()
            if self.bridge.rotationStats["justReset"]:
                seen_cycle_reset = True
        self.assertTrue(seen_cycle_reset)
        self.assertEqual(self.bridge.rotationStats["killerSeen"], 0)
        self.assertEqual(self.bridge.rotationStats["killerCycles"], 1)
        self.assertEqual(self.bridge.rotationStats["survivorCycles"], 0)

    def test_archetype_and_code_import_and_match_record(self):
        self.bridge.setRole("killer")
        self.bridge.setArchetype("hex")
        self.bridge.generate()
        hex_perks = [p["name"] for p in self.bridge.perks if p["name"].startswith("Порча:")]
        self.assertEqual(len(hex_perks), 4)
        code = build_codec.encode_build(self.bridge.build, empty=core.EMPTY, no_addons=core.NO_ADDONS)
        self.bridge.setRole("survivor")
        self.assertTrue(self.bridge.importBuildCode(code))
        self.assertEqual(self.bridge.role, "killer")
        self.bridge.recordMatch(True)
        self.assertEqual(self.bridge.matchStats["wins"], 1)
        self.bridge.toggleOption("obs_overlay")
        self.assertTrue((Path(self._tmp.name) / "obs_overlay" / "overlay.html").is_file())


if __name__ == "__main__":
    unittest.main()
