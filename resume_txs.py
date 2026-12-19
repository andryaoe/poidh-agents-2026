import json
import time
import urllib.request
import urllib.error

BASE_URL = "https://indexer.poidh.xyz/api/v1"
HEADERS = {"User-Agent": "poidh-research-termux/1.0", "Accept": "application/json"}

def fetch_json(url, retries=5):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=25) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            print(f"  [ERR] {e} retry {attempt+1}/{retries}...")
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Failed fetching {url}")

with open("data/transactions.json", "r", encoding="utf-8") as f:
    txs = json.load(f)

offset = len(txs)
print(f"Resuming transactions from offset={offset}...")

page_size = 100
while True:
    url = f"{BASE_URL}/transactions?limit={page_size}&offset={offset}"
    rows = fetch_json(url)
    if not isinstance(rows, list):
        rows = rows.get("data", []) if isinstance(rows, dict) else []
    if not rows:
        print(f"Reached end at offset={offset}")
        break

    txs.extend(rows)
    offset += len(rows)
    if offset % 1000 < len(rows) or len(rows) < page_size:
        print(f"  Total transactions: {len(txs)}")
    if len(rows) < page_size:
        break
    time.sleep(0.05)

with open("data/transactions.json", "w", encoding="utf-8") as f:
    json.dump(txs, f)

print(f"DONE! Total transactions saved: {len(txs)}")
