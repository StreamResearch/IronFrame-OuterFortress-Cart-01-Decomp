# @module: IronFrame.Dev.scripts.tests.test_s5_gold_certification
# @purpose: Offline unit tests for S5 Gold report validation and certify_s5_gold.py CLI gates
# @depends-on: json, pathlib, subprocess, sys, tempfile, unittest, typing, d4b_validation_helpers, nes_cli_common
# @exports: TestS5GoldCertification

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SCRIPTS_DIR.parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import certify_s5_gold as cs5g  # noqa: E402
import d4b_validation_helpers as d4bh  # noqa: E402
from nes_cli_common import GAME_ID  # noqa: E402

_EXPECTED_SHA256 = "79095355436222161cb3841ff9b5c7a572e77af11461935e433bd6e8dfd0f164"


def _valid_s5_payload() -> dict[str, Any]:
    return {
        "schemaVersion": 2,
        "gameId": GAME_ID,
        "generatedAtUtc": "2026-12-08T10:40:00.000Z",
        "isPassed": True,
        "mismatchedBytes": 0,
        "unresolvedFieldCount": 0,
        "matchedBinaryCount": 8,
        "fileSizeBytes": 131088,
        "crc32Hex": "25ba3d04",
        "sha256Hex": _EXPECTED_SHA256,
        "assertionsPassedCount": 7,
        "assertionsTotalCount": 7,
        "checks": [
            {"name": name, "isPassed": True, "detail": f"{name} ok"}
            for name in d4bh.REQUIRED_S5_CHECKS
        ],
        "notes": "Clean-room S5 archival Gold certification.",
    }


class TestS5GoldCertification(unittest.TestCase):
    def test_validate_s5_gold_report_valid_missing_and_real(self) -> None:
        ok_opt_real, msg_real = d4bh.validate_s5_gold_report(REPO_ROOT / "Dev" / "schemas", require_exists=True)
        self.assertTrue(ok_opt_real, msg_real)
        d4_s4_ok, d4_s4_msg = cs5g._check_d4_s4_reports(REPO_ROOT / "Dev" / "schemas")
        self.assertTrue(d4_s4_ok, d4_s4_msg)

        with tempfile.TemporaryDirectory(prefix="t_s5_val_") as tmp:
            sc = Path(tmp) / "schemas"
            sc.mkdir()
            self.assertTrue(d4bh.validate_s5_gold_report(sc, require_exists=False)[0])
            self.assertFalse(d4bh.validate_s5_gold_report(sc, require_exists=True)[0])

            (sc / "s5_gold_report.json").write_text(json.dumps(_valid_s5_payload(), indent=2), encoding="utf-8")
            ok_v, msg_v = d4bh.validate_s5_gold_report(sc, require_exists=True)
            self.assertTrue(ok_v, msg_v)

    def test_validate_s5_gold_report_rejects_invalid_and_leaks(self) -> None:
        with tempfile.TemporaryDirectory(prefix="t_s5_bad_") as tmp:
            sc = Path(tmp) / "schemas"
            sc.mkdir()
            rp = sc / "s5_gold_report.json"

            bad_cases: list[tuple[str, dict[str, Any]]] = []
            for key, val in (
                ("mismatchedBytes", 1), ("unresolvedFieldCount", 2), ("matchedBinaryCount", 7),
                ("fileSizeBytes", 131072), ("crc32Hex", "00000000"), ("sha256Hex", "0" * 64),
                ("isPassed", False), ("assertionsPassedCount", 6), ("extraBadKey", 1), ("passed", True),
            ):
                p = _valid_s5_payload()
                p[key] = val
                bad_cases.append((f"{key}={val}", p))

            p_missing = _valid_s5_payload()
            p_missing["checks"] = p_missing["checks"][:-1]
            p_missing["assertionsPassedCount"] = 6
            p_missing["assertionsTotalCount"] = 6
            bad_cases.append(("missing_required_check", p_missing))

            p_hex = _valid_s5_payload()
            p_hex["checks"][0]["detail"] = "dump=" + ("ab" * 65)
            bad_cases.append(("large_hex_blob", p_hex))

            p_leak = _valid_s5_payload()
            p_leak["notes"] = "brand " + "kon" + "ami leak"
            bad_cases.append(("trademark_leak", p_leak))

            p_pii = _valid_s5_payload()
            p_pii["notes"] = "C:\\Use" + "rs\\ja" + "nov\\x"
            bad_cases.append(("pii_leak", p_pii))

            for label, payload in bad_cases:
                rp.write_text(json.dumps(payload), encoding="utf-8")
                ok, msg = d4bh.validate_s5_gold_report(sc, require_exists=True)
                self.assertFalse(ok, f"Expected failure for {label}, got pass: {msg}")

    def test_certify_s5_gold_cli_synthetic_and_missing_media(self) -> None:
        with tempfile.TemporaryDirectory(prefix="t_s5_cli_") as tmp:
            troot = Path(tmp)
            out_dir, log_dir, empty_dir = troot / "out", troot / "logs", troot / "empty"
            empty_dir.mkdir()

            syn = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS_DIR / "certify_s5_gold.py"), "--offline-synthetic", "--out-dir", str(out_dir), "--log-dir", str(log_dir)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(syn.returncode, 0, f"{syn.stdout}\n{syn.stderr}")
            data = json.loads(syn.stdout)
            self.assertTrue(data["isPassed"])
            self.assertEqual(data["mismatchedBytes"], 0)
            self.assertEqual(data["unresolvedFieldCount"], 0)
            self.assertTrue((out_dir / "s5_gold_report.json").is_file())
            self.assertTrue((log_dir / "certify_s5_gold.log").is_file())

            miss = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS_DIR / "certify_s5_gold.py"), "--data-dir", str(empty_dir), "--log-dir", str(log_dir)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(miss.returncode, 2, f"{miss.stdout}\n{miss.stderr}")
            self.assertEqual(json.loads(miss.stdout)["errorCode"], "MISSING_CORPUS_MEDIA")


if __name__ == "__main__":
    unittest.main()
