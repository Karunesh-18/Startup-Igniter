# Startup Igniter

## DGX access (self-hosted Qwen)
Shared host: other users occupy ports 8000-8002, so we use our own range. Account is `sece2026-faculty02` with **password auth** (password is not stored in the repo; ask the user). Home is `/data/user/sece2026-faculty02`. The old student36 account/setup is gone.

- SSH: `ssh sece2026-faculty02@aicentre.sece.ac.in` (LAN fallback: `192.168.4.99`). From an agent shell, use paramiko with the password (no key install).
- Ports: vLLM heavy `47001`, vLLM fast `47002`, backend dev API `47000`
- Models (switched for speed on 2026-11-13): heavy **Qwen3-8B**, fast **Qwen3-4B** (`bundle/models/`). 32B is not downloaded; `python scripts/fetch_models.py Qwen/Qwen3-32B` (HF is ~100 MB/s) to go back.
- Tunnel from the dev PC (prompts for the password):
  `ssh -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -N -L 47001:localhost:47001 -L 47002:localhost:47002 sece2026-faculty02@aicentre.sece.ac.in`
- Start/stop servers on the DGX (`cd ~/Startup-Igniter && . .venv/bin/activate` first; vLLM 0.33, torch 2.14/CUDA 13): `training/serve/vllm_up.sh` / `vllm_down.sh`. Currently run with
  `LLM_MODEL_HEAVY=Qwen/Qwen3-8B LLM_MODEL_FAST=Qwen/Qwen3-4B MODEL_PATH_HEAVY=$PWD/bundle/models/Qwen3-8B MODEL_PATH_FAST=$PWD/bundle/models/Qwen3-4B TP_HEAVY=1 GPUS_HEAVY=GPU-643ab719-7f13-1df0-bf72-bb0625718347 GPUS_FAST=GPU-b50226f4-dd42-b69a-ab6d-91808f105dd1 GPU_UTIL=0.5 MAX_LEN=32768`
  via `(setsid nohup bash training/serve/vllm_up.sh > logs/vllm_up.log 2>&1 < /dev/null &)`; loading takes ~3 min. Check `curl localhost:47001/health`.
- Backend against the tunnel:
  `LLM_BASE_URL=http://localhost:47001/v1 LLM_BASE_URL_FAST=http://localhost:47002/v1 LLM_MODEL_HEAVY=Qwen/Qwen3-8B LLM_MODEL_FAST=Qwen/Qwen3-4B LLM_ALLOW_MOCK=false ALLOWED_ORIGINS=http://localhost:5173 python -m uvicorn api.main:app --host 127.0.0.1 --port 47000`
- Open the frontend as `localhost:5173`, not `127.0.0.1` (CORS).

- Autorun: `dev.cmd` (repo root) starts tunnel (type the password in its window) + backend + frontend if their ports are free, then curls health on 47001/47002/47000/5173. It does not start vLLM on the DGX.

- GPUs: 8 B200s; only physical GPU 1 is split into MIG slices, the rest are whole. Pin GPUs by UUID (`nvidia-smi -L`), since CUDA ordinals skip MIG GPUs. Heavy uses physical 0, fast uses physical 2. Copy shell scripts to the DGX with LF endings.
- LoRA adapters: not present on this account (were trained for the old 32B/8B setup, see `docs/ops/training.md`). Leave `LLM_ADAPTER_CREWS` unset.

## Conventions
- All prices in rupees (INR, paise in the DB); never use `$`.

## Architecture notes
- `ai/pipeline.py::run_pipeline` is the single entry for a 13-crew run; the API runs it in `backend/services/runner.py` as a background task (events buffered in memory, report persisted to `analyses.result`). Run ONE API process.
- Scores are 0-100 everywhere, confidence 0-1 (normalised by `ai/shared/digest.py`). Never guess scales in the UI.
- Evidence: `ai/evidence/{sources,signals,ledger}.py`. A claim is `supported` only with a verbatim quote from a fetched source.
- Plans: Free (3 analyses, redacted preview via `services/entitlements.redact`), Report ₹299 (unlocks one analysis), Pro ₹999/mo. All money is INR in paise; the LLM is told to answer in ₹ (`CURRENCY_RULE` in `ai/llm/gateway.py`).
- Auth: Supabase JWT verified against JWKS (`backend/core/auth.py`). No unverified-claims fallback anywhere.
- Supabase project `oonbpirmxlmnavycjhjt`; DB via the Session pooler (password is percent-encoded in `backend/.env`; `alembic upgrade head` works). Email confirmation is on; Google provider is off.
- Vite dev server and API may already be running from earlier sessions: check ports 5173/47000 and kill stale processes before restarting.
- When writing files from bash heredocs, backslash escapes (`\n`, `\b`) get mangled; use the Write/Edit tools for code containing them.
