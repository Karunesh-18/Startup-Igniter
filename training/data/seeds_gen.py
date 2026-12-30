"""Extend the 10 hand-written seed ideas with model-written ones (the corpus is otherwise far too small).

Usage (LLM_BASE_URL pointed at the heavy vLLM server):
    python -m training.data.seeds_gen --n 50 --out training/data/corpus/extra_seeds.json

Each call asks for a handful of distinct ideas for one (category, quality band); the
output is checked and near-duplicates of existing seeds are dropped.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import List

from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from ai.llm.gateway import get_gateway
from ai.shared.constants import ModelTier
from training.data.taxonomy import SEED_IDEAS, QualityBand

CATEGORIES = sorted({s.category for s in SEED_IDEAS})
BAND_HINT = {
    QualityBand.FRAGMENT: "one or two underspecified sentences",
    QualityBand.STANDARD: "one clear paragraph of 2-4 sentences",
    QualityBand.DETAILED: "two short paragraphs that already state the customer, pricing and market context",
}


class Ideas(BaseModel):
    ideas: List[str] = Field(description="Distinct startup idea descriptions, plain text.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n", type=int, default=50, help="Approximate number of new seeds.")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    gw = get_gateway()
    combos = [(c, b) for c in CATEGORIES for b in QualityBand]
    per_call = 3
    out, seen = [], {s.idea_text.lower()[:60] for s in SEED_IDEAS}
    i = 0
    while len(out) < args.n and i < len(combos) * 3:
        cat, band = combos[i % len(combos)]
        i += 1
        res = gw.invoke_structured(
            system_prompt="You write realistic, varied startup idea descriptions, as founders submit them. "
                          "Mix Indian and global markets, B2B and B2C, early and later stage. Return only JSON.",
            user_prompt=f"Write {per_call} different {cat} startup ideas. Each is {BAND_HINT[band]}. "
                        "Do not reuse a company name. No numbering.",
            schema_class=Ideas, tier=ModelTier.HEAVY, temperature=0.9, allow_mock_fallback=False,
        )
        for text in res.ideas:
            text = " ".join(text.split())
            if len(text) < 20 or text.lower()[:60] in seen:
                continue
            seen.add(text.lower()[:60])
            out.append({"id": f"gen-{len(out) + 1:03d}", "category": cat, "quality_band": band.value, "idea_text": text})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out[: args.n], indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(out[: args.n])} seeds to {args.out}")


if __name__ == "__main__":
    main()
