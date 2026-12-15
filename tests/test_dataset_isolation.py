"""Dataset isolation tests (hub verdict C+, CLAUDE-20261215-OSS-02).

The formal leaderboard accepts only frozen-protocol measurements and
fails closed on its write path; quick diagnostic measurements live in a
separate dataset_kind="quick" file, deduplicated by raw-report SHA-256,
and the formal render paths refuse quick data. All destructive cases
run on temporary copies — the real data/leaderboard.json is only read.
"""

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from rkbench.bench import PROTOCOL  # noqa: E402
from rkbench.cli import main  # noqa: E402
from rkbench.leaderboard import (LeaderboardError, add_entry,  # noqa: E402
                                 add_quick_entry, empty_leaderboard,
                                 empty_quick_leaderboard, entry_from_report,
                                 load_leaderboard, render_leaderboard_md,
                                 render_table, update_readme)

REPO = Path(__file__).resolve().parent.parent
REAL_LEADERBOARD = REPO / "data" / "leaderboard.json"

BOARD = {"soc": "rk3588", "board_label": "rk3588", "os": "Ubuntu 22.04",
         "kernel": "6.1.118", "soc_model": "Rockchip RK3588",
         "driver": "0.9.8", "runtime": "2.3.2",
         "loadavg": [16.0, 16.0, 16.0]}


def frozen_report(**protocol_override):
    protocol = dict(PROTOCOL, core_mask="default")
    protocol.update(protocol_override)
    return {
        "schema": 1, "kind": "bench", "tool_version": "0.1.0",
        "generated_at": "2026-11-02T00:00:00+00:00",
        "model": {"display_name": "YOLOv8n", "task": "detect", "variant": "",
                  "precision": "FP", "source": {"name": "zoo", "url": ""},
                  "file": "yolov8n.rknn", "size_bytes": 6400000,
                  "sha256": "a" * 64},
        "board": dict(BOARD), "protocol": protocol,
        "inputs": [{"name": "images", "dims": [1, 640, 640, 3],
                    "type": "FLOAT16", "fmt": "NHWC"}],
        "latency_ms": {"p50": 41.0, "p95": 42.0, "mean": 41.2,
                       "min": 40.0, "max": 43.0},
        "fps_p50": 24.4, "verdict": "NPU_ONLY", "fallback_ops": [],
        "fallback_share_pct": 0.0,
        "memory": {"file_size_bytes": 6400000, "rss_delta_mb": 30.0,
                   "perf_rw_kb_per_frame": 74336},
        "notes": [],
    }


def frozen_entry(**protocol_override):
    return entry_from_report(frozen_report(**protocol_override))


def doctor_entry(board=None, report_sha256="c" * 64, **overrides):
    """An entry shaped like rk-edge-doctor's export-bench output: same
    identity fields as a formal row, but the doctor quick protocol
    (3 warmup + 20 runs, single session, no frozen-protocol record)."""
    entry = frozen_entry()
    entry["board"] = dict(board or BOARD)
    entry["protocol"] = {"warmup": 3, "runs": 20, "sessions": 1}
    entry["latency_ms"] = {"p50": 37.9, "p95": 40.1, "mean": 38.4,
                           "min": 36.0, "max": 44.0}
    entry["provenance"] = {"origin": "first_party", "submitter": "",
                           "evidence_url": "",
                           "report_sha256": report_sha256}
    entry.update(overrides)
    return entry


def formal_data():
    return empty_leaderboard(dict(BOARD))


