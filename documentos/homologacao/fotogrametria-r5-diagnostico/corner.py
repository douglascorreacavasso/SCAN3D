from pathlib import Path
import argparse, cv2, json, diag
ap=argparse.ArgumentParser();ap.add_argument('--repo',required=True);ap.add_argument('--out',required=True);args=ap.parse_args()
repo=Path(args.repo); pins={p:diag.gitblob(repo/p) for p in diag.SOURCE};assert pins==diag.SOURCE
out=Path(args.out);out.mkdir(exist_ok=False)
cv2.setNumThreads(2)
r=diag.one(73503,[79,94,58],'box',list(range(-45,121,15)),out)
rec=dict(source_pins=pins,criteria_sha=diag.sha(Path(__file__).with_name('criterios-canto.md')),benchmark_sha=diag.sha(diag.__file__),scene=r)
(out/'receipt.json').write_text(json.dumps(rec,indent=2,ensure_ascii=False));print(r['accepted_pairs'],r['tracks'],r['seed_found'],r['seed_stages'])
