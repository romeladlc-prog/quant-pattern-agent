"""Same script, bars and arguments; only loads .env first, which the script itself never does."""
import os, runpy, sys
sys.path.insert(0, ".")
from dotenv import load_dotenv
load_dotenv(".env")
assert os.getenv("FRED_API_KEY"), "FRED_API_KEY missing"
sys.argv = ["validate_patterns_adjusted.py", "--data", "C:/dev/quant/data/pat_sip", "--label", "sip", "--out", "C:/dev/quant/results/patterns_sip_macro_fred"]
runpy.run_path("validate_patterns_adjusted.py", run_name="__main__")
