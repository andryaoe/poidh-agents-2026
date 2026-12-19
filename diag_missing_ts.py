import json
import urllib.request

HEADERS = {"User-Agent": "poidh-research/1.0", "Accept": "application/json"}

def get(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))

with open("data/claims.json") as f:
    claims = json.load(f)
with open("data/transactions.json") as f:
    txs = json.load(f)

print("Max timestamp in txs.json:", max(t["timestamp"] for t in txs if t.get("timestamp")))
print("Last 3 claims sample:", [(c["chainId"], c["id"], c["onChainId"], c["bountyId"]) for c in claims[-3:]])

for url in [
    "https://indexer.poidh.xyz/api/v1/transactions?limit=5&offset=13700",
    "https://indexer.poidh.xyz/api/v1/transactions?chainId=8453&limit=5&offset=13000",
    "https://indexer.poidh.xyz/api/v1/transactions?chainId=8453&action=claim%20created&limit=5&offset=8000",
]:
    try:
        res = get(url)
        rows = res if isinstance(res, list) else res.get("data", res)
        print("URL:", url)
        print("  Type/Len:", type(res).__name__, len(rows) if isinstance(rows, list) else str(res)[:200])
        if isinstance(rows, list) and rows:
            print("  First item:", rows[0])
    except Exception as e:
        print("URL ERR:", url, e)

# Cek detail 1 claim terakhir lewat /claims/{chainId}/{claimId}
last_c = claims[-1]
try:
    detail = get(f"https://indexer.poidh.xyz/api/v1/claims/{last_c['chainId']}/{last_c['id']}?include=transactions")
    print("Claim detail keys:", list(detail.keys()) if isinstance(detail, dict) else type(detail))
    print("Claim detail sample:", json.dumps(detail)[:400])
except Exception as e:
    print("Claim detail err:", e)
