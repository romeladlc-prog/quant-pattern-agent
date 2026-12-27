"""Control: same script and bars, FRED key blanked for this process only (CSV fallback, excluded rows)."""
import os, runpy, sys
os.environ["FRED_API_KEY"] = ""   # load_dotenv does not override an existing variable
sys.path.insert(0, ".")
sys.argv = ["validate_patterns_adjusted.py", "--data", "C:/dev/quant/data/pat_sip", "--label", "sip", "--out", "C:/dev/quant/results/patterns_sip_control_536bdd5"]
runpy.run_path("validate_patterns_adjusted.py", run_name="__main__")
