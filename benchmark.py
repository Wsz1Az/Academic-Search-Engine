from pathlib import Path
from timeit import repeat
from statistics import median
import ast, os, tempfile, sys
root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))

# Load only the production function, without model or web-server initialization.
from typing import List, Tuple, Dict
source = ast.parse((root / "backend/main.py").read_text(encoding="utf-8"))
node = next(n for n in source.body if isinstance(n, ast.FunctionDef) and n.name == "compute_metrics")
exec(compile(ast.Module(body=[node], type_ignores=[]), "backend/main.py", "exec"))
items = list(enumerate([True, False, True, False, False, True, False, False, False, False]))
def run():
    return compute_metrics(items)
result = run()
assert result == dict(p_at_5=0.4, p_at_10=0.3, map=0.7222, n_relevant=3)
print("Relevant ranks      1, 3, 6")
print("P@5 / P@10          0.40 / 0.30")
print("Single-query AP     0.7222")

samples = repeat(run, number=10000, repeat=7)
print(f"Median of 7 batches {median(samples)*1e6/10000:.3f} us/op")

