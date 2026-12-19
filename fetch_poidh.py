import json
import os
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone

BASE_URL = "https://indexer.poidh.xyz/api/v1"
HEADERS = {"User-Agent": "poidh-research-termux/1.0", "Accept": "application/json"}
OUT_DIR = "data"
os.makedirs(OUT_DIR, exist_ok=True)


def fetch_json(url, retries=4):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=25) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="ignore")[:200]
            if e.code == 400:
                raise ValueError(f"HTTP 400 on {url}: {body}")
            print(f"  [HTTP {e.code}] retry {attempt+1}/{retries}...")
        except Exception as e:
            print(f"  [ERR] {e} retry {attempt+1}/{retries}...")
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Failed fetching {url}")


def extract_rows(payload, endpoint_name):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in [endpoint_name, "data", "items", "results", "rows"]:
            if isinstance(payload.get(key), list):
                return payload[key]
        for v in payload.values():
            if isinstance(v, list):
                return v
    return []


def fetch_all(endpoint, page_size=100):
    print(f"\n=== Fetching /{endpoint} ===")
    all_rows = []
    offset = 0
    prev_sig = None

    while True:
        url = f"{BASE_URL}/{endpoint}?limit={page_size}&offset={offset}"
        try:
            payload = fetch_json(url)
        except ValueError:
            if page_size > 50:
                page_size = 50
                url = f"{BASE_URL}/{endpoint}?limit={page_size}&offset={offset}"
                payload = fetch_json(url)
            else:
                raise

        rows = extract_rows(payload, endpoint)
        if not rows:
            break

        sig = json.dumps(rows[0], sort_keys=True)[:120]
        if sig == prev_sig:
            print("  Pagination loop detected, stopping.")
            break
        prev_sig = sig

        all_rows.extend(rows)
        offset += len(rows)

        if offset % 1000 < len(rows) or len(rows) < page_size:
            print(f"  Fetched {len(all_rows)} rows...")

        if len(rows) < page_size and offset > len(rows):
            # Pastikan benar-benar halaman terakhir dengan cek 1x lagi hanya jika perlu,
            # tapi umumnya len(rows) < page_size sudah halaman terakhir.
            break

        time.sleep(0.05)

    out_path = os.path.join(OUT_DIR, f"{endpoint}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_rows, f)
    print(f"Saved {len(all_rows)} records -> {out_path}")
    return all_rows


def main():
    snapshot_meta = {
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": BASE_URL,
    }

    bounties = fetch_all("bounties", page_size=100)
    claims = fetch_all("claims", page_size=100)
    transactions = fetch_all("transactions", page_size=100)

    snapshot_meta["counts"] = {
        "bounties": len(bounties),
        "claims": len(claims),
        "transactions": len(transactions),
    }
    with open(os.path.join(OUT_DIR, "snapshot_meta.json"), "w", encoding="utf-8") as f:
        json.dump(snapshot_meta, f, indent=2)

    print("\n=== SAMPLE SCHEMA CHECK ===")
    for name, data in [("bounty", bounties), ("claim", claims), ("transaction", transactions)]:
        if data:
            print(f"\n--- {name.upper()} KEYS & SAMPLE ---")
            print(json.dumps(data[0], indent=2)[:700])


if __name__ == "__main__":
    main()
