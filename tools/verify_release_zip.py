#!/usr/bin/env python3
"""Verify a MouseShellLab.zip release archive and repository release metadata.

Checks cover all regression items from tokiryo/mouse-shell-lab Issues #1 and #2:
- Issue #1:
  - All expected board templates (including scyrox_v6) are bundled in the ZIP.
  - addin_helpers.load_and_inspect_json accepts scyrox_v6, rejects unknown or
    non-string board IDs with ok=False, and safely handles null/non-numeric/
    non-finite/non-dict fields without uncaught TypeError/AttributeError/ValueError.
  - MouseShellLab.py resets _busy to False when _app.fireCustomEvent raises an
    exception or returns False.
- Issue #2:
  - MouseShellLab/MouseShellLab.manifest carries Unix regular-file mode 0o100644
    (S_IFREG set, world-readable) and all archive file entries have valid Unix
    modes with S_IFREG and world-read bits set.
  - Bundled MouseShellLab/README.md does not reference missing internal scripts
    such as tools/package_fusion_addin.py.
  - Bundled MouseShellLab/LICENSE and MouseShellLab/gui/assets/msl/ATTRIBUTION.txt
    are present and clearly document CC BY-SA 4.0 and license boundaries.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath
from typing import Iterable, List, Optional, Sequence

BUNDLE_ROOT = "MouseShellLab"
_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
EXPECTED_BOARDS = ("op1_8kv2", "mchose_l7", "mchose_l7_wh23", "scyrox_v6")
REQUIRED_CORE_FILES = (
    f"{BUNDLE_ROOT}/MouseShellLab.py",
    f"{BUNDLE_ROOT}/MouseShellLab.manifest",
    f"{BUNDLE_ROOT}/addin_helpers.py",
    f"{BUNDLE_ROOT}/README.md",
    f"{BUNDLE_ROOT}/LICENSE",
    f"{BUNDLE_ROOT}/install_mac.command",
    f"{BUNDLE_ROOT}/install_win.bat",
    f"{BUNDLE_ROOT}/boards/registry.py",
    f"{BUNDLE_ROOT}/gui/assets/msl/ATTRIBUTION.txt",
    f"{BUNDLE_ROOT}/gui/assets/msl/operator_free.npz",
    f"{BUNDLE_ROOT}/gui/assets/msl/operator_mirror.npz",
    f"{BUNDLE_ROOT}/templates/default_outer.f3d",
)
FORBIDDEN_README_PATTERNS = (
    "tools/package_fusion_addin.py",
)

_PROBE_PREAMBLE = r'''
import json
import sys

# Reserve the original stdout for the result, including during module import.
sys.stdout = sys.stderr

def emit(data):
    print(json.dumps(data), file=sys.__stdout__)

sys.path.insert(0, sys.argv[1])
'''

_ADDIN_HELPERS_PROBE = _PROBE_PREAMBLE + r'''
import math
import os
import tempfile
import traceback

results = {"board_validation": [], "null_and_malformed_params": []}

try:
    import addin_helpers
except Exception as exc:
    error = f"Failed to import addin_helpers: {exc}\n{traceback.format_exc()}"
    emit({key: [error] for key in results})
    sys.exit(0)


def run_case(payload):
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
        json.dump(payload, tf, ensure_ascii=False)
        path = tf.name
    try:
        return addin_helpers.load_and_inspect_json(path)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


# --- Board validation checks (Issue #1-1) ---
try:
    res = run_case({
        "schema": "mouse-shell-config-v1",
        "name": "Scyrox V6 Test",
        "hardware_id": "scyrox_v6",
        "params": {"shell_wall_mm": 1.2, "floor_mm": 1.0, "button_gap_mm": 0.6},
        "styling": {},
    })
    if not (isinstance(res, dict) and res.get("ok") is True and (res.get("summary") or {}).get("board_id") == "scyrox_v6"):
        results["board_validation"].append(f"scyrox_v6 valid config was not accepted cleanly: {res!r}")
except Exception as exc:
    results["board_validation"].append(f"scyrox_v6 valid config raised {type(exc).__name__}: {exc}")

for label, payload in (
    (
        "unknown hardware_id",
        {
            "schema": "mouse-shell-config-v1",
            "hardware_id": "unsupported_board_xyz",
            "params": {"shell_wall_mm": 1.2},
            "styling": {},
        },
    ),
    (
        "unknown nested hardware.id",
        {
            "schema": "mouse-shell-config-v1",
            "hardware": {"id": "unsupported_board_xyz"},
            "params": {"shell_wall_mm": 1.2},
            "styling": {},
        },
    ),
    (
        "non-string hardware_id",
        {
            "schema": "mouse-shell-config-v1",
            "hardware_id": 12345,
            "params": {"shell_wall_mm": 1.2},
            "styling": {},
        },
    ),
):
    try:
        res = run_case(payload)
        if not (isinstance(res, dict) and res.get("ok") is False and res.get("error")):
            results["board_validation"].append(f"{label} must return ok=False with error, got: {res!r}")
    except Exception as exc:
        results["board_validation"].append(f"{label} raised uncaught {type(exc).__name__}: {exc}")

# --- Null & malformed params/sections checks (Issue #1-2) ---
try:
    res = run_case({
        "schema": "mouse-shell-config-v1",
        "hardware_id": "op1_8kv2",
        "params": {"shell_wall_mm": None, "floor_mm": None, "button_gap_mm": None},
        "styling": {"split_ctrl_yz": None},
        "shape": None,
    })
    if not isinstance(res, dict) or not isinstance(res.get("ok"), bool):
        results["null_and_malformed_params"].append(f"null params returned invalid result: {res!r}")
    elif res["ok"]:
        s = res.get("summary") or {}
        for k in ("wall_mm", "floor_mm", "btn_gap_mm"):
            v = s.get(k)
            if not isinstance(v, (int, float)) or not math.isfinite(v):
                results["null_and_malformed_params"].append(f"null params produced non-finite summary.{k}={v!r}")
    elif not res.get("error"):
        results["null_and_malformed_params"].append("null params returned ok=False without error message")
except Exception as exc:
    results["null_and_malformed_params"].append(f"null params raised uncaught {type(exc).__name__}: {exc}")

malformed_cases = (
    (
        "string shell_wall_mm",
        {"schema": "mouse-shell-config-v1", "hardware_id": "op1_8kv2", "params": {"shell_wall_mm": "abc"}, "styling": {}},
        True,
    ),
    (
        "bool shell_wall_mm",
        {"schema": "mouse-shell-config-v1", "hardware_id": "op1_8kv2", "params": {"shell_wall_mm": True}, "styling": {}},
        True,
    ),
    (
        "non-dict params",
        {"schema": "mouse-shell-config-v1", "hardware_id": "op1_8kv2", "params": [1, 2], "styling": {}},
        True,
    ),
    (
        "non-dict styling",
        {"schema": "mouse-shell-config-v1", "hardware_id": "op1_8kv2", "params": {}, "styling": "invalid"},
        True,
    ),
    (
        "non-dict shape",
        {"schema": "mouse-shell-config-v1", "hardware_id": "op1_8kv2", "params": {}, "styling": {}, "shape": 123},
        True,
    ),
    (
        "non-dict hardware",
        {"schema": "mouse-shell-config-v1", "hardware": "not-a-dict", "params": {}, "styling": {}},
        False,
    ),
    (
        "non-dict shape.msl_doc",
        {"schema": "mouse-shell-config-v1", "hardware_id": "op1_8kv2", "params": {}, "styling": {}, "shape": {"source": "msl", "msl_doc": "bad"}},
        False,
    ),
)

for label, payload, must_reject in malformed_cases:
    try:
        res = run_case(payload)
        if not isinstance(res, dict) or not isinstance(res.get("ok"), bool):
            results["null_and_malformed_params"].append(f"{label} returned invalid result: {res!r}")
        elif must_reject and not (res.get("ok") is False and res.get("error")):
            results["null_and_malformed_params"].append(f"{label} must return ok=False with error, got: {res!r}")
    except Exception as exc:
        results["null_and_malformed_params"].append(f"{label} raised uncaught {type(exc).__name__}: {exc}")

# NaN / Infinity JSON check (standard Python json parses NaN/Infinity tokens)
with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
    tf.write('{"schema":"mouse-shell-config-v1","hardware_id":"op1_8kv2","params":{"shell_wall_mm":NaN},"styling":{}}')
    nan_path = tf.name
try:
    res = addin_helpers.load_and_inspect_json(nan_path)
    if not (isinstance(res, dict) and res.get("ok") is False and res.get("error")):
        results["null_and_malformed_params"].append(f"NaN param must return ok=False with error, got: {res!r}")
except Exception as exc:
    results["null_and_malformed_params"].append(f"NaN param raised uncaught {type(exc).__name__}: {exc}")
finally:
    try:
        os.unlink(nan_path)
    except OSError:
        pass

emit(results)
'''

_POLL_LOOP_PROBE = _PROBE_PREAMBLE + r'''
import traceback
import types

# Minimal stub for Autodesk Fusion API so MouseShellLab.py can be imported headless
# across Python <= 3.13 (eager annotation evaluation) and Python 3.14+ (PEP 649).
class _StubHandler:
    def __init__(self):
        pass


class _StubModule(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        return _StubHandler


adsk_mod = _StubModule("adsk")
core_mod = _StubModule("adsk.core")
fusion_mod = _StubModule("adsk.fusion")

adsk_mod.core = core_mod
adsk_mod.fusion = fusion_mod
sys.modules["adsk"] = adsk_mod
sys.modules["adsk.core"] = core_mod
sys.modules["adsk.fusion"] = fusion_mod

errors = []
try:
    import MouseShellLab as mod
except Exception as exc:
    emit({"errors": [f"Failed to import MouseShellLab.py: {exc}\n{traceback.format_exc()}"]})
    sys.exit(0)

if not hasattr(mod, "_poll_loop"):
    emit({"errors": ["MouseShellLab.py does not define _poll_loop"]})
    sys.exit(0)


class _OneShotStopEvent:
    def __init__(self):
        self._set = False

    def is_set(self):
        return self._set

    def set(self):
        self._set = True

    def wait(self, timeout=None):
        self._set = True
        return True


def run_fire_scenario(label, fire_impl):
    job_id = f"job-{label}"
    calls = []

    class _FakeApp:
        activeDocument = None

        def fireCustomEvent(self, event_id, payload):
            calls.append((event_id, payload, mod._busy))
            return fire_impl(event_id, payload)

    reports = []
    mod._app = _FakeApp()
    mod._busy = False
    mod._stop_event = _OneShotStopEvent()
    mod._http_json = lambda method, path, *args, **kwargs: {"job": {"id": job_id, "config": {}}}
    if hasattr(mod, "_post_report"):
        mod._post_report = lambda *args, **kwargs: reports.append((args, kwargs))

    try:
        mod._poll_loop()
    except Exception as exc:
        errors.append(f"{label}: _poll_loop raised uncaught {type(exc).__name__}: {exc}")
        return

    if len(calls) != 1:
        errors.append(f"{label}: expected one fireCustomEvent call, got {len(calls)}")
        return
    event_id, payload, busy = calls[0]
    if not event_id or event_id != getattr(mod, "EVENT_ID", None):
        errors.append(f"{label}: unexpected fireCustomEvent ID {event_id!r}")
    try:
        job = json.loads(payload)
    except (TypeError, ValueError, RecursionError) as exc:
        errors.append(f"{label}: invalid fireCustomEvent payload: {exc}")
    else:
        if not isinstance(job, dict) or job.get("id") != job_id:
            errors.append(f"{label}: expected fireCustomEvent payload for {job_id}")
    if busy is not True:
        errors.append(f"{label}: _busy was not True during fireCustomEvent")
    if mod._busy is not False:
        errors.append(f"{label}: _busy was not False after fireCustomEvent failure")


run_fire_scenario("fire_raises", lambda eid, payload: (_ for _ in ()).throw(RuntimeError("simulated fire failure")))
run_fire_scenario("fire_returns_false", lambda eid, payload: False)

emit({"errors": errors})
'''


@dataclass
class CheckResult:
    check_id: str
    passed: bool
    message: str
    details: List[str]


_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")


def _check_zip_safe_paths(zf: zipfile.ZipFile) -> List[str]:
    bad: List[str] = []
    for info in zf.infolist():
        name = info.filename
        normalized = name.replace("\\", "/")
        parts = PurePosixPath(normalized).parts
        if (
            "\x00" in name
            or name.startswith("\\")
            or normalized.startswith("/")
            or _WINDOWS_DRIVE_RE.match(normalized) is not None
            or ".." in parts
        ):
            bad.append(f"Unsafe archive path: {name!r}")
    return bad


def _run_probe(code: str, addin_dir: Path, keys: Sequence[str]) -> dict[str, List[str]]:
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", code, str(addin_dir)],
            capture_output=True,
            timeout=30,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            diagnostic = proc.stderr.decode("utf-8", errors="replace").strip()
            raise ValueError(diagnostic or f"No probe result (exit code {proc.returncode})")
        data = json.loads(proc.stdout)
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object")
        for key in keys:
            errors = data.get(key)
            if not isinstance(errors, list) or not all(isinstance(e, str) for e in errors):
                raise ValueError(f"Expected a list of errors for {key!r}")
        return data
    except subprocess.TimeoutExpired as exc:
        return {key: [f"Probe timed out after {exc.timeout} seconds"] for key in keys}
    except (ValueError, RecursionError) as exc:
        return {key: [f"Probe failed: {exc}"] for key in keys}


def _read_addin_version_ast(py_source: str) -> Optional[str]:
    try:
        tree = ast.parse(py_source)
    except SyntaxError:
        return None
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "ADDIN_VERSION":
                    if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                        return node.value.value
    return None


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_zip_parity(primary_zip: Path | str, compare_zip: Path | str) -> CheckResult:
    p1 = Path(primary_zip)
    p2 = Path(compare_zip)
    missing = [str(p) for p in (p1, p2) if not p.is_file()]
    if missing:
        return CheckResult(
            "zip.parity",
            False,
            "Cannot compare distribution archives (file missing)",
            [f"Missing archive: {m}" for m in missing],
        )
    s1, s2 = p1.stat().st_size, p2.stat().st_size
    h1, h2 = _sha256_file(p1), _sha256_file(p2)
    same = (s1 == s2) and (h1 == h2)
    if same:
        return CheckResult(
            "zip.parity",
            True,
            f"Distribution archives are byte-identical ({s1} bytes, sha256={h1[:16]}...)",
            [],
        )
    return CheckResult(
        "zip.parity",
        False,
        "Distribution archives differ between release channels",
        [
            f"primary: {p1} ({s1} bytes, sha256={h1})",
            f"compare: {p2} ({s2} bytes, sha256={h2})",
        ],
    )


def verify_release_zip(
    zip_path: Path | str,
    expected_boards: Sequence[str] = EXPECTED_BOARDS,
    expected_version: Optional[str] = None,
) -> List[CheckResult]:
    zip_path = Path(zip_path)
    results: List[CheckResult] = []

    if not zip_path.is_file():
        return [CheckResult("zip.exists", False, f"Archive not found: {zip_path}", [])]

    try:
        zf = zipfile.ZipFile(zip_path, "r")
    except zipfile.BadZipFile as exc:
        return [CheckResult("zip.valid", False, f"Invalid ZIP archive: {exc}", [])]

    with zf:
        unsafe = _check_zip_safe_paths(zf)
        if unsafe:
            return [CheckResult("zip.safe_paths", False, "Archive contains unsafe member paths", unsafe)]

        names = set(zf.namelist())
        infos = {info.filename: info for info in zf.infolist()}

        # 1. Core structure check
        missing_core = [p for p in REQUIRED_CORE_FILES if p not in names]
        results.append(CheckResult(
            "zip.structure",
            not missing_core,
            "All required core files present" if not missing_core else f"Missing {len(missing_core)} required file(s)",
            missing_core,
        ))

        # 2. Manifest & ZIP Unix permission attributes (Issue #2-1)
        attr_issues: List[str] = []
        manifest_data: Optional[dict] = None
        manifest_path = f"{BUNDLE_ROOT}/MouseShellLab.manifest"
        if manifest_path not in infos:
            attr_issues.append(f"Missing {manifest_path}")
        else:
            mi = infos[manifest_path]
            mode = mi.external_attr >> 16
            if not stat.S_ISREG(mode):
                attr_issues.append(
                    f"{manifest_path}: missing S_IFREG file type bit (external_attr>>16 = {oct(mode)}, expected 0o100644)"
                )
            elif stat.S_IMODE(mode) != 0o644:
                attr_issues.append(
                    f"{manifest_path}: expected mode 0o100644, got {oct(mode)}"
                )
            try:
                parsed_manifest = json.loads(zf.read(manifest_path).decode("utf-8"))
                if not isinstance(parsed_manifest, dict):
                    attr_issues.append(f"{manifest_path}: root must be a JSON object")
                else:
                    manifest_data = parsed_manifest
                    for key in ("autodeskProduct", "type", "version", "supportedOS"):
                        if key not in manifest_data:
                            attr_issues.append(f"{manifest_path}: missing required JSON key {key!r}")
            except Exception as exc:
                attr_issues.append(f"{manifest_path}: invalid JSON ({exc})")

        mac_inst = f"{BUNDLE_ROOT}/install_mac.command"
        if mac_inst in infos:
            mode = infos[mac_inst].external_attr >> 16
            if not stat.S_ISREG(mode) or (stat.S_IMODE(mode) & 0o755) != 0o755:
                attr_issues.append(f"{mac_inst}: expected executable regular file 0o100755, got {oct(mode)}")

        for info in zf.infolist():
            if info.is_dir() or info.filename in (manifest_path, mac_inst):
                continue
            mode = info.external_attr >> 16
            if not stat.S_ISREG(mode):
                attr_issues.append(f"{info.filename}: missing S_IFREG bit (mode {oct(mode)})")
            elif (stat.S_IMODE(mode) & 0o444) != 0o444:
                attr_issues.append(f"{info.filename}: not world-readable (mode {oct(mode)})")

        # Deduplicate while preserving order
        attr_issues = list(dict.fromkeys(attr_issues))
        results.append(CheckResult(
            "zip.manifest_attr",
            not attr_issues,
            "All ZIP entries have valid Unix regular-file permissions (manifest is 0o100644)"
            if not attr_issues else f"Found {len(attr_issues)} ZIP attribute issue(s)",
            attr_issues,
        ))

        # 2b. Manifest / ADDIN_VERSION consistency check
        version_issues: List[str] = []
        manifest_ver = manifest_data.get("version") if isinstance(manifest_data, dict) else None
        addin_py_arc = f"{BUNDLE_ROOT}/MouseShellLab.py"
        addin_ver: Optional[str] = None
        if addin_py_arc in names:
            addin_ver = _read_addin_version_ast(zf.read(addin_py_arc).decode("utf-8", errors="replace"))
            if addin_ver is None:
                version_issues.append(f"{addin_py_arc}: missing string literal ADDIN_VERSION")
        if manifest_ver is not None:
            if not isinstance(manifest_ver, str) or not _SEMVER_RE.match(manifest_ver):
                version_issues.append(f"{manifest_path}: version {manifest_ver!r} is not valid SemVer (X.Y.Z)")
            elif addin_ver is not None and manifest_ver != addin_ver:
                version_issues.append(
                    f"Version mismatch: {manifest_path} has {manifest_ver!r} but {addin_py_arc} ADDIN_VERSION is {addin_ver!r}"
                )
        if expected_version is not None:
            if manifest_ver != expected_version:
                version_issues.append(
                    f"{manifest_path}: expected version {expected_version!r}, got {manifest_ver!r}"
                )
            if addin_ver != expected_version:
                version_issues.append(
                    f"{addin_py_arc}: expected ADDIN_VERSION {expected_version!r}, got {addin_ver!r}"
                )
        results.append(CheckResult(
            "addin.version_consistency",
            not version_issues,
            f"Manifest version and ADDIN_VERSION match ({manifest_ver})"
            if not version_issues and manifest_ver is not None
            else (
                "Version consistency check skipped (manifest invalid)"
                if not version_issues
                else f"Version consistency failed ({len(version_issues)} issue(s))"
            ),
            version_issues,
        ))

        # 3. Bundled README.md check (Issue #2-2)
        readme_issues: List[str] = []
        readme_arc = f"{BUNDLE_ROOT}/README.md"
        if readme_arc not in names:
            readme_issues.append(f"Missing {readme_arc}")
        else:
            readme_text = zf.read(readme_arc).decode("utf-8", errors="replace")
            for pat in FORBIDDEN_README_PATTERNS:
                if pat in readme_text:
                    readme_issues.append(f"{readme_arc} references non-bundled script: {pat}")
        results.append(CheckResult(
            "zip.readme_no_missing_scripts",
            not readme_issues,
            "Bundled README.md does not reference missing packaging scripts"
            if not readme_issues else "Bundled README.md contains invalid script references",
            readme_issues,
        ))

        # 4. Bundled LICENSE and CC BY-SA 4.0 attribution check (Issue #2-3)
        lic_issues: List[str] = []
        lic_arc = f"{BUNDLE_ROOT}/LICENSE"
        if lic_arc not in names:
            lic_issues.append(f"Missing {lic_arc} at ZIP root")
        else:
            lic_text = zf.read(lic_arc).decode("utf-8", errors="replace")
            for required_token in ("CC BY-SA 4.0", "operator_mirror.npz", "operator_free.npz"):
                if required_token not in lic_text:
                    lic_issues.append(f"{lic_arc} missing required token: {required_token}")
            if "creativecommons.org/licenses/by-sa/4.0" not in lic_text:
                lic_issues.append(f"{lic_arc} missing CC BY-SA 4.0 URL")

        attr_arc = f"{BUNDLE_ROOT}/gui/assets/msl/ATTRIBUTION.txt"
        if attr_arc not in names:
            lic_issues.append(f"Missing {attr_arc}")
        else:
            attr_text = zf.read(attr_arc).decode("utf-8", errors="replace")
            for required_token in ("CC BY-SA 4.0", "Scout339"):
                if required_token not in attr_text:
                    lic_issues.append(f"{attr_arc} missing required token: {required_token}")

        results.append(CheckResult(
            "zip.license_and_attribution",
            not lic_issues,
            "Bundled LICENSE and CC BY-SA 4.0 attribution verified"
            if not lic_issues else f"Found {len(lic_issues)} license/attribution issue(s)",
            lic_issues,
        ))

        # 5. Bundled board templates check (Issue #1-1)
        board_issues: List[str] = []
        for board_id in expected_boards:
            for rel in (
                f"{BUNDLE_ROOT}/boards/{board_id}/__init__.py",
                f"{BUNDLE_ROOT}/boards/{board_id}/assets/hardware.f3d",
                f"{BUNDLE_ROOT}/boards/{board_id}/assets/hw_summary.json",
            ):
                if rel not in names:
                    board_issues.append(f"Missing board file for {board_id}: {rel}")
        results.append(CheckResult(
            "zip.boards_bundled",
            not board_issues,
            f"All expected boards bundled ({', '.join(expected_boards)})"
            if not board_issues else f"Missing bundled board files ({len(board_issues)})",
            board_issues,
        ))

        # 6–8. Behavioral probes in an isolated extraction directory
        with tempfile.TemporaryDirectory(prefix="msl_zip_verify_") as tmpdir:
            zf.extractall(tmpdir)
            addin_dir = Path(tmpdir) / BUNDLE_ROOT

            # Probe addin_helpers.py
            probe_data = _run_probe(
                _ADDIN_HELPERS_PROBE, addin_dir, ("board_validation", "null_and_malformed_params")
            )
            bv_errs = probe_data["board_validation"]
            results.append(CheckResult(
                "addin.board_validation",
                not bv_errs,
                "Board ID validation (scyrox_v6 accept + unknown/non-string reject) passed"
                if not bv_errs else f"Board ID validation failed ({len(bv_errs)} issue(s))",
                bv_errs,
            ))
            np_errs = probe_data["null_and_malformed_params"]
            results.append(CheckResult(
                "addin.null_and_malformed_params",
                not np_errs,
                "Null and malformed JSON parameter handling passed without uncaught exceptions"
                if not np_errs else f"Null/malformed param handling failed ({len(np_errs)} issue(s))",
                np_errs,
            ))

            # Probe MouseShellLab.py _poll_loop fireCustomEvent _busy guard
            poll_errs = _run_probe(_POLL_LOOP_PROBE, addin_dir, ("errors",))["errors"]
            results.append(CheckResult(
                "addin.fire_custom_event_busy_guard",
                not poll_errs,
                "_poll_loop resets _busy on fireCustomEvent exception and False return"
                if not poll_errs else f"_busy lock guard failed ({len(poll_errs)} issue(s))",
                poll_errs,
            ))

    return results


def verify_repo_files(repo_root: Path | str) -> List[CheckResult]:
    root = Path(repo_root)
    results: List[CheckResult] = []

    # Repo LICENSE check
    lic_issues: List[str] = []
    lic_path = root / "LICENSE"
    if not lic_path.is_file():
        lic_issues.append("Missing LICENSE file at repository root")
    else:
        lic_text = lic_path.read_text(encoding="utf-8")
        for token in (
            "MIT License",
            "CC BY-SA 4.0",
            "https://creativecommons.org/licenses/by-sa/4.0/",
            "operator_mirror.npz",
            "operator_free.npz",
            "Scout339",
        ):
            if token not in lic_text:
                lic_issues.append(f"LICENSE missing required text: {token}")
    results.append(CheckResult(
        "repo.license",
        not lic_issues,
        "Repository LICENSE present with code and CC BY-SA 4.0 asset scope"
        if not lic_issues else f"Repository LICENSE check failed ({len(lic_issues)} issue(s))",
        lic_issues,
    ))

    # Repo README.md check
    readme_issues: List[str] = []
    readme_path = root / "README.md"
    if not readme_path.is_file():
        readme_issues.append("Missing README.md at repository root")
    else:
        readme_text = readme_path.read_text(encoding="utf-8")
        for token in ("Scyrox V6", "LICENSE", "CC BY-SA 4.0", "tools/verify_release_zip.py"):
            if token not in readme_text:
                readme_issues.append(f"README.md missing required text: {token}")
        for pat in FORBIDDEN_README_PATTERNS:
            if pat in readme_text:
                readme_issues.append(f"README.md references non-existent script: {pat}")
    results.append(CheckResult(
        "repo.readme",
        not readme_issues,
        "Repository README.md lists Scyrox V6, LICENSE, CC BY-SA 4.0, and valid tooling"
        if not readme_issues else f"Repository README.md check failed ({len(readme_issues)} issue(s))",
        readme_issues,
    ))

    return results


def _all_passed(results: Iterable[CheckResult]) -> bool:
    return all(r.passed for r in results)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify MouseShellLab.zip release archive and/or repository documentation & license metadata."
    )
    parser.add_argument(
        "zip_path",
        nargs="?",
        type=Path,
        help="Path to MouseShellLab.zip archive to verify",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Also verify repository root metadata (LICENSE, README.md)",
    )
    parser.add_argument(
        "--expected-version",
        type=str,
        default=None,
        help="Require MouseShellLab.manifest version and ADDIN_VERSION to match this exact SemVer string",
    )
    parser.add_argument(
        "--compare-zip",
        type=Path,
        default=None,
        help="Require zip_path and this second archive (e.g. site/MouseShellLab.zip) to be byte-identical",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON summary",
    )
    args = parser.parse_args(argv)

    if args.zip_path is None and args.repo_root is None:
        parser.error("Specify a zip_path and/or --repo-root.")
    if args.compare_zip is not None and args.zip_path is None:
        parser.error("--compare-zip requires zip_path.")

    results: List[CheckResult] = []
    if args.repo_root is not None:
        results.extend(verify_repo_files(args.repo_root))
    if args.zip_path is not None:
        results.extend(verify_release_zip(args.zip_path, expected_version=args.expected_version))
    if args.compare_zip is not None:
        results.append(verify_zip_parity(args.zip_path, args.compare_zip))

    ok = _all_passed(results)
    if args.json:
        print(json.dumps({"ok": ok, "checks": [asdict(r) for r in results]}, ensure_ascii=False, indent=2))
    else:
        for r in results:
            tag = "PASS" if r.passed else "FAIL"
            print(f"[{tag}] {r.check_id}: {r.message}")
            for d in r.details:
                print(f"       - {d}")
        print(f"\nOverall: {'PASS' if ok else 'FAIL'} ({sum(r.passed for r in results)}/{len(results)} checks passed)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
