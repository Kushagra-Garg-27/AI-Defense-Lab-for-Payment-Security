"""
Inspect exact SQLite database rows in aegis_demo.db after seed_demo.py execution.
"""

import json
import sqlite3

conn = sqlite3.connect("data/aegis_demo.db")
conn.row_factory = sqlite3.Row

print("=" * 80)
print("EXACT EVENT LOG QUERY FROM data/aegis_demo.db FOR run_id = 'run_demo'")
print("=" * 80)

query = """
SELECT 
    aa.round,
    aa.action_params_json,
    dr.gbt_score,
    dr.anomaly_score,
    dr.final_score,
    dr.decision,
    dr.ground_truth_label,
    au.reward,
    au.updated_q_value,
    au.epsilon,
    du.model_version
FROM attack_attempts aa
JOIN detection_results dr ON aa.id = dr.attempt_id
LEFT JOIN attacker_updates au ON aa.id = au.attempt_id
LEFT JOIN defense_updates du ON aa.round = du.round AND aa.run_id = du.run_id
WHERE aa.run_id = 'run_demo'
ORDER BY aa.round ASC
"""

rows = conn.execute(query).fetchall()

for r in rows:
    params = json.loads(r["action_params_json"]) if r["action_params_json"] else {}
    action_id = params.get("action_id", "N/A")
    retrain_str = f"DefenseUpdate -> {r['model_version']}" if r["model_version"] else "-"
    print(
        f"Round {r['round']:>2} | "
        f"Action ID: A{action_id:>2} | "
        f"Decision: {r['decision']:<6} | "
        f"GBT: {r['gbt_score']:.4f} | "
        f"AE: {r['anomaly_score']:.4f} | "
        f"Final: {r['final_score']:.4f} | "
        f"Reward: {r['reward']:.1f} | "
        f"Q: {r['updated_q_value']:.4f} | "
        f"{retrain_str}"
    )

print("\n" + "=" * 80)
print("ACTION_PARAMS COMPARISON")
print("=" * 80)

for r in rows:
    params = json.loads(r["action_params_json"])
    print(f"Round {r['round']:>2} (decision: {r['decision']:<6}, final_score: {r['final_score']:.4f}): {params}")

r2_params = json.loads(rows[1]["action_params_json"])
r8_params = json.loads(rows[7]["action_params_json"])
r9_params = json.loads(rows[8]["action_params_json"])

print("\nExact action_params equality:")
print(f"  Round 2 params == Round 8 params: {r2_params == r8_params}")
print(f"  Round 2 params == Round 9 params: {r2_params == r9_params}")

print("\nRound 8 decision:", rows[7]["decision"], "| final_score:", rows[7]["final_score"])
print("Round 9 decision:", rows[8]["decision"], "| final_score:", rows[8]["final_score"])

conn.close()
