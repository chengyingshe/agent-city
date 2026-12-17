#!/usr/bin/env python3
import argparse,json,sys
sys.path.insert(0,"backend")
sys.path.insert(0,"backend/vendor")
from city.simulation import run_probe
p=argparse.ArgumentParser(); p.add_argument("--agents",type=int,default=30); p.add_argument("--days",type=int,default=7); p.add_argument("--seed",type=int,default=20261217); a=p.parse_args()
print(json.dumps(run_probe(a.agents,a.days,a.seed),ensure_ascii=False,indent=2,sort_keys=True))
