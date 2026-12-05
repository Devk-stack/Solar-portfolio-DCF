"""Runs under LibreOffice's Python (has uno, no pandas): libreoffice-python run_pivots.py spec.json"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pivot
spec = json.load(open(sys.argv[1]))
pivot.start_office()
pivot.add_pivots(spec["src"], spec["out"], spec["data_sheet"], spec["pivots"])
os.system("pkill -f soffice")