class FormalWriteValidationTests(unittest.TestCase):
    def test_doctor_entry_rejected_and_dataset_untouched(self):
        data = load_leaderboard(REAL_LEADERBOARD)
        row = next(e for e in data["entries"]
                   if e["model"] == "YOLOv8n" and e["precision"] == "FP")
        quick = doctor_entry(board=row["board"],
                             report_sha256=row["provenance"]["report_sha256"])
        quick["file"] = dict(row["file"])
        quick["input_shape"] = row["input_shape"]
        snapshot = copy.deepcopy(data)
        with self.assertRaises(LeaderboardError):
            add_entry(data, quick)
        self.assertEqual(data, snapshot)

    def test_cli_add_doctor_report_rejected_file_unchanged(self):
        real = json.loads(REAL_LEADERBOARD.read_text(encoding="utf-8"))
        row = next(e for e in real["entries"]
                   if e["model"] == "YOLOv8n" and e["precision"] == "FP")
        report = frozen_report()
        report["board"] = {k: v for k, v in row["board"].items()
                           if k != "loadavg"}
        report["model"]["sha256"] = row["file"]["sha256"]
        report["model"]["file"] = row["file"]["basename"]
        report["protocol"] = {"warmup": 3, "runs": 20, "sessions": 1,
                              "timer": "PERF_RUN", "core_mask": "default"}
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            board_copy = tmp / "leaderboard.json"
            board_copy.write_bytes(REAL_LEADERBOARD.read_bytes())
            before_sha = hashlib.sha256(board_copy.read_bytes()).hexdigest()
            before_md = render_leaderboard_md(load_leaderboard(board_copy))
            report_path = tmp / "doctor.json"
            report_path.write_text(json.dumps(report), encoding="utf-8")
            self.assertEqual(
                main(["add", str(report_path), "--into", str(board_copy)]), 1)
            self.assertEqual(
                hashlib.sha256(board_copy.read_bytes()).hexdigest(),
                before_sha)
            self.assertEqual(
                render_leaderboard_md(load_leaderboard(board_copy)),
                before_md)

    def test_single_row_board_rejects_same_identity_quick(self):
        # The old warning helper skipped the only-row case entirely; the
        # strict check has no such hole.
        data = formal_data()
        add_entry(data, frozen_entry())
        with self.assertRaises(LeaderboardError):
            add_entry(data, doctor_entry())
        self.assertEqual(len(data["entries"]), 1)

    def test_different_identity_quick_rejected(self):
        data = formal_data()
        add_entry(data, frozen_entry())
        quick = doctor_entry()
        quick["model"] = "OtherNet"
        with self.assertRaises(LeaderboardError):
            add_entry(data, quick)

    def test_missing_protocol_rejected(self):
        entry = frozen_entry()
        del entry["protocol"]
        with self.assertRaises(LeaderboardError):
            add_entry(formal_data(), entry)

    def test_protocol_field_mismatches_rejected(self):
        for override in ({"warmup": 5}, {"runs": 20}, {"sessions": 1},
                         {"timer": "PERF_DETAIL"}, {"rss_cycles": 1},
                         {"aggregation": "single session (no aggregation)"},
                         {"priming": "skipped (--no-prime)"}):
            with self.subTest(override=override):
                with self.assertRaises(LeaderboardError):
                    add_entry(formal_data(), frozen_entry(**override))

    def test_missing_core_mask_rejected(self):
        report = frozen_report()
        del report["protocol"]["core_mask"]
        with self.assertRaises(LeaderboardError):
            add_entry(formal_data(), entry_from_report(report))

    def test_missing_env_field_rejected(self):
        for key in ("soc", "runtime", "driver"):
            with self.subTest(key=key):
                entry = frozen_entry()
                entry["board"][key] = None
                with self.assertRaises(LeaderboardError):
                    add_entry(formal_data(), entry)

    def test_os_mismatch_rejected(self):
        entry = frozen_entry()
        entry["board"]["os"] = "Debian 12"
        with self.assertRaises(LeaderboardError):
            add_entry(formal_data(), entry)

    def test_replacement_identity_differences_rejected(self):
        cases = {}
        by_mask = frozen_entry()
        by_mask["protocol"]["core_mask"] = "all"
        cases["core_mask"] = by_mask
        by_hash = frozen_entry()
        by_hash["file"]["sha256"] = "b" * 64
        cases["model_hash"] = by_hash
        by_shape = frozen_entry()
        by_shape["input_shape"] = "1x224x224x3"
        cases["input_shape"] = by_shape
        by_kernel = frozen_entry()
        by_kernel["board"]["kernel"] = "5.10.0"
        cases["kernel"] = by_kernel
        for label, candidate in cases.items():
            with self.subTest(case=label):
                data = formal_data()
                add_entry(data, frozen_entry())
                with self.assertRaises(LeaderboardError):
                    add_entry(data, candidate)
                self.assertEqual(len(data["entries"]), 1)
                self.assertEqual(
                    data["entries"][0]["file"]["sha256"], "a" * 64)

    def test_compliant_frozen_entry_writes_and_replaces(self):
        data = formal_data()
        add_entry(data, frozen_entry())
        self.assertEqual(len(data["entries"]), 1)
        newer = frozen_entry()
        newer["latency_ms"]["p50"] = 39.5
        add_entry(data, newer)
        self.assertEqual(len(data["entries"]), 1)
        self.assertEqual(data["entries"][0]["latency_ms"]["p50"], 39.5)

    def test_missing_file_sha256_rejected(self):
        data = formal_data()
        entry = frozen_entry()
        entry["file"]["sha256"] = ""
        with self.assertRaises(LeaderboardError):
            add_entry(data, entry)
        self.assertEqual(data["entries"], [])

    def test_missing_file_size_everywhere_rejected(self):
        data = formal_data()
        entry = frozen_entry()
        entry["file"]["size_bytes"] = None
        self.assertNotIn("file_size_bytes", entry["memory"])
        with self.assertRaises(LeaderboardError):
            add_entry(data, entry)
        self.assertEqual(data["entries"], [])

    def test_zero_file_size_everywhere_rejected(self):
        data = formal_data()
        entry = frozen_entry()
        entry["file"]["size_bytes"] = 0
        entry["memory"]["file_size_bytes"] = 0
        with self.assertRaises(LeaderboardError):
            add_entry(data, entry)
        self.assertEqual(data["entries"], [])

    def test_memory_only_file_size_accepted(self):
        # B-case: a schema-1 style entry whose size lives only in the
        # memory copy stays writable (render_table falls back to it;
        # the render side is locked by test_rkbench's fallback test).
        data = formal_data()
        entry = frozen_entry()
        entry["file"]["size_bytes"] = None
        entry["memory"]["file_size_bytes"] = 6400000
        add_entry(data, entry)
        self.assertEqual(len(data["entries"]), 1)

    def test_add_entry_into_quick_dataset_rejected(self):
        quick = empty_quick_leaderboard(dict(BOARD))
        with self.assertRaises(LeaderboardError):
            add_entry(quick, frozen_entry())

    def test_cli_add_into_quick_file_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            quick = tmp / "quick-leaderboard.json"
            quick.write_text(json.dumps(empty_quick_leaderboard(
                dict(BOARD))), encoding="utf-8")
            report = tmp / "report.json"
            report.write_text(json.dumps(frozen_report()), encoding="utf-8")
            self.assertEqual(
                main(["add", str(report), "--into", str(quick)]), 1)
            self.assertEqual(
                json.loads(quick.read_text(encoding="utf-8"))["entries"],
                [])


