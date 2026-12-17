"""Call a running API (uvicorn api.main:app). Standard library only."""
import json
import urllib.request

payload = {"ph": 7.20, "paco2": 25, "hco3": 10, "sodium": 140, "chloride": 100}
req = urllib.request.Request("http://127.0.0.1:8000/analyze", data=json.dumps(payload).encode(),
                             headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req) as resp:
    out = json.load(resp)
print(out["rule_based"]["classification"], "| agreement:", out["agreement"], "| ml:", out["ml_status"])
