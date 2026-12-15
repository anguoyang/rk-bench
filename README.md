# rk-bench

[![tests](https://github.com/anguoyang/rk-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/anguoyang/rk-bench/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)

**Which model should you run on RK3588 — and how fast will it actually go?**

rk-bench is a measured leaderboard of public models on edge NPUs —
Rockchip RK3588 and Qualcomm QCS6490. Every number is produced on real
hardware under one frozen protocol, by a zero-dependency tool you can
re-run yourself: no copied vendor tables, no wall-clock timing, no guessed
figures. Latency comes from the NPU runtime's own PERF_RUN hardware
counters, and every model also gets a CPU-fallback verdict, so a "fast"
model that secretly runs half its layers on the CPU cannot hide. Failed
conversions are recorded in the tables, not quietly dropped.

```sh
PYTHONPATH=src python3 -m rkbench run yolov8n.rknn --name YOLOv8n --task detect \
  --soc rk3588 --json report.json
```

## GenAI leaderboard — RK3588 + QCS6490

LLM/VLM numbers for two edge NPUs that vendors don't publish tok/s for.
QCS6490 figures are derived from per-graph profiles on a real RB3 Gen 2
(not a Genie end-to-end run — same method for every row, so rows are
comparable). RK3588 figures are end-to-end on real hardware via RKLLM.

| Model | Chip | Prefill (tok/s) | Decode (tok/s) | Status |
| --- | --- | ---: | ---: | --- |
| Qwen3-0.6B | QCS6490 | 1,555 | 24.6 | measured (w4a16, ctx 512) |
| Llama 3.2 1B Instruct | QCS6490 | 1,024 | 16.4 | measured (w4a16, ctx 512) |
| InternVL3.5-2B | QCS6490 | — | — | UNKNOWN — 6 of 9 graphs measured; an FP32 tensor in the vendor's pre-quantized asset blocks the rest |
| Qwen3-0.6B | RK3588 | 281 | 15.59 | measured (RKLLM, independent re-measurement) |
| Qwen2-VL-2B | RK3588 | — | — | FAILED — official rkllm-toolkit 1.3.1 dies at Optimizing 0/28 (`mrope_section`); no public record of this error exists |

Model cards with full protocols:
[Qwen3-0.6B · QCS6490](https://huggingface.co/anguoyang/qwen3-0.6b-qcs6490) ·
[Llama 3.2 1B · QCS6490](https://huggingface.co/anguoyang/llama-3.2-1b-qcs6490) ·
[InternVL3.5-2B · QCS6490](https://huggingface.co/anguoyang/internvl3.5-2b-qcs6490) ·
[Qwen3-0.6B · RK3588](https://huggingface.co/anguoyang/qwen3-0.6b-rkllm-rk3588)

Full QCS6490 dataset (30+ models, all tasks):
[qcs-bench](https://github.com/anguoyang/qcs-bench) ·
Index of every card: [qcs-model-zoo](https://github.com/anguoyang/qcs-model-zoo)

## Leaderboard — RK3588

<!-- LEADERBOARD:BEGIN -->
Board: rk3588 (Rockchip RK3588) · runtime 2.3.2 · driver 0.9.8

| Model | Task | Input | Precision | p50 (ms) | p95 (ms) | FPS (p50) | Verdict | CPU fallback | RSS Δ (MB) | Model size (MB) |
| --- | --- | --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| MobileNetV2 | classify | 1x224x224x3 | INT8 | 4.14 | 4.65 | 241.3 | MIXED | 1.1% | 16.2 | 3.97 |
| MobileNetV2 | classify | 1x224x224x3 | FP | 8.63 | 8.89 | 115.9 | NPU_ONLY | 0% | 23.9 | 7.31 |
| ResNet50-v2 | classify | 1x224x224x3 | INT8 | 13.54 | 15.26 | 73.8 | MIXED | 0.63% | 60.2 | 25.46 |
| ResNet50-v2 | classify | 1x224x224x3 | FP | 25.4 | 29.34 | 39.4 | NPU_ONLY | 0% | 110.1 | 49.92 |
| YOLOv8n | detect | 1x640x640x3 | INT8 | 19.17 | 19.76 | 52.2 | NPU_ONLY | 0% | 22.8 | 4.13 |
| YOLOv5s ReLU | detect | 1x640x640x3 | INT8 | 20.52 | 22.3 | 48.7 | NPU_ONLY | 0% | 30.8 | 8 |
| YOLO11n | detect | 1x640x640x3 | INT8 | 31.2 | 31.69 | 32.1 | NPU_ONLY | 0% | 22.9 | 4.05 |
| YOLOv8n | detect | 1x640x640x3 | FP | 37.5 | 38.58 | 26.7 | NPU_ONLY | 0% | 47.4 | 7.25 |
| YOLOv5s ReLU | detect | 1x640x640x3 | FP | 37.8 | 38.58 | 26.5 | NPU_ONLY | 0% | 52.8 | 15.56 |
| YOLO11n | detect | 1x640x640x3 | FP | 43.67 | 49.79 | 22.9 | NPU_ONLY | 0% | 46.1 | 6.71 |
| PP-YOLOE-s | detect | 1x640x640x3 | FP | 67.71 | 70.44 | 14.8 | NPU_ONLY | 0% | 91.6 | 17.08 |
| YOLOv10s | detect | 1x640x640x3 | FP | 88.09 | 90.49 | 11.4 | NPU_ONLY | 0% | 78.3 | 15.81 |
| YOLOv8n-obb | detect-obb | 1x640x640x3 | FP | 37.65 | 38.26 | 26.6 | NPU_ONLY | 0% | 44.8 | 7.3 |
| RetinaFace Mobile320 | face-detect | 1x320x320x3 | FP | 6.43 | 6.68 | 155.6 | MIXED | 4.05% | 12.9 | 1.49 |
| PP-OCRv4-Det | ocr-detect | 1x480x480x3 | INT8 | 31.39 | 39.99 | 31.9 | NPU_ONLY | 0% | 54.1 | 2.51 |
| PP-OCRv4-Det | ocr-detect | 1x480x480x3 | FP | 47.86 | 49.99 | 20.9 | NPU_ONLY | 0% | 38 | 3.75 |
| PP-OCRv4-Rec | ocr-recognize | 1x48x320x3 | INT8 | 14.16 | 16.96 | 70.6 | MIXED | 2.61% | 18.2 | 4.18 |
| PP-OCRv4-Rec | ocr-recognize | 1x48x320x3 | FP | 22.68 | 26.45 | 44.1 | MIXED | 2.58% | 23.3 | 6.74 |
| YOLOv8n-pose | pose | 1x640x640x3 | INT8 | 31.64 | 32.71 | 31.6 | NPU_ONLY | 0% | 28.4 | 4.98 |
| YOLOv8n-pose | pose | 1x640x640x3 | FP | 49.73 | 51.27 | 20.1 | NPU_ONLY | 0% | 47.6 | 8.17 |
| YOLOv8s-seg | segment | 1x640x640x3 | INT8 | 43.84 | 45.44 | 22.8 | NPU_ONLY | 0% | 47.1 | 12.69 |
| YOLOv8n-seg | segment | 1x640x640x3 | FP | 46.74 | 57.36 | 21.4 | NPU_ONLY | 0% | 50.7 | 7.92 |
| YOLOv8s-seg | segment | 1x640x640x3 | FP | 104.53 | 113.08 | 9.6 | NPU_ONLY | 0% | 112.1 | 24.46 |
<!-- LEADERBOARD:END -->

Full table with method notes: [docs/LEADERBOARD.md](docs/LEADERBOARD.md).
Raw data (the single source of truth): [data/leaderboard.json](data/leaderboard.json).
Each entry also carries `status` and a `provenance` block (who measured it, the source issue, and the SHA-256 of the raw report). Honest gap: of the 23 early entries, 22 predate in-repo report archival, so their `evidence_url` / `report_sha256` are empty; every entry merged from now on must carry its report hash.

[中文说明](README.zh-CN.md)

## How it is measured

- Board: RK3588 (Ubuntu 22.04, kernel 6.1.118), rknpu driver 0.9.8, librknnrt 2.3.2.
  The board is busy (load ≈ 16); that is exactly why latency uses the
  runtime's hardware counters instead of wall-clock time.
- Protocol: a priming cycle first (one sacrificial load + 5 runs in a
  separate process), then **3 independent sessions** (separate processes),
  each warmup 10 + 50 measured runs; the published p50/p95 are the medians
  across sessions and the verdict is the worst session's. Zero inputs
  shaped by the model's own input attributes, default NPU core assignment
  (every report records its core-mask setting in its protocol block;
  `--core-mask` can pin cores explicitly — see
  [docs/CORE_MASK_STUDY.md](docs/CORE_MASK_STUDY.md) for what that does
  and does not buy on RK3588).
  Single sessions on a busy board can sit ~15% off the sustained state —
  one YOLOv5s session measured 43.2 ms against 37.8–38.5 ms in three
  repeat processes — which is why no leaderboard number here ever comes
  from a single session.
  The priming step exists because of a measured quirk: on RK3588 with the
  `rknpu_ondemand` governor, the first RKNN process after an idle gap is
  ~15% slower across *all* runs (YOLO11n: 51.4 ms vs 44.0 ms primed), and
  warmup inside that process does not cure it. rkbench primes by default,
  so the numbers here are the sustained state and a single `rkbench run`
  reproduces them; `--no-prime` skips it and says so in the report.
- CPU fallback: PERF_DETAIL per-layer accounting. `InputOperator` /
  `OutputOperator` staging is structural and never counted as fallback.
  Fallback share < 1% and no single fallback op ≥ 100 µs → `NPU_ONLY`;
  1–20% → `MIXED`; > 20% → `CPU_HEAVY`; unmeasurable → `UNKNOWN`.
  These thresholds match [RK Edge Doctor](https://github.com/anguoyang/rk-edge-doctor),
  the sister project that diagnoses a single model in depth; rk-bench is the
  cross-model leaderboard, and this repository is now the single source of
  truth for the model health data both projects publish.
- Memory: model file size; process RSS increase for load + one run (median
  of 3 fresh probe processes); PERF_DETAIL per-layer RW total per frame.
- Privacy: reports record the model file name and SHA-256 only, never paths,
  and no board serial numbers.

## Usage

```sh
# benchmark one model (run this on the Rockchip board)
PYTHONPATH=src python3 -m rkbench run model.rknn --name YOLOv8n --task detect \
  --soc rk3588 --source-name "RKNN Model Zoo" --json report.json

# add the report to the leaderboard (rejects mismatched runtime/driver/SoC)
PYTHONPATH=src python3 -m rkbench add report.json --into data/leaderboard.json

# regenerate the published tables from the data
PYTHONPATH=src python3 -m rkbench table --from data/leaderboard.json \
  --out docs/LEADERBOARD.md --readme README.md --readme-zh README.zh-CN.md

PYTHONPATH=src python3 -m rkbench --version
```

An optional installation exposes the `rkbench` console command:
`python3 -m pip install .` — running from source above needs no packages.

Exit codes: usage errors 2; a generated report (including an `UNKNOWN` one)
0; `add` environment-validation failures 1.

## Adding a model or a board

Run `rkbench run` on your board and open a **bench-report issue** with the
JSON attached. Entries are only merged into a board table when SoC, runtime
and driver match that table — other boards get their own table instead of a
mixed one. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Evaluation requests

Need a model measured on RK3588 or QCS6490 for your own product, or help reproducing a number published here? Evaluation requests: https://forwarddeployedge.com/packs/services/#section-0 (handled by MicroMotion Labs, https://github.com/micromotion-labs)

## What this is not

No accuracy/mAP evaluation (consult the model's own paper or the official
model zoo), no power measurement, no model conversion, no proprietary
models. Only public models, measured in the open.

Maintained alongside [RK Edge Doctor](https://github.com/anguoyang/rk-edge-doctor)
— if rk-bench saved you a day of guessing, a star helps other Rockchip
developers find it.

Ecosystem list: [awesome-rockchip](https://github.com/anguoyang/awesome-rockchip) — a curated, actively maintained list of Rockchip boards, tools and projects.

## Related projects

- [rk-edge-doctor](https://github.com/anguoyang/rk-edge-doctor) — board, model and RTSP diagnostics for Rockchip hardware (the Doctor checks the board before you bench on it)
- [rk-deploy](https://github.com/anguoyang/rk-deploy) — packaging and fleet deployment for RKNN apps
- [awesome-rockchip](https://github.com/anguoyang/awesome-rockchip) — a curated list of Rockchip boards, tools and projects
