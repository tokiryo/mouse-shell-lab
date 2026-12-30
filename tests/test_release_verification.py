"""Regression tests for tokiryo/mouse-shell-lab Issues #1 and #2.

Covers:
- Repository root LICENSE and README.md invariants (Issue #1 & #2).
- Release archive (MouseShellLab.zip) verification for:
  - Bundled boards including scyrox_v6 (Issue #1-1)
  - Board ID validation in addin_helpers.load_and_inspect_json (Issue #1-1)
  - Null / non-numeric / non-finite / non-dict param safety (Issue #1-2)
  - _busy reset on fireCustomEvent exception or False return (Issue #1-3)
  - MouseShellLab.manifest Unix external_attr 0o100644 (S_IFREG) (Issue #2-1)
  - No references to non-bundled tools/package_fusion_addin.py in README (Issue #2-2)
  - Bundled LICENSE + CC BY-SA 4.0 ATTRIBUTION.txt (Issue #2-3)
  - Safe archive path validation (ZipSlip protection) and CLI exit codes
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

import verify_release_zip as verifier  # noqa: E402


FIXED_ADDIN_HELPERS = r'''
import json
import math
import os
import sys

VALID_SCHEMAS = ("mouse-shell-config-v1", "p1-shell-config-v1")


def _get_registry():
    here = os.path.dirname(os.path.realpath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    from boards import registry
    return registry


def _parse_param_float(params, key, default):
    val = params.get(key)
    if val is None:
        return float(default)
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"params.{key} must be numeric")
    fval = float(val)
    if not math.isfinite(fval):
        raise ValueError(f"params.{key} must be finite")
    return fval


def load_and_inspect_json(json_path):
    with open(json_path, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    if not isinstance(raw, dict):
        return {"ok": False, "error": "root must be object", "warnings": [], "config": None, "summary": None}
    for section in ("params", "styling", "shape"):
        sec_val = raw.get(section)
        if sec_val is not None and not isinstance(sec_val, dict):
            return {"ok": False, "error": f"{section} must be object", "warnings": [], "config": None, "summary": None}
    hw = raw.get("hardware")
    hw_id = hw.get("id") if isinstance(hw, dict) else None
    raw_board_id = raw["hardware_id"] if ("hardware_id" in raw and raw["hardware_id"] is not None) else hw_id
    reg = _get_registry()
    try:
        board_id = reg.resolve_board_id(raw_board_id)
    except KeyError:
        return {"ok": False, "error": f"Unsupported board_id: {raw_board_id!r}. Please update MouseShellLab.zip.", "warnings": [], "config": None, "summary": None}
    params = raw.get("params") or {}
    try:
        wall_mm = _parse_param_float(params, "shell_wall_mm", 1.2)
        floor_mm = _parse_param_float(params, "floor_mm", 1.0)
        btn_gap_mm = _parse_param_float(params, "button_gap_mm", 0.6)
    except ValueError as exc:
        return {"ok": False, "error": str(exc), "warnings": [], "config": None, "summary": None}
    return {
        "ok": True,
        "error": None,
        "warnings": [],
        "config": raw,
        "summary": {
            "board_id": board_id,
            "board_label": reg.BOARD_LABELS[board_id],
            "wall_mm": wall_mm,
            "floor_mm": floor_mm,
            "btn_gap_mm": btn_gap_mm,
        },
    }
'''

BUGGY_ADDIN_HELPERS_UNVALIDATED_BOARD = FIXED_ADDIN_HELPERS.replace(
    '    try:\n        board_id = reg.resolve_board_id(raw_board_id)\n    except KeyError:\n        return {"ok": False, "error": f"Unsupported board_id: {raw_board_id!r}. Please update MouseShellLab.zip.", "warnings": [], "config": None, "summary": None}',
    '    board_id = str(raw_board_id or "op1_8kv2")',
).replace(
    '"board_label": reg.BOARD_LABELS[board_id],',
    '"board_label": reg.BOARD_LABELS.get(board_id, board_id),',
)

BUGGY_ADDIN_HELPERS_NULL_CRASH = FIXED_ADDIN_HELPERS.replace(
    '    try:\n        wall_mm = _parse_param_float(params, "shell_wall_mm", 1.2)\n        floor_mm = _parse_param_float(params, "floor_mm", 1.0)\n        btn_gap_mm = _parse_param_float(params, "button_gap_mm", 0.6)\n    except ValueError as exc:\n        return {"ok": False, "error": str(exc), "warnings": [], "config": None, "summary": None}',
    '    wall_mm = float(params.get("shell_wall_mm", 1.2))\n    floor_mm = float(params.get("floor_mm", 1.0))\n    btn_gap_mm = float(params.get("button_gap_mm", 0.6))',
)

BUGGY_ADDIN_HELPERS_NONDICT_CRASH = FIXED_ADDIN_HELPERS.replace(
    '    for section in ("params", "styling", "shape"):\n        sec_val = raw.get(section)\n        if sec_val is not None and not isinstance(sec_val, dict):\n            return {"ok": False, "error": f"{section} must be object", "warnings": [], "config": None, "summary": None}',
    '    _ = (raw.get("styling") or {}).get("split_ctrl_yz")',
)

FIXED_ADDIN_MAIN = r'''
import json
import threading
import adsk.core
import adsk.fusion

EVENT_ID = "MouseShellLabBuildEvent"
ADDIN_VERSION = "2.1.0"
_app = None
_stop_event = None
_busy = False
_busy_lock = threading.Lock()


class _BuildEventHandler(adsk.core.CustomEventHandler):
    def notify(self, args: adsk.core.CustomEventArgs):
        pass


class _BuildJsonCommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def notify(self, args: adsk.core.CommandCreatedEventArgs):
        pass


class _BuildJsonInputChangedHandler(adsk.core.InputChangedEventHandler):
    def notify(self, args: adsk.core.InputChangedEventArgs):
        pass


class _BuildJsonValidateHandler(adsk.core.ValidateInputsEventHandler):
    def notify(self, args: adsk.core.ValidateInputsEventArgs):
        pass


class _BuildJsonExecuteHandler(adsk.core.CommandEventHandler):
    def notify(self, args: adsk.core.CommandEventArgs) -> adsk.fusion.Design:
        pass


def _http_json(method, path, payload=None, timeout=2.0):
    return {}


def _post_report(job_id, report):
    pass


def _poll_loop():
    global _busy
    backoff = 1.0
    while _stop_event and not _stop_event.is_set():
        with _busy_lock:
            is_busy = _busy
        try:
            res = _http_json("GET", "/api/fusion/next-job", payload=None, timeout=2.0)
            job = res.get("job") if isinstance(res, dict) else None
            if job and not is_busy and _app is not None:
                with _busy_lock:
                    _busy = True
                fired = False
                try:
                    fired = _app.fireCustomEvent(EVENT_ID, json.dumps(job, ensure_ascii=False)) is not False
                finally:
                    if not fired:
                        with _busy_lock:
                            _busy = False
                        if isinstance(job, dict) and job.get("id"):
                            _post_report(job["id"], {"status": "failed"})
        except Exception:
            backoff = min(3.0, backoff + 0.5)
        if _stop_event:
            _stop_event.wait(backoff)
'''

BUGGY_ADDIN_MAIN_RAISE_LEAK = FIXED_ADDIN_MAIN.replace(
    '                fired = False\n                try:\n                    fired = _app.fireCustomEvent(EVENT_ID, json.dumps(job, ensure_ascii=False)) is not False\n                finally:\n                    if not fired:\n                        with _busy_lock:\n                            _busy = False\n                        if isinstance(job, dict) and job.get("id"):\n                            _post_report(job["id"], {"status": "failed"})',
    '                _app.fireCustomEvent(EVENT_ID, json.dumps(job, ensure_ascii=False))',
)

BUGGY_ADDIN_MAIN_FALSE_LEAK = FIXED_ADDIN_MAIN.replace(
    '                    fired = _app.fireCustomEvent(EVENT_ID, json.dumps(job, ensure_ascii=False)) is not False',
    '                    _app.fireCustomEvent(EVENT_ID, json.dumps(job, ensure_ascii=False))\n                    fired = True',
)

BOARD_REGISTRY_CODE = r'''
BOARD_LABELS = {
    "op1_8kv2": "OP1 8k v2 (有線)",
    "mchose_l7": "MCHOSE L7 (wh 21mm)",
    "mchose_l7_wh23": "MCHOSE L7 (wh 23mm)",
    "scyrox_v6": "Scyrox V6",
}


def resolve_board_id(raw):
    if raw is None or raw == "":
        return "op1_8kv2"
    if not isinstance(raw, str):
        raise KeyError(raw)
    if raw == "default":
        return "op1_8kv2"
    if raw not in BOARD_LABELS:
        raise KeyError(raw)
    return raw
'''

GOOD_MANIFEST = json.dumps(
    {
        "autodeskProduct": "Fusion",
        "type": "addin",
        "id": "a7f3c910-6b4e-4d28-9e11-3c8a5d2e1b09",
        "author": "Mouse Shell Lab",
        "version": "2.1.0",
        "runOnStartup": True,
        "supportedOS": "windows|mac",
        "editEnabled": True,
    },
    indent=2,
)

GOOD_README = "# Mouse Shell Lab\n\nSupports OP1 8k v2, MCHOSE L7, and Scyrox V6.\n"
GOOD_LICENSE = (
    "MIT License\n\n"
    "Subdivision operators (operator_mirror.npz, operator_free.npz) are licensed under "
    "CC BY-SA 4.0: https://creativecommons.org/licenses/by-sa/4.0/\n"
)
GOOD_ATTRIBUTION = (
    "Derived from Mouse Shape Tester Megapack by Scout339\n"
    "https://www.printables.com/model/113133-mouse-shape-tester-megapack\n"
    "Licensed under Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0):\n"
    "https://creativecommons.org/licenses/by-sa/4.0/\n"
)


def _write_zip_entry(zf: zipfile.ZipFile, arcname: str, data: bytes, mode: int = 0o100644) -> None:
    zi = zipfile.ZipInfo(arcname)
    zi.compress_type = zipfile.ZIP_DEFLATED
    zi.external_attr = mode << 16
    zf.writestr(zi, data)


def _build_synthetic_zip(
    out_path: Path,
    *,
    boards=verifier.EXPECTED_BOARDS,
    manifest_mode: int = 0o100644,
    manifest_text: str | None = None,
    readme_text: str = GOOD_README,
    include_license: bool = True,
    license_text: str = GOOD_LICENSE,
    addin_helpers_code: str = FIXED_ADDIN_HELPERS,
    addin_main_code: str = FIXED_ADDIN_MAIN,
    extra_entries=(),
) -> Path:
    root = verifier.BUNDLE_ROOT
    if manifest_text is None:
        manifest_text = GOOD_MANIFEST
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        _write_zip_entry(zf, f"{root}/MouseShellLab.py", addin_main_code.encode("utf-8"))
        _write_zip_entry(zf, f"{root}/MouseShellLab.manifest", manifest_text.encode("utf-8"), mode=manifest_mode)
        _write_zip_entry(zf, f"{root}/addin_helpers.py", addin_helpers_code.encode("utf-8"))
        _write_zip_entry(zf, f"{root}/README.md", readme_text.encode("utf-8"))
        if include_license:
            _write_zip_entry(zf, f"{root}/LICENSE", license_text.encode("utf-8"))
        _write_zip_entry(zf, f"{root}/install_mac.command", b"#!/bin/bash\n", mode=0o100755)
        _write_zip_entry(zf, f"{root}/install_win.bat", b"@echo off\r\n")
        _write_zip_entry(zf, f"{root}/boards/__init__.py", b"")
        _write_zip_entry(zf, f"{root}/boards/registry.py", BOARD_REGISTRY_CODE.encode("utf-8"))
        for b in boards:
            _write_zip_entry(zf, f"{root}/boards/{b}/__init__.py", b"")
            _write_zip_entry(zf, f"{root}/boards/{b}/assets/hardware.f3d", b"F3D")
            _write_zip_entry(zf, f"{root}/boards/{b}/assets/hw_summary.json", b"{}")
        _write_zip_entry(zf, f"{root}/gui/assets/msl/ATTRIBUTION.txt", GOOD_ATTRIBUTION.encode("utf-8"))
        _write_zip_entry(zf, f"{root}/gui/assets/msl/operator_free.npz", b"NPZ")
        _write_zip_entry(zf, f"{root}/gui/assets/msl/operator_mirror.npz", b"NPZ")
        _write_zip_entry(zf, f"{root}/templates/default_outer.f3d", b"F3D")
        for arcname, payload, mode in extra_entries:
            _write_zip_entry(zf, arcname, payload, mode=mode)
    return out_path


def _by_id(results):
    return {r.check_id: r for r in results}


class TestRepoMetadata(unittest.TestCase):
    def test_repo_license_and_readme_pass(self):
        results = _by_id(verifier.verify_repo_files(REPO_ROOT))
        self.assertTrue(results["repo.license"].passed, results["repo.license"].details)
        self.assertTrue(results["repo.readme"].passed, results["repo.readme"].details)


class TestReleaseZipVerification(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="msl_test_")
        self.tmp_dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _verify_json(self, **bundle):
        zp = _build_synthetic_zip(self.tmp_dir / "case.zip", **bundle)
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = verifier.main([str(zp), "--json"])
        report = json.loads(buf.getvalue())
        self.assertEqual(rc, 0 if report["ok"] else 1)
        return {r["check_id"]: r["details"] for r in report["checks"] if not r["passed"]}

    def test_fixed_bundle_passes_all_checks(self):
        zp = _build_synthetic_zip(self.tmp_dir / "MouseShellLab_fixed.zip")
        results = verifier.verify_release_zip(zp)
        failed = [r for r in results if not r.passed]
        self.assertEqual(failed, [], f"Expected all checks to pass, failed: {failed}")

    def test_v2_0_0_style_broken_bundle_catches_all_issue_1_and_2_defects(self):
        zp = _build_synthetic_zip(
            self.tmp_dir / "MouseShellLab_v200_broken.zip",
            boards=("op1_8kv2", "mchose_l7", "mchose_l7_wh23"),
            manifest_mode=0o600,  # missing S_IFREG + owner-only read/write
            readme_text="# Mouse Shell Lab\n\n`python3 tools/package_fusion_addin.py --install`\n",
            include_license=False,
            addin_helpers_code=BUGGY_ADDIN_HELPERS_UNVALIDATED_BOARD.replace(
                '    try:\n        wall_mm = _parse_param_float(params, "shell_wall_mm", 1.2)\n        floor_mm = _parse_param_float(params, "floor_mm", 1.0)\n        btn_gap_mm = _parse_param_float(params, "button_gap_mm", 0.6)\n    except ValueError as exc:\n        return {"ok": False, "error": str(exc), "warnings": [], "config": None, "summary": None}',
                '    wall_mm = float(params.get("shell_wall_mm", 1.2))\n    floor_mm = float(params.get("floor_mm", 1.0))\n    btn_gap_mm = float(params.get("button_gap_mm", 0.6))',
            ),
            addin_main_code=BUGGY_ADDIN_MAIN_RAISE_LEAK,
        )
        res = _by_id(verifier.verify_release_zip(zp))
        for cid in (
            "zip.manifest_attr",
            "zip.readme_no_missing_scripts",
            "zip.license_and_attribution",
            "zip.boards_bundled",
            "addin.board_validation",
            "addin.null_and_malformed_params",
            "addin.fire_custom_event_busy_guard",
        ):
            self.assertFalse(res[cid].passed, f"Expected {cid} to fail on broken v2.0.0-style archive")

    def test_manifest_requires_json_object(self):
        keys = ["autodeskProduct", "type", "version", "supportedOS"]
        for root in (keys, " ".join(keys), None, True, 42):
            with self.subTest(root=root):
                failures = self._verify_json(manifest_text=json.dumps(root))
                self.assertEqual(set(failures), {"zip.manifest_attr"})
                self.assertIn("JSON object", failures["zip.manifest_attr"][0])

    def test_manifest_object_still_requires_keys(self):
        manifest = json.loads(GOOD_MANIFEST)
        del manifest["version"]
        failures = self._verify_json(manifest_text=json.dumps(manifest))
        self.assertIn("version", failures["zip.manifest_attr"][0])

    def test_manifest_missing_s_ifreg_fails(self):
        zp = _build_synthetic_zip(self.tmp_dir / "bad_manifest.zip", manifest_mode=0o600)
        res = _by_id(verifier.verify_release_zip(zp))
        self.assertFalse(res["zip.manifest_attr"].passed)
        self.assertTrue(any("S_IFREG" in d for d in res["zip.manifest_attr"].details))

    def test_manifest_owner_only_0100600_fails(self):
        zp = _build_synthetic_zip(self.tmp_dir / "bad_manifest_0600.zip", manifest_mode=0o100600)
        res = _by_id(verifier.verify_release_zip(zp))
        self.assertFalse(res["zip.manifest_attr"].passed)

    def test_readme_with_missing_packaging_script_fails(self):
        zp = _build_synthetic_zip(
            self.tmp_dir / "bad_readme.zip",
            readme_text="Run `python3 tools/package_fusion_addin.py` to build.",
        )
        res = _by_id(verifier.verify_release_zip(zp))
        self.assertFalse(res["zip.readme_no_missing_scripts"].passed)

    def test_missing_zip_license_fails(self):
        zp = _build_synthetic_zip(self.tmp_dir / "no_license.zip", include_license=False)
        res = _by_id(verifier.verify_release_zip(zp))
        self.assertFalse(res["zip.license_and_attribution"].passed)

    def test_license_without_cc_by_sa_scope_fails(self):
        zp = _build_synthetic_zip(self.tmp_dir / "mit_only_license.zip", license_text="MIT License only\n")
        res = _by_id(verifier.verify_release_zip(zp))
        self.assertFalse(res["zip.license_and_attribution"].passed)

    def test_missing_scyrox_v6_board_fails(self):
        zp = _build_synthetic_zip(
            self.tmp_dir / "no_scyrox.zip",
            boards=("op1_8kv2", "mchose_l7", "mchose_l7_wh23"),
        )
        res = _by_id(verifier.verify_release_zip(zp))
        self.assertFalse(res["zip.boards_bundled"].passed)
        self.assertTrue(any("scyrox_v6" in d for d in res["zip.boards_bundled"].details))

    def test_unvalidated_board_id_fails(self):
        zp = _build_synthetic_zip(
            self.tmp_dir / "unvalidated_board.zip",
            addin_helpers_code=BUGGY_ADDIN_HELPERS_UNVALIDATED_BOARD,
        )
        res = _by_id(verifier.verify_release_zip(zp))
        self.assertFalse(res["addin.board_validation"].passed)

    def test_null_param_typeerror_fails(self):
        zp = _build_synthetic_zip(
            self.tmp_dir / "null_crash.zip",
            addin_helpers_code=BUGGY_ADDIN_HELPERS_NULL_CRASH,
        )
        res = _by_id(verifier.verify_release_zip(zp))
        self.assertFalse(res["addin.null_and_malformed_params"].passed)
        self.assertTrue(any("TypeError" in d for d in res["addin.null_and_malformed_params"].details))

    def test_nondict_section_crash_fails(self):
        zp = _build_synthetic_zip(
            self.tmp_dir / "nondict_crash.zip",
            addin_helpers_code=BUGGY_ADDIN_HELPERS_NONDICT_CRASH,
        )
        res = _by_id(verifier.verify_release_zip(zp))
        self.assertFalse(res["addin.null_and_malformed_params"].passed)

    def test_poll_loop_must_fire_once_for_the_expected_job_in_each_scenario(self):
        fire = "_app.fireCustomEvent(EVENT_ID, json.dumps(job, ensure_ascii=False))"
        for case, replacement in (
            ("no event", "False"),
            ("wrong event", fire.replace("EVENT_ID", "'other'")),
            ("wrong job", fire.replace("job", "{'id': 'other'}")),
            ("invalid JSON", "_app.fireCustomEvent(EVENT_ID, 'invalid')"),
            ("non-object", "_app.fireCustomEvent(EVENT_ID, '[]')"),
            ("duplicate", f"{fire} or {fire}"),
        ):
            with self.subTest(case=case):
                code = FIXED_ADDIN_MAIN.replace(fire, replacement)
                failures = self._verify_json(addin_main_code=code)
                self.assertEqual(set(failures), {"addin.fire_custom_event_busy_guard"})
                details = failures["addin.fire_custom_event_busy_guard"]
                self.assertTrue(any("fire_returns_false" in d for d in details), details)
                self.assertEqual(any("fire_raises" in d for d in details), case != "duplicate")

    def test_no_op_poll_loop_fails_both_scenarios(self):
        failures = self._verify_json(addin_main_code=FIXED_ADDIN_MAIN + "\ndef _poll_loop(): pass\n")
        details = failures["addin.fire_custom_event_busy_guard"]
        self.assertTrue(any("fire_raises" in d for d in details))
        self.assertTrue(any("fire_returns_false" in d for d in details))

    def test_poll_loop_must_set_busy_before_firing(self):
        code = FIXED_ADDIN_MAIN.replace("_busy = True", "_busy = False")
        failures = self._verify_json(addin_main_code=code)
        self.assertIn("addin.fire_custom_event_busy_guard", failures)

    def test_module_logs_do_not_corrupt_probe_results(self):
        helpers = "print('helpers loaded')\n" + FIXED_ADDIN_HELPERS.replace(
            "    with open(", "    print('checking config')\n    with open("
        )
        main = "print('addin loaded')\n" + FIXED_ADDIN_MAIN.replace(
            "    global _busy", "    print('polling')\n    global _busy"
        )
        self.assertEqual(self._verify_json(addin_helpers_code=helpers, addin_main_code=main), {})

    def test_logs_do_not_hide_import_failures(self):
        code = 'ADDIN_VERSION = "2.1.0"\nprint("loading")\nraise RuntimeError("broken import")'
        failures = self._verify_json(addin_helpers_code=code, addin_main_code=code)
        self.assertEqual(len(failures), 3)
        for details in failures.values():
            self.assertIn("broken import", details[0])

    def test_invalid_probe_results_are_reported_per_check(self):
        for probe, checks in (
            ("_ADDIN_HELPERS_PROBE", {"addin.board_validation", "addin.null_and_malformed_params"}),
            ("_POLL_LOOP_PROBE", {"addin.fire_custom_event_busy_guard"}),
        ):
            for output in ("not JSON", "[]", "{}", ""):
                code = f"import os; os.write(1, {output.encode()!r})"
                with self.subTest(probe=probe, output=output), patch.object(verifier, probe, code):
                    failures = self._verify_json()
                    self.assertEqual(set(failures), checks)
                    for details in failures.values():
                        self.assertTrue(details)

    def test_fire_custom_event_exception_busy_leak_fails(self):
        zp = _build_synthetic_zip(
            self.tmp_dir / "busy_raise_leak.zip",
            addin_main_code=BUGGY_ADDIN_MAIN_RAISE_LEAK,
        )
        res = _by_id(verifier.verify_release_zip(zp))
        self.assertFalse(res["addin.fire_custom_event_busy_guard"].passed)

    def test_fire_custom_event_false_return_busy_leak_fails(self):
        zp = _build_synthetic_zip(
            self.tmp_dir / "busy_false_leak.zip",
            addin_main_code=BUGGY_ADDIN_MAIN_FALSE_LEAK,
        )
        res = _by_id(verifier.verify_release_zip(zp))
        self.assertFalse(res["addin.fire_custom_event_busy_guard"].passed)

    def test_zip_slip_path_traversal_rejected(self):
        zp = _build_synthetic_zip(
            self.tmp_dir / "zipslip.zip",
            extra_entries=(("../escape.txt", b"nope", 0o100644),),
        )
        res = _by_id(verifier.verify_release_zip(zp))
        self.assertIn("zip.safe_paths", res)
        self.assertFalse(res["zip.safe_paths"].passed)

    def test_zip_slip_backslash_traversal_rejected(self):
        for idx, bad_name in enumerate((r"..\escape.txt", r"MouseShellLab\..\..\escape.txt")):
            zp = _build_synthetic_zip(
                self.tmp_dir / f"zipslip_bs_{idx}.zip",
                extra_entries=((bad_name, b"nope", 0o100644),),
            )
            res = _by_id(verifier.verify_release_zip(zp))
            self.assertIn("zip.safe_paths", res)
            self.assertFalse(res["zip.safe_paths"].passed, f"Expected {bad_name!r} to be rejected")

    def test_zip_slip_windows_drive_letter_rejected(self):
        for idx, bad_name in enumerate(("C:/Windows/evil.txt", r"C:\evil.txt", "D:relative.txt")):
            zp = _build_synthetic_zip(
                self.tmp_dir / f"zipslip_drv_{idx}.zip",
                extra_entries=((bad_name, b"nope", 0o100644),),
            )
            res = _by_id(verifier.verify_release_zip(zp))
            self.assertIn("zip.safe_paths", res)
            self.assertFalse(res["zip.safe_paths"].passed, f"Expected {bad_name!r} to be rejected")

    def test_cli_exit_codes_and_json_output(self):
        good_zip = _build_synthetic_zip(self.tmp_dir / "good.zip")
        bad_zip = _build_synthetic_zip(self.tmp_dir / "bad.zip", manifest_mode=0o600)

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = verifier.main([str(good_zip), "--repo-root", str(REPO_ROOT), "--json"])
        self.assertEqual(rc, 0)
        payload = json.loads(buf.getvalue())
        self.assertTrue(payload["ok"])

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = verifier.main([str(bad_zip), "--json"])
        self.assertEqual(rc2, 1)
        payload2 = json.loads(buf2.getvalue())
        self.assertFalse(payload2["ok"])

    def test_version_consistency_passes_and_detects_drift_or_bad_semver(self):
        good_zip = _build_synthetic_zip(self.tmp_dir / "v210.zip")
        res_ok = _by_id(verifier.verify_release_zip(good_zip, expected_version="2.1.0"))
        self.assertTrue(res_ok["addin.version_consistency"].passed)

        res_wrong_exp = _by_id(verifier.verify_release_zip(good_zip, expected_version="2.2.0"))
        self.assertFalse(res_wrong_exp["addin.version_consistency"].passed)

        mismatch_zip = _build_synthetic_zip(
            self.tmp_dir / "ver_mismatch.zip",
            addin_main_code=FIXED_ADDIN_MAIN.replace('ADDIN_VERSION = "2.1.0"', 'ADDIN_VERSION = "2.0.0"'),
        )
        res_mm = _by_id(verifier.verify_release_zip(mismatch_zip))
        self.assertFalse(res_mm["addin.version_consistency"].passed)

        bad_semver = json.loads(GOOD_MANIFEST)
        bad_semver["version"] = "v2.1"
        bad_semver_zip = _build_synthetic_zip(
            self.tmp_dir / "bad_semver.zip",
            manifest_text=json.dumps(bad_semver),
        )
        res_bs = _by_id(verifier.verify_release_zip(bad_semver_zip))
        self.assertFalse(res_bs["addin.version_consistency"].passed)

        no_ver_zip = _build_synthetic_zip(
            self.tmp_dir / "no_addin_ver.zip",
            addin_main_code=FIXED_ADDIN_MAIN.replace('ADDIN_VERSION = "2.1.0"', "# no version"),
        )
        res_nv = _by_id(verifier.verify_release_zip(no_ver_zip))
        self.assertFalse(res_nv["addin.version_consistency"].passed)

    def test_compare_zip_parity_pass_and_fail(self):
        zip_a = _build_synthetic_zip(self.tmp_dir / "dist.zip")
        zip_b = self.tmp_dir / "site.zip"
        zip_b.write_bytes(zip_a.read_bytes())

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = verifier.main([
                str(zip_a),
                "--compare-zip",
                str(zip_b),
                "--expected-version",
                "2.1.0",
                "--json",
            ])
        self.assertEqual(rc, 0)
        payload = json.loads(buf.getvalue())
        self.assertTrue(payload["ok"])
        checks = {c["check_id"]: c for c in payload["checks"]}
        self.assertTrue(checks["zip.parity"]["passed"])

        zip_diff = _build_synthetic_zip(
            self.tmp_dir / "diff.zip",
            readme_text=GOOD_README + "\ndrift\n",
        )
        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = verifier.main([str(zip_a), "--compare-zip", str(zip_diff), "--json"])
        self.assertEqual(rc2, 1)
        payload2 = json.loads(buf2.getvalue())
        checks2 = {c["check_id"]: c for c in payload2["checks"]}
        self.assertFalse(checks2["zip.parity"]["passed"])


if __name__ == "__main__":
    unittest.main()
