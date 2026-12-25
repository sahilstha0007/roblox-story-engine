---
name: autoresearch
description: Run karpathy/autoresearch's autonomous LLM pretraining research loop - edit train.py, train for a fixed 5-minute budget, keep improvements by val_bpb, log every experiment to results.tsv, repeat overnight. Use when the user asks to run autoresearch, set up an autonomous training/research session, run overnight ML experiments, or tune a small GPT pretraining run.
---

# autoresearch

Give an AI agent a small, real LLM pretraining setup and let it run experiments autonomously: modify `train.py`, train for a fixed 5 minutes, check whether `val_bpb` improved, keep or discard the commit, log it, repeat. Upstream: https://github.com/karpathy/autoresearch.

This skill is packaged from that repo; `assets/` holds its files (`program.md` is the canonical agent prompt, `prepare.py`, `train.py`, `pyproject.toml`, `README.md`, `analysis.ipynb`).

## Requirements (check before promising anything)

- **A single NVIDIA GPU with CUDA** (upstream tested on H100). The training script uses PyTorch CUDA kernels / Flash Attention style ops; there is no CPU or AMD path upstream.
- Python 3.10+ and `uv`.
- If this machine has no NVIDIA GPU (e.g. the HP Pavilion laptop with AMD integrated graphics), say so plainly and ask for a CUDA machine or SSH box before starting. Do not fake a run.

## Setup (first time in a working directory)

Work in a copy of `assets/` (or a clone of the upstream repo) inside a workspace the user names, e.g. `~/autoresearch` or the project's `research/autoresearch/`. Never edit the installed skill folder itself.

1. **Agree on a run tag** with the user (e.g. `dec25`). Branch `autoresearch/<tag>` must not already exist.
2. **Install and prepare data**:
   - `uv sync`
   - `uv run prepare.py` (one-time, ~2 min: downloads data shards + trains the BPE tokenizer into `~/.cache/autoresearch/`)
   - Verify `~/.cache/autoresearch/` has data shards and a tokenizer. If not, the user must run `uv run prepare.py`.
3. **Create the branch**: `git checkout -b autoresearch/<tag>` from the current main/master.
4. **Read the in-scope files** for full context: `README.md`, `prepare.py` (fixed, do not modify), `train.py` (the only file you edit).
5. **Initialize `results.tsv`** with just the header row:

   ```
   commit	val_bpb	memory_gb	status	description
   ```

6. Confirm setup looks good, then start the loop. Note: the user asked for an autonomous run, so once setup is confirmed do not pause to ask whether to continue.

## Experiment loop

LOOP FOREVER until the human stops you:

1. Check git state (branch/commit).
2. Hack `train.py` with one experimental idea.
3. `git commit`.
4. Run with output fully redirected: `uv run train.py > run.log 2>&1` (never `tee` or flood context).
5. Read the metrics: `grep "^val_bpb:\|^peak_vram_mb:" run.log`.
6. Empty grep = crash. `tail -n 50 run.log` for the traceback; fix dumb bugs and rerun, otherwise log `crash` and move on.
7. Append one tab-separated row to `results.tsv` (leave it **untracked** by git): `commit`, `val_bpb` (0.000000 for crashes), `memory_gb` (peak_vram_mb/1024, 0.0 for crashes), `status` (`keep`/`discard`/`crash`), short description.
8. `val_bpb` lower than the current best -> keep the commit (advance the branch).
9. Equal or worse -> `git reset` back to where the experiment started.
10. Pick the next idea. If stuck, re-read `train.py`/`prepare.py`, combine near-misses, try more radical but simple changes.

## Rules

- **Only edit `train.py`.** `prepare.py` is read-only (evaluation harness, data, tokenizer, fixed constants: `MAX_SEQ_LEN=2048`, `TIME_BUDGET=300`, `EVAL_TOKENS=40*524288`).
- **No new dependencies**; only what `pyproject.toml` already has.
- **Metric is `val_bpb` from `evaluate_bpb`** in `prepare.py` - never modify the metric.
- **Fixed 5-minute budget**, so `training_seconds` is not a tuning target.
- **VRAM is a soft constraint**: modest increases for real gains are fine, blow-ups are not.
- **Simplicity criterion**: simpler code wins ties; deleting code with equal-or-better `val_bpb` is a win; a 0.001 gain for 20 lines of hacky code is not.
- **First run is always the baseline** with the unmodified `train.py`.
- **Timeout**: a run over 10 minutes is a failure - kill it, log `discard`, revert.
- **Never stop** the loop to ask whether to continue; the human may be asleep and expects ~12 experiments/hour.

## Output format from a run

```
---
val_bpb:          0.997900
training_seconds: 300.1
total_seconds:    325.9
peak_vram_mb:     45060.2
mfu_percent:      39.80
total_tokens_M:   499.6
num_steps:        953
num_params_M:     50.3
depth:            8
```

For smaller GPUs (untested upstream advice): lower `DEPTH` (8 -> 4), use `WINDOW_PATTERN = "L"`, lower `TOTAL_BATCH_SIZE` to e.g. `2**14`, lower `MAX_SEQ_LEN`/`EVAL_TOKENS`/`VOCAB_SIZE` in `prepare.py` before the run, and reduce `DEVICE_BATCH_SIZE` to fit VRAM.

## Reference

- `assets/program.md` - the canonical upstream agent prompt (read it if this file and it disagree about the loop).
- `assets/README.md` - project context and platform notes.
