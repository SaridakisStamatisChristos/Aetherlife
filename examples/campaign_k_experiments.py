"""Predeclared finite-horizon experiment; all seeds and null outcomes retained."""
import argparse
from pathlib import Path
from aetherlife.research import read_plan
from aetherlife.longitudinal import longitudinal

def main():
    p=argparse.ArgumentParser();p.add_argument('out');p.add_argument('--workers',type=int,default=1);args=p.parse_args()
    longitudinal(read_plan(Path(__file__).parent/'plans'/'longitudinal.json'),args.out,args.workers)

if __name__=='__main__':main()