class QuickDatasetTests(unittest.TestCase):
    def test_shipped_quick_file_loads_empty(self):
        data = load_leaderboard(REPO / "data" / "quick-leaderboard.json")
        self.assertEqual(data["schema"], 2)
        self.assertEqual(data["dataset_kind"], "quick")
        self.assertEqual(data["entries"], [])

    def test_dedupe_by_report_sha_and_no_overwrite(self):
        data = empty_quick_leaderboard(dict(BOARD))
        add_quick_entry(data, doctor_entry())
        self.assertEqual(len(data["entries"]), 1)
        generated_at = data["generated_at"]
        snapshot = copy.deepcopy(data)
        add_quick_entry(data, doctor_entry())  # same report hash again
        self.assertEqual(data, snapshot)       # fully idempotent
        self.assertEqual(data["generated_at"], generated_at)
        add_quick_entry(data, doctor_entry(report_sha256="d" * 64))
        self.assertEqual(len(data["entries"]), 2)
        other_env = doctor_entry(report_sha256="e" * 64)
        other_env["board"] = dict(BOARD, soc="rk3576", runtime="2.3.2")
        add_quick_entry(data, other_env)
        self.assertEqual(len(data["entries"]), 3)
        self.assertEqual(data["entries"][0]["provenance"]["report_sha256"],
                         "c" * 64)

    def test_quick_entry_without_report_sha_rejected(self):
        data = empty_quick_leaderboard(dict(BOARD))
        entry = doctor_entry()
        entry["provenance"]["report_sha256"] = ""
        with self.assertRaises(LeaderboardError):
            add_quick_entry(data, entry)

    def test_quick_entry_missing_file_sha256_rejected(self):
        data = empty_quick_leaderboard(dict(BOARD))
        entry = doctor_entry()
        entry["file"]["sha256"] = ""
        with self.assertRaises(LeaderboardError):
            add_quick_entry(data, entry)
        self.assertEqual(data["entries"], [])

    def test_quick_entry_missing_file_size_rejected(self):
        data = empty_quick_leaderboard(dict(BOARD))
        entry = doctor_entry()
        entry["file"]["size_bytes"] = None
        self.assertNotIn("file_size_bytes", entry["memory"])
        with self.assertRaises(LeaderboardError):
            add_quick_entry(data, entry)
        self.assertEqual(data["entries"], [])

    def test_quick_entry_memory_only_file_size_accepted(self):
        data = empty_quick_leaderboard(dict(BOARD))
        entry = doctor_entry()
        entry["file"]["size_bytes"] = None
        entry["memory"]["file_size_bytes"] = 6400000
        add_quick_entry(data, entry)
        self.assertEqual(len(data["entries"]), 1)

    def test_add_quick_entry_into_formal_dataset_rejected(self):
        with self.assertRaises(LeaderboardError):
            add_quick_entry(formal_data(), doctor_entry())

    def test_provenance_preserved_verbatim(self):
        data = empty_quick_leaderboard(dict(BOARD))
        entry = doctor_entry()
        entry["provenance"] = {
            "origin": "third_party", "submitter": "alice",
            "evidence_url": "https://example.invalid/i/7",
            "report_sha256": "f" * 64}
        add_quick_entry(data, entry)
        self.assertEqual(data["entries"][0]["provenance"],
                         entry["provenance"])

    def test_cli_add_quick_roundtrip_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            report = tmp / "doctor-report.json"
            report.write_text(json.dumps(frozen_report(warmup=3, runs=20)),
                              encoding="utf-8")
            quick = tmp / "quick-leaderboard.json"
            self.assertEqual(
                main(["add-quick", str(report), "--into", str(quick)]), 0)
            data = json.loads(quick.read_text(encoding="utf-8"))
            self.assertEqual(data["dataset_kind"], "quick")
            self.assertEqual(len(data["entries"]), 1)
            self.assertEqual(
                data["entries"][0]["provenance"]["report_sha256"],
                hashlib.sha256(report.read_bytes()).hexdigest())
            before = quick.read_bytes()
            self.assertEqual(
                main(["add-quick", str(report), "--into", str(quick)]), 0)
            self.assertEqual(quick.read_bytes(), before)

    def test_cli_add_quick_into_formal_file_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            board_copy = tmp / "leaderboard.json"
            board_copy.write_bytes(REAL_LEADERBOARD.read_bytes())
            before = board_copy.read_bytes()
            report = tmp / "report.json"
            report.write_text(json.dumps(frozen_report()), encoding="utf-8")
            self.assertEqual(
                main(["add-quick", str(report), "--into", str(board_copy)]),
                1)
            self.assertEqual(board_copy.read_bytes(), before)


