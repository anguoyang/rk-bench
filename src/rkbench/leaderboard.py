"""Leaderboard data: the single source of truth and its rendering.

data/leaderboard.json (schema 2; schema 1 files remain readable) is the
only place benchmark numbers live. README tables and docs/LEADERBOARD.md
are generated from it; nobody edits numbers by hand. Entries may only be
added when the board environment (SoC, runtime, driver) matches the board
the leaderboard belongs to, so a table never mixes incomparable
measurements. Schema 2 adds per-entry status/provenance/thresholds so a
published row can be traced back to who measured it and from what report;
the rendered tables are unchanged.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .bench import THRESHOLDS, input_shape_of, normalize_soc_model

ENV_KEYS = ("soc", "runtime", "driver")
PROTOCOL_KEYS = ("sessions", "timer")
SUPPORTED_SCHEMAS = (1, 2)


class LeaderboardError(Exception):
    pass


def empty_leaderboard(board: dict) -> dict:
    return {"schema": 2,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "board": {k: board.get(k) for k in
                      ("soc", "board_label", "os", "kernel", "soc_model",
                       "driver", "runtime")},
            "entries": []}


def entry_from_report(report: dict, provenance: dict = None) -> dict:
    model = report["model"]
    latency = report["latency_ms"]
    board = dict(report["board"])
    board["soc_model"] = normalize_soc_model(board.get("soc"),
                                             board.get("soc_model"))
    # memory.file_size_bytes duplicates file.size_bytes; schema 2 entries
    # no longer carry it (render_table reads file.size_bytes, with a
    # fallback for schema-1 entries that only have the memory copy).
    memory = {k: v for k, v in (report.get("memory") or {}).items()
              if k != "file_size_bytes"}
    prov = {"origin": "first_party", "submitter": "",
            "evidence_url": "", "report_sha256": ""}
    if provenance:
        for key, value in provenance.items():
            if value is not None:
                prov[key] = value
    entry = {
        "model": model["display_name"],
        "task": model["task"],
        "variant": model["variant"],
        "precision": model["precision"],
        "input_shape": input_shape_of(report),
        "source": model["source"],
        "file": {"basename": model["file"], "sha256": model["sha256"],
                 "size_bytes": model["size_bytes"]},
        "board": board,
        "measured_at": report["generated_at"],
        "protocol": report["protocol"],
        "latency_ms": latency,
        "fps_p50": report["fps_p50"],
        "verdict": report["verdict"],
        "fallback_ops": report["fallback_ops"],
        "fallback_share_pct": report["fallback_share_pct"],
        "memory": memory,
        "notes": report["notes"],
        "status": "measured" if latency.get("p50") is not None else "failed",
        "provenance": prov,
        "thresholds": dict(report.get("thresholds") or THRESHOLDS),
    }
    if report.get("tool_version"):
        entry["tool_version"] = report["tool_version"]
    return entry


def check_env_compatible(board_env: dict, entry: dict) -> None:
    entry_board = entry.get("board") or {}
    for key in ENV_KEYS:
        expected = board_env.get(key)
        actual = entry_board.get(key)
        if expected and actual and expected != actual:
            raise LeaderboardError(
                "environment mismatch on %s: leaderboard is %r but the "
                "report was measured with %r; start a separate board table "
                "instead of mixing environments" % (key, expected, actual))


def check_protocol_compatible(entries: list, entry: dict) -> None:
    """Warn (never block, never stay silent) when an entry was measured
    under a different protocol than the rows already on the board.

    Latency numbers are only comparable within one frozen protocol, so a
    mismatch on sessions/timer must be visible at add time instead of
    quietly mixing incomparable rows. The baseline is the first existing
    row that is not the row being replaced.
    """
    def identity(e):
        return (e.get("model"), e.get("variant", ""), e.get("precision", ""))

    baseline = None
    for existing in entries:
        if identity(existing) != identity(entry):
            baseline = existing
            break
    if baseline is None:
        return
    base_protocol = baseline.get("protocol") or {}
    new_protocol = entry.get("protocol") or {}
    for key in PROTOCOL_KEYS:
        expected = base_protocol.get(key)
        actual = new_protocol.get(key)
        if expected is not None and actual is not None and expected != actual:
            print("rkbench: warning: protocol mismatch on %s: leaderboard "
                  "baseline is %r but this report used %r; the row is "
                  "added, but its numbers are not comparable with the "
                  "existing rows" % (key, expected, actual),
                  file=sys.stderr)


def add_entry(data: dict, entry: dict) -> dict:
    """Insert or replace the entry for the same model+variant+precision.

    Precision is part of a row's identity: an INT8 twin must sit next to
    its FP row, never replace it.
    """
    check_env_compatible(data.get("board") or {}, entry)
    entries = data.setdefault("entries", [])
    check_protocol_compatible(entries, entry)
    for i, existing in enumerate(entries):
        if (existing["model"] == entry["model"]
                and existing.get("variant", "") == entry.get("variant", "")
                and existing.get("precision", "") == entry.get("precision", "")):
            entries[i] = entry
            data["generated_at"] = datetime.now(timezone.utc).isoformat()
            return data
    entries.append(entry)
    data["generated_at"] = datetime.now(timezone.utc).isoformat()
    return data


def load_leaderboard(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise LeaderboardError("cannot read leaderboard %s: %s" % (path, error))
    if (data.get("schema") not in SUPPORTED_SCHEMAS
            or not isinstance(data.get("entries"), list)):
        raise LeaderboardError(
            "%s is not a schema-1/2 leaderboard" % path)
    return data


def save_leaderboard(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")


def sorted_entries(data: dict) -> list:
    def key(entry):
        p50 = entry["latency_ms"].get("p50")
        return (entry["task"], p50 is None, p50 if p50 is not None else 0,
                entry["model"])
    return sorted(data.get("entries", []), key=key)


def _fmt(value, digits=1):
    if value is None:
        return "—"
    if isinstance(value, float):
        return ("%.*f" % (digits, value)).rstrip("0").rstrip(".") if digits else str(value)
    return str(value)


TABLE_HEADERS_EN = ("Model", "Task", "Input", "Precision", "p50 (ms)",
                    "p95 (ms)", "FPS (p50)", "Verdict", "CPU fallback",
                    "RSS Δ (MB)", "Model size (MB)")
TABLE_HEADERS_ZH = ("模型", "任务", "输入", "精度", "p50 (ms)",
                    "p95 (ms)", "FPS (p50)", "判定", "CPU 回退",
                    "RSS Δ (MB)", "模型大小 (MB)")


def render_table(data: dict, headers=TABLE_HEADERS_EN) -> str:
    board = data.get("board") or {}
    lines = [
        "| " + " | ".join(headers) + " |",
        "| --- | --- | --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |",
    ]
    for e in sorted_entries(data):
        latency = e["latency_ms"]
        memory = e.get("memory") or {}
        fallback = e.get("fallback_share_pct")
        size_mb = None
        # Schema 2: the model size lives in file.size_bytes. Schema-1
        # entries may only have the memory copy, so fall back to it.
        size_bytes = (e.get("file") or {}).get("size_bytes")
        if not size_bytes:
            size_bytes = memory.get("file_size_bytes")
        if size_bytes:
            size_mb = round(size_bytes / 1048576.0, 2)
        lines.append(
            "| {model} | {task} | {shape} | {prec} | {p50} | {p95} | {fps} | {verdict} | {fb} | {rss} | {size} |".format(
                model=e["model"] + ((" " + e["variant"]) if e.get("variant") else ""),
                task=e["task"], shape=e.get("input_shape") or "—",
                prec=e.get("precision") or "—",
                p50=_fmt(latency.get("p50"), 2), p95=_fmt(latency.get("p95"), 2),
                fps=_fmt(e.get("fps_p50"), 1), verdict=e["verdict"],
                fb=("—" if fallback is None else _fmt(fallback, 2) + "%"),
                rss=_fmt(memory.get("rss_delta_mb"), 1),
                size=_fmt(size_mb, 2)))
    runtime = str(board.get("runtime") or "?").split(" ")[0]
    header = ("Board: {label} ({soc_model}) · runtime {runtime} · driver {driver}"
              .format(label=board.get("board_label") or "?",
                      soc_model=board.get("soc_model") or board.get("soc") or "?",
                      runtime=runtime,
                      driver=board.get("driver") or "?"))
    return header + "\n\n" + "\n".join(lines) + "\n"


def render_leaderboard_md(data: dict) -> str:
    board = data.get("board") or {}
    parts = [
        "# RKNN leaderboard — %s" % (board.get("board_label") or "board"),
        "",
        "Measured with rk-bench under one frozen protocol (warmup 10 + 50 runs,",
        "PERF_RUN hardware timing, zero inputs). Generated from",
        "`data/leaderboard.json` — do not edit numbers here by hand.",
        "Data freshness is per entry: judge it by each row's `measured_at`,",
        "not by the date of this file.",
        "",
        render_table(data).rstrip(),
        "",
        "Verdicts: `NPU_ONLY` means no operator fell back to the CPU (input/output",
        "staging excluded), `MIXED` / `CPU_HEAVY` mean real fallback work runs on",
        "the CPU, `UNKNOWN` means the model could not be measured. RSS Δ is the",
        "process memory increase for load + one run (median of 3 fresh processes).",
        "Input is the model's declared tensor shape (the RKNN model zoo FP",
        "models are NHWC, e.g. 1x640x640x3). p50/p95 are medians of 3",
        "independent sessions after a priming cycle; see the README's",
        "\"How it is measured\" section for why both steps exist.",
        "",
    ]
    return "\n".join(parts)


README_BEGIN = "<!-- LEADERBOARD:BEGIN -->"
README_END = "<!-- LEADERBOARD:END -->"


def update_readme(readme_path: Path, data: dict, headers=TABLE_HEADERS_EN) -> None:
    text = readme_path.read_text(encoding="utf-8")
    if README_BEGIN not in text or README_END not in text:
        raise LeaderboardError(
            "README %s lacks the %s / %s markers" % (readme_path, README_BEGIN, README_END))
    before, rest = text.split(README_BEGIN, 1)
    _, after = rest.split(README_END, 1)
    block = README_BEGIN + "\n" + render_table(data, headers).rstrip() + "\n" + README_END
    readme_path.write_text(before + block + after, encoding="utf-8")
