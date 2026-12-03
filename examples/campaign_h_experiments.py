"""Predeclared H experiment suite, preserving all candidate and replicate outcomes."""
from pathlib import Path
import sys
from aetherlife.research import discover, hypotheses, read_plan
from aetherlife.storage import json_write


def main(path):
    root=Path(path);root.mkdir(parents=True,exist_ok=False)
    plans=Path(__file__).parent/'plans'
    search=discover(read_plan(plans/'discovery.json'),root/'discovery')
    tests=hypotheses(read_plan(plans/'hypotheses.json'),root/'hypotheses')
    json_write(root/'summary.json',dict(discovery=search,hypotheses=tests))


if __name__=='__main__':main(sys.argv[1])
