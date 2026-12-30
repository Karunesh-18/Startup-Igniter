# Training: corpus, framework, and configs

## Framework choice: axolotl

Considered: **axolotl**, **torchtune**, raw **TRL + FSDP**.

**Decision: axolotl.** It wraps FSDP and DeepSpeed under one YAML-driven
interface (see `training/configs/*.yaml`), has direct Qwen3 architecture
support, and its config format is easy to diff and keep in version control —
important here since every crew needs its own config (per-crew adapters, see
[ADR 0003](../architecture/0003-qwen3-base-models.md)) and those configs
should read as data, not as a Python training script duplicated 12 times.
torchtune is comparably capable but younger and less battle-tested for the
LoRA+full-SFT+multi-GPU combination this project needs from day one; raw
TRL+FSDP would mean hand-rolling the config-driven layer axolotl already
provides, for no benefit specific to this project's needs.

## Pipeline

```
training/data/taxonomy.py       10 seed ideas x category x quality-band
        ↓
training/data/generate.py       cross seeds x targets (agent_registry.py),
                                 call the gateway (teacher = BASE Qwen3-32B on
                                 :47001, i.e. self-distillation), validate,
                                 drop failures, write JSONL; crews 4-12 use
                                 the exact spec_runner prompts
        ↓
training/data/filter.py         MinHash near-dup removal (per target),
                                 length bounds
        ↓
training/data/splits.py         train/val/test split BY SEED IDEA, never by row
        ↓
training/data/to_chat_format.py flat rows -> axolotl's messages[] shape
        ↓
accelerate launch -m axolotl.cli.train training/configs/<model>-<method>.yaml
```

Concretely, for one crew:

```bash
python -m training.data.generate --out training/data/corpus/idea_validation/raw.jsonl
python -m training.data.filter   --in  training/data/corpus/idea_validation/raw.jsonl \
                                  --out training/data/corpus/idea_validation/filtered.jsonl
python -m training.data.splits   --in  training/data/corpus/idea_validation/filtered.jsonl \
                                  --out-dir training/data/corpus/idea_validation/
python -m training.data.to_chat_format --in training/data/corpus/idea_validation/train.jsonl \
                                        --out training/data/corpus/idea_validation/train.chat.jsonl
python -m training.data.to_chat_format --in training/data/corpus/idea_validation/val.jsonl \
                                        --out training/data/corpus/idea_validation/val.chat.jsonl
accelerate launch -m axolotl.cli.train training/configs/qwen3-32b-lora.yaml
```

## Corpus design principle: teach form, not facts

Training data teaches each agent its output schema, reasoning shape, and
calibration. Market sizes, competitors, and prior art arrive at inference
time from retrieval ([ADR 0005](0005-grounding-layer.md)) and are never
baked into weights, where they go stale and resurface as confident
hallucination. Concretely: a training target's `citations` field references
`[src:N]`-style provenance from the prompt's supplied research bundle
snippets, never a real company/paper name the model wasn't given.

This is also why a fine-tuned 32B can plausibly match a 70B on this specific
task shape (see [ADR 0003](../architecture/0003-qwen3-base-models.md)): the
job is structured extraction over supplied context, not recall.

## Quality gates (never train on repaired/salvaged output)

`generate.py` **drops** any example that fails schema validation — it never
retries with the gateway's repair loop
([ADR 0001](../architecture/0001-llm-gateway.md)) to salvage a bad
generation into a training example. A repaired example's "fix" may have been
mechanical (e.g. clamping an out-of-range number) rather than a genuinely
better answer, and training on it would teach the model to reproduce that
same mechanical pattern rather than get the reasoning right the first time.

`filter.py` additionally drops near-duplicates (the teacher model tends
toward similar phrasing across seed ideas in the same category) and
length-outliers.

## Corpus size

The current `training/data/taxonomy.py` has 10 seed ideas across 8
categories. **This is a starting scaffold, not a production-sized corpus** —
scale up the seed set (more ideas per category, deliberately adversarial
fragments, non-English submissions if the product needs them) before
expecting a real fine-tune to generalize. Track corpus size and diversity
metrics in `docs/ops/eval.md`'s promotion record once real training begins.

## Configs

