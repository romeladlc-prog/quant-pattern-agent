"""Same script, bars and arguments; only loads .env first, which the script itself never does."""
import os, runpy, sys
N = sys.argv[1]
sys.path.insert(0, ".")
from dotenv import load_dotenv
load_dotenv(".env")
assert os.getenv("FRED_API_KEY"), "FRED_API_KEY missing"
sys.argv = ["validate_patterns_adjusted.py", "--data", f"C:/dev/quant/data/blocks_{N}", "--label", "sip", "--out", f"C:/dev/quant/results/blocks_{N}"]
runpy.run_path("validate_patterns_adjusted.py", run_name="__main__")
