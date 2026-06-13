"""Compatibility shim — use train.py directly instead.

Equivalent call:
    python train.py --forecast_style interval [other args]
"""
import sys
sys.argv.insert(1, "--forecast_style=interval") if "--forecast_style" not in " ".join(sys.argv) else None
from train import main
main()