class RenderIsolationTests(unittest.TestCase):
    def _quick_data(self):
        data = empty_quick_leaderboard(dict(BOARD))
        add_quick_entry(data, doctor_entry())
        return data

    def test_render_paths_reject_quick(self):
        data = self._quick_data()
        with self.assertRaises(LeaderboardError):
            render_table(data)
        with self.assertRaises(LeaderboardError):
            render_leaderboard_md(data)
        with tempfile.TemporaryDirectory() as tmp:
            readme = Path(tmp) / "README.md"
            original = ("head\n<!-- LEADERBOARD:BEGIN -->\nold\n"
                        "<!-- LEADERBOARD:END -->\ntail\n")
            readme.write_text(original, encoding="utf-8")
            with self.assertRaises(LeaderboardError):
                update_readme(readme, data)
            self.assertEqual(readme.read_text(encoding="utf-8"), original)

    def test_cli_table_rejects_quick(self):
        with tempfile.TemporaryDirectory() as tmp:
            quick = Path(tmp) / "quick-leaderboard.json"
            quick.write_text(json.dumps(self._quick_data()),
                             encoding="utf-8")
            self.assertEqual(main(["table", "--from", str(quick)]), 1)

    def test_real_leaderboard_still_renders(self):
        data = load_leaderboard(REAL_LEADERBOARD)
        self.assertIn("YOLOv8n", render_table(data))
        self.assertIn("YOLOv8n", render_leaderboard_md(data))


if __name__ == "__main__":
    unittest.main()