| File | Model | Method | Hardware |
|---|---|---|---|
| `training/configs/qwen3-32b-lora.yaml` | Qwen3-32B | LoRA (r=32) | 8xB200, DDP |
| `training/configs/qwen3-8b-lora.yaml` | Qwen3-8B | LoRA (r=16) | 8xB200, DDP |
| `training/configs/qwen3-32b-full.yaml` | Qwen3-32B | Full SFT | 8xB200, FSDP full-shard |
| `training/configs/qwen3-8b-full.yaml` | Qwen3-8B | Full SFT | 8xB200, FSDP full-shard |

**LoRA is the recommended default** for both models — see the comment at the
top of `qwen3-32b-full.yaml` for when full-SFT is actually worth its
materially higher compute/iteration cost.

Each config currently targets `training/data/corpus/idea_validation/` as a
worked example — copy per crew, changing the dataset paths and
`lora_out_dir`/`output_dir`.

### Resource envelope (see each config file's own comments for the derivation)

| Config | Approx. VRAM | Effective batch |
|---|---|---|
| qwen3-8b-lora | small fraction of one B200 | 128 |
| qwen3-32b-lora | ~70GB/GPU (DDP-replicated) | 128 |
| qwen3-8b-full | ~128GB total, FSDP-sharded | 128 |
| qwen3-32b-full | ~512GB total, FSDP-sharded across 8 GPUs | 128 |

**None of these numbers are validated against a real run yet** — see
[dgx-runbook.md](dgx-runbook.md)'s "known unknowns." Update this table with
real measurements from the first actual training job.

## First real run (2026-10-24)

What was actually done and measured, replacing the estimates above:

- **Corpus:** 60 seeds (10 hand-written + 50 written by the base 32B via `training/data/seeds_gen.py`) x 28 targets = 1680 rows, 2 dropped on validation, 0 removed by `filter.py`. Crews 4-12 are crew-level: 42 train / 9 val / 9 test rows each. Crews 1-3: 252-294 train rows. Crew-level rows use the exact `spec_runner` prompts the pipeline sends.
- **Teacher:** the base Qwen3-32B served by vLLM (self-distillation). The corpus teaches output format, not new knowledge.
- **Training:** Qwen3-32B LoRA (r=32, alpha=64), 3 epochs, sequence 14336, micro-batch 1 x accumulation 4, no sample packing, SDPA attention (no flash-attn in the venv). One crew per GPU via `scripts/train_all.sh train 32b` (`training/configs/qwen3-lora-1gpu.yaml`).
- **Resources measured:** ~70-72 GiB per GPU; 1.8-2.5 s/step; idea_validation (189 steps) about 6 min, market_research (221 steps) about 9 min, small crews (32 steps) about 2-3 min including model load. All 12 crews took about 35 min on 2 GPUs. Each adapter is about 1 GB.
- **Eval:** `training/eval/adapter_vs_base.py`, held-out test seeds only, repair loop off. Base and adapter both scored 100% schema validity on every crew (n = 8-63 per crew), so all 12 pass the gate, but the gate cannot tell them apart from base. Training loss ended near 0.19 (ppl ~1.2) and eval loss was flat at 0.20-0.22. There is no quality judge yet; do not enable an adapter on this evidence alone.
- **Enabling an adapter:** set `LLM_ADAPTER_CREWS=feasibility,funding` (comma-separated crew keys) in the API's environment. `ai/llm/gateway.py::_model_for` then sends that crew's heavy-tier calls to the adapter served by vLLM under the crew's key. Unset means base for everyone (the default).

### DGX GPU gotchas learned the hard way

- GPUs 0-3 and 7 are in **MIG mode** (7 slices of ~23 GB each). A process sees one 20 GB slice there, which cannot hold a 32B model. Only physical GPUs **4, 5, 6 are whole B200s**, and GPU 5 returned "CUDA-capable device(s) is/are busy or unavailable".
- CUDA ordinals skip MIG GPUs, so they do **not** match `nvidia-smi` indices. `GPUS_HEAVY=0` / `GPUS_FAST=2` for vLLM are CUDA ordinals (physical GPUs 4 and 6). Select training GPUs by **UUID** (`scripts/train_all.sh` does, and tests each with a CUDA call first).
- Shell scripts copied from Windows get CRLF line endings; run `sed -i 's/$//' scripts/*.sh training/serve/*.sh` on the DGX or `set -o pipefail` fails.
- Training needs vLLM stopped on the GPUs it uses (the app is down meanwhile).
