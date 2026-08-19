"""Quick check that seed=1 qualifies under PYTHONHASHSEED=0."""
import os, sys, pathlib, json
os.environ["PYTHONHASHSEED"] = "0"
sys.path.insert(0, '.')
from scripts.seed_search import search_seed
res = search_seed(1)
status = "PASS" if res.get("passed") else "FAIL"
print(f"Seed 1: {status}")
print(f"Reason: {res.get('reason', '')}")
if res.get("passed"):
    ev = res["evasion"]
    rc = res["recatch"]
    print(f"Evasion: R{ev['round']} action_id={ev['action_id']} decision={ev['decision']} fs={ev['final_score']:.4f}")
    print(f"Recatch: R{rc['round']} action_id={rc['action_id']} decision={rc['decision']} fs={rc['final_score']:.4f}")
    print(f"params_match={res['params_match']}")
    print(f"Scene 5 params: {json.dumps(ev['action_params'])}")
    print(f"Scene 7 params: {json.dumps(rc['action_params'])}")
