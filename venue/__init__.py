"""Independent v2.2 reading and conditional venue probabilities."""
from pathlib import Path
from paper_eval.catalog import ROOT

HERE = Path(__file__).resolve().parent
DATA = ROOT / "data/venue"
OUT = ROOT / "results/venue"
PROMPT = ROOT / "prompts/physics-paper-eval-v2.2.txt"
