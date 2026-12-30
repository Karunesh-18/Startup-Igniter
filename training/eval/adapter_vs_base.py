"""Compare each crew's LoRA adapter with the base model on HELD-OUT seeds only.

Both runs go through the real gateway with the repair loop off, so this measures raw compliance:
schema validity, numeric-range compliance, list-field fill (same metrics as harness.py). The
adapter is selected the way the pipeline does it: LLM_ADAPTER_CREWS plus the run's crew key.
A crew is promoted only if the adapter is at least as good as base on validity and numeric
compliance and clears the report.py minimums. There is no LLM judge here (it needs a
second, independent model); quality beyond format still needs a human look at a few outputs.

Usage (LLM_BASE_URL pointing at the vLLM heavy server with the adapters attached):
    python -m training.eval.adapter_vs_base --out training/eval/results/adapter_vs_base.json [--crews feasibility,funding]
"""

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from ai.llm.gateway import LLMGateway
from ai.shared.constants import ModelTier
from ai.shared.errors import OutputValidationError, StartupOSAIError
from ai.shared.progress import start_run
from training.data.agent_registry import all_targets
from training.data.generate import build_prompt, schema_for
from training.data.taxonomy import SEED_IDEAS, QualityBand, SeedIdea
from training.eval.harness import _non_empty_list_fields, _numeric_fields_in_range
from training.eval.report import MIN_NUMERIC_RANGE_COMPLIANCE, MIN_SCHEMA_VALIDITY_RATE

CORPUS = REPO_ROOT / "training" / "data" / "corpus"
CREWS = ["idea_validation", "market_research", "research_patent", "feasibility", "business_planning",
         "product_development", "legal_compliance", "branding_marketing", "funding", "growth_scaling",
         "community", "reporting"]


def test_seeds(crew: str) -> List[SeedIdea]:
    by_id = {s.id: s for s in SEED_IDEAS}
    extra = CORPUS / "extra_seeds.json"
    if extra.exists():
        for d in json.loads(extra.read_text(encoding="utf-8")):
            by_id[d["id"]] = SeedIdea(d["id"], d["category"], QualityBand(d["quality_band"]), d["idea_text"])
    ids = {json.loads(line)["seed_id"] for line in (CORPUS / crew / "test.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()}
    return [by_id[i] for i in sorted(ids) if i in by_id]


def run_one(gw: LLMGateway, crew: str, adapter: bool, target: Any, seed: SeedIdea) -> Dict[str, Any]:
    run = start_run()  # ContextVar per worker thread: the gateway reads run.crew to pick the adapter
    run.crew = crew
    schema = schema_for(target)
    system_prompt, user_prompt = build_prompt(seed, target)
    try:
        inst = gw.invoke_structured(system_prompt=system_prompt, user_prompt=user_prompt, schema_class=schema,
                                    tier=ModelTier.HEAVY, repair_attempts=0, allow_mock_fallback=False,
                                    max_tokens=12000 if target.crew_level else 4096)
    except (OutputValidationError, StartupOSAIError) as err:
        return {"valid": 0, "error": str(err)[:160]}
    nc, no = _numeric_fields_in_range(schema, inst)
    lc, lo = _non_empty_list_fields(schema, inst)
    return {"valid": 1, "nc": nc, "no": no, "lc": lc, "lo": lo}


def summarize(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(rows)
    nc, no = sum(r.get("nc", 0) for r in rows), sum(r.get("no", 0) for r in rows)
    lc, lo = sum(r.get("lc", 0) for r in rows), sum(r.get("lo", 0) for r in rows)
    return {"n": n, "validity": sum(r["valid"] for r in rows) / n if n else 0.0,
            "numeric": no / nc if nc else None, "list_fill": lo / lc if lc else None,
            "errors": [r["error"] for r in rows if "error" in r][:3]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--crews", default=",".join(CREWS))
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    gw = LLMGateway()
    report: Dict[str, Any] = {}
    for crew in args.crews.split(","):
        crew_id = CREWS.index(crew) + 1
        targets = [t for t in all_targets() if t.crew_id == crew_id]
        seeds = test_seeds(crew)
        jobs = [(t, s) for t in targets for s in seeds]
        res: Dict[str, Any] = {}
        for label, adapter in (("base", False), ("adapter", True)):
            os.environ["LLM_ADAPTER_CREWS"] = crew if adapter else ""
            with ThreadPoolExecutor(args.workers) as pool:
                rows = list(pool.map(lambda j: run_one(gw, crew, adapter, j[0], j[1]), jobs))
            res[label] = summarize(rows)
        b, a = res["base"], res["adapter"]
        fails = []
        if a["validity"] < MIN_SCHEMA_VALIDITY_RATE:
            fails.append(f"validity {a['validity']:.0%} < {MIN_SCHEMA_VALIDITY_RATE:.0%}")
        if a["validity"] < b["validity"]:
            fails.append(f"validity below base ({a['validity']:.0%} vs {b['validity']:.0%})")
        if a["numeric"] is not None and a["numeric"] < MIN_NUMERIC_RANGE_COMPLIANCE:
            fails.append(f"numeric {a['numeric']:.0%} < {MIN_NUMERIC_RANGE_COMPLIANCE:.0%}")
        if a["numeric"] is not None and b["numeric"] is not None and a["numeric"] < b["numeric"]:
            fails.append(f"numeric below base ({a['numeric']:.0%} vs {b['numeric']:.0%})")
        res["promote"] = not fails
        res["fails"] = fails
        report[crew] = res
        print(f"{crew}: base validity {b['validity']:.0%} / adapter {a['validity']:.0%} (n={a['n']}) -> "
              f"{'PROMOTE' if not fails else 'HOLD: ' + '; '.join(fails)}", flush=True)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("promote:", ",".join(c for c, r in report.items() if r["promote"]) or "none")


if __name__ == "__main__":
    main()
