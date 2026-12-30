#!/usr/bin/env bash
# Corpus -> per-crew LoRA adapters for all 12 crews on the DGX.
#
#   bash scripts/train_all.sh data [N_EXTRA_SEEDS]   needs vllm_up.sh running (teacher = base Qwen3-32B on :47001)
#   bash scripts/train_all.sh train [32b|8b] [crews] stops vLLM, trains one crew per free GPU, in parallel
#   bash scripts/train_all.sh all                    data then train 32b
#
# Env: EPOCHS (default 3), WORKERS (generation concurrency, default 8), MAX_GPUS (default 8),
#      FREE_MIB (a GPU counts as free below this used memory, default 60000; MIG-sliced GPUs are skipped), DRY_RUN=1 prints steps.
# Adapters land in training/adapters/qwen3-<size>/<crew>/ (vllm_up.sh attaches them, 32B ones to :47001).
# The 8B adapters only serve the FAST tier, which the crews do not use: train 32B for the pipeline.
set -euo pipefail
cd "$(dirname "$0")/.."
STAGE="${1:-all}"
run() { echo "+ $*"; if [ "${DRY_RUN:-0}" != 1 ]; then "$@"; fi; }
C=training/data/corpus
mkdir -p "$C" logs

# crew dir -> crew id (ai/crews names; ids per docs/README.md)
CREWS=(idea_validation market_research research_patent feasibility business_planning product_development legal_compliance branding_marketing funding growth_scaling community reporting)
crew_id() { local i; for i in "${!CREWS[@]}"; do [ "${CREWS[$i]}" = "$1" ] && echo $((i + 1)) && return; done; }

do_data() {
  export LLM_BASE_URL="${LLM_BASE_URL:-http://localhost:47001/v1}" LLM_ALLOW_MOCK=false
  run python -m training.data.seeds_gen --n "${1:-50}" --out "$C/extra_seeds.json"
  run python -m training.data.generate --out "$C/raw.jsonl" --seeds-file "$C/extra_seeds.json" --workers "${WORKERS:-8}"
  run python -m training.data.filter --in "$C/raw.jsonl" --out "$C/filtered.jsonl"
  local crew d
  for crew in "${CREWS[@]}"; do
    d="$C/$crew"; mkdir -p "$d"
    if [ "${DRY_RUN:-0}" != 1 ]; then
      python - "$C/filtered.jsonl" "$(crew_id "$crew")" "$d/filtered.jsonl" <<'PY'
import json, sys
src, cid, dst = sys.argv[1], int(sys.argv[2]), sys.argv[3]
n = 0
with open(src, encoding="utf-8") as f, open(dst, "w", encoding="utf-8") as o:
    for line in f:
        if json.loads(line)["crew_id"] == cid:
            o.write(line); n += 1
print(dst, n, "rows")
PY
    fi
    run python -m training.data.splits --in "$d/filtered.jsonl" --out-dir "$d"
    for s in train val; do run python -m training.data.to_chat_format --in "$d/$s.jsonl" --out "$d/$s.chat.jsonl"; done
  done
}

free_gpus() {  # UUIDs of whole (non-MIG) GPUs that are lightly used and usable by CUDA
  # MIG slices are ~23 GB (cannot hold a 32B model) and CUDA ordinals skip them, so select by UUID, never by index.
  local u
  nvidia-smi --query-gpu=uuid,memory.used,mig.mode.current --format=csv,noheader,nounits |
    awk -F', ' -v max="${FREE_MIB:-60000}" '$3 == "Disabled" && $2 < max {print $1}' | head -n "${MAX_GPUS:-8}" |
    while read -r u; do
      CUDA_VISIBLE_DEVICES=$u python -c "import torch; torch.cuda.mem_get_info(0)" >/dev/null 2>&1 && echo "$u" || true
    done
}

train_one() {  # crew size gpu
  local crew=$1 size=$2 gpu=$3 cfg="logs/train-$2-$1.yaml" base rank
  if [ "$size" = 32b ]; then rank=32; else rank=16; fi
  base="$PWD/bundle/models/Qwen3-${size^^}"
  sed -e "s#@BASE@#$base#g" -e "s#@SIZE@#$size#g" -e "s#@CREW@#$crew#g" -e "s#@RANK@#$rank#g" \
      -e "s#@ALPHA@#$((rank * 2))#g" -e "s#@EPOCHS@#${EPOCHS:-3}#g" training/configs/qwen3-lora-1gpu.yaml > "$cfg"
  echo "[$crew] GPU $gpu -> logs/train-$size-$crew.log"
  if [ "${DRY_RUN:-0}" = 1 ]; then return; fi
  PYTORCH_ALLOC_CONF=expandable_segments:True HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 CUDA_VISIBLE_DEVICES=$gpu \
    python -m axolotl.cli.train "$cfg" > "logs/train-$size-$crew.log" 2>&1
}

do_train() {
  local size="${1:-32b}" crews=("${CREWS[@]}")
  [ -n "${2:-}" ] && read -ra crews <<< "${2//,/ }"
  run bash training/serve/vllm_down.sh   # free the GPUs we own
  mapfile -t gpus < <(free_gpus)
  [ "${#gpus[@]}" -gt 0 ] || { echo "no free whole GPU (non-MIG, used memory < ${FREE_MIB:-60000} MiB)"; exit 1; }
  echo "free GPUs: ${gpus[@]}"
  local crew i=0 ok=0 fail=0
  declare -A pid_crew=()
  for crew in "${crews[@]}"; do
    while [ "${#pid_crew[@]}" -ge "${#gpus[@]}" ]; do   # all GPUs busy: wait for one job to end
      wait -n || true
      for p in "${!pid_crew[@]}"; do kill -0 "$p" 2>/dev/null || unset "pid_crew[$p]"; done
    done
    # first GPU not held by a running job
    local g busy
    for g in "${gpus[@]}"; do
      busy=0; for p in "${!pid_crew[@]}"; do [ "${pid_crew[$p]#*:}" = "$g" ] && busy=1; done
      [ "$busy" = 0 ] && break
    done
    train_one "$crew" "$size" "$g" & pid_crew[$!]="$crew:$g"
  done
  wait || true
  for crew in "${crews[@]}"; do
    if [ -f "training/adapters/qwen3-$size/$crew/adapter_model.safetensors" ]; then ok=$((ok + 1)); else fail=$((fail + 1)); echo "MISSING adapter: $crew (see logs/train-$size-$crew.log)"; fi
  done
  echo "adapters written: $ok, missing: $fail. Run the docs/ops/eval.md gates, then bash training/serve/vllm_up.sh."
}

case "$STAGE" in
  data) do_data "${2:-50}" ;;
  train) do_train "${2:-32b}" "${3:-}" ;;
  all) do_data 50; do_train 32b ;;
  *) echo "usage: $0 data|train|all"; exit 2 ;;
esac
