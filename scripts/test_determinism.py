"""Test in-process determinism of two consecutive simulation runs with same seed."""
import pathlib, os, shutil, sys
sys.path.insert(0, '.')
from backend.app.orchestrator import SimulationOrchestrator
from backend.app.retraining import RetrainingManager

_ROOT = pathlib.Path('.')
_ORIG = _ROOT / 'data' / 'aegis.db'

# Run 1
db1 = _ROOT / 'data' / 'test_det_1.db'
if db1.exists(): os.remove(db1)
shutil.copy2(_ORIG, db1)
orch1 = SimulationOrchestrator(db_path=db1)
mgr1 = RetrainingManager(db_path=db1)
orch1.retrain_callback = mgr1.retrain
r1 = orch1.run_simulation(run_id='det1', mode='demo', attack_family='adaptive',
                           num_rounds=10, seed=1, retraining_manager=mgr1)

# Run 2
db2 = _ROOT / 'data' / 'test_det_2.db'
if db2.exists(): os.remove(db2)
shutil.copy2(_ORIG, db2)
orch2 = SimulationOrchestrator(db_path=db2)
mgr2 = RetrainingManager(db_path=db2)
orch2.retrain_callback = mgr2.retrain
r2 = orch2.run_simulation(run_id='det2', mode='demo', attack_family='adaptive',
                           num_rounds=10, seed=1, retraining_manager=mgr2)

# Compare
all_match = True
for i in range(10):
    s1 = r1['round_summaries'][i]
    s2 = r2['round_summaries'][i]
    fs_match = abs(s1['final_score'] - s2['final_score']) < 1e-10
    dec_match = s1['decision'] == s2['decision']
    aid_match = s1['action_id'] == s2['action_id']
    status = 'MATCH' if (fs_match and dec_match and aid_match) else 'DIFFER'
    if status == 'DIFFER':
        all_match = False
    print(f"R{i+1}: {status}  aid={s1['action_id']}/{s2['action_id']}  "
          f"fs={s1['final_score']:.6f}/{s2['final_score']:.6f}  "
          f"dec={s1['decision']}/{s2['decision']}")

print(f"\nOverall: {'ALL MATCH' if all_match else 'DIFFERENCES FOUND'}")

os.remove(db1)
os.remove(db2)
