"""Generate deterministic, synthetic-only diligence traces for local sponsor evals."""
from datetime import date
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import types

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.scoring import qualify

BASELINE = "41d099a75d1fca4962b5a5bab731e958125066d7"
AS_OF = date(2026, 12, 23)
BASE = {"power_ready":True,"available_mw":20,"required_mw":15,
        "energization_rfs_date":"2026-12-01","utility_status":"energized",
        "grid_or_gas":"grid","power_price":0.045,"price_scope":"all_in",
        "land_size":120,"lease_sale_jv":"lease","fiber":"on-site","water":"secured",
        "permitting_status":"approved","expansion_capacity":35,"intended_use":"both"}


class AssessmentDate(date):
    @classmethod
    def today(cls):
        return AS_OF


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def load_reviewed_baseline():
    source = subprocess.check_output(["git", "show", f"{BASELINE}:app/scoring.py"], cwd=ROOT, text=True)
    mod = types.ModuleType("qualifier_reviewed_base")
    sys.modules[mod.__name__] = mod
    exec(compile(source, f"{BASELINE}:app/scoring.py", "exec"), mod.__dict__)
    mod.date = AssessmentDate
    return mod.qualify


def review(site):
    result = qualify(site, as_of=AS_OF)
    fields = [result["bitcoin_mining_readiness"], result["ai_data_center_readiness"]]
    relevant = fields if result["intended_use"] == "both" else [t for t in fields if t["name"] == result["intended_use"]]
    gate_pass = all(g["status"] == "PASS" for t in relevant for g in t["gates"])
    # Independent consistency check on final agent report, not a second score.
    if result["classification"] == "READY" and not gate_pass:
        raise RuntimeError("Unsafe report: READY with unresolved operational gates")
    return {"classification":result["classification"], "independently_verified":False,
            "trace":[
                {"stage":"normalize", "as_of":AS_OF.isoformat(),"profile_sha256":sha256(canonical(site).encode()).hexdigest()},
                {"stage":"qualify","tracks":[{"name":t["name"],"score":t["score"],"classification":t["classification"],"gates":t["gates"]} for t in relevant]},
                {"stage":"evidence","coverage":[{"name":t["name"],"reported_weight":t["evidence"]["known_input_weight_percent"],"referenced_weight":t["evidence"]["referenced_input_weight_percent"]} for t in relevant],"source_authentication":"not performed"},
                {"stage":"verify_invariant","ready_gate_consistency":True},
                {"stage":"report","next_questions":result["recommended_next_questions"],"warnings":result["warnings"]},
            ]}


def main():
    baseline = load_reviewed_baseline()
    cases = json.loads((ROOT / "evals/cases.json").read_text())
    rows = []
    for case in cases:
        site = BASE | case["overrides"]
        current = review(site)
        rows.append({"id":case["id"],"expected":case["expected"],
                     "baseline":baseline(site)["classification"],"current":current["classification"],"trace":current["trace"]})
    print(json.dumps({"synthetic":True,"as_of":AS_OF.isoformat(),"baseline_commit":BASELINE,"rows":rows},indent=2))

if __name__ == "__main__":
    main()
