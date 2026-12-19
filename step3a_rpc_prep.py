import json
import time
import urllib.request
from collections import Counter
from datetime import datetime, timezone

BASE_RPCS = [
    "https://base-rpc.publicnode.com",
    "https://base.llamarpc.com",
    "https://1rpc.io/base",
    "https://mainnet.base.org",
]
START_2026 = int(datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc).timestamp())
END_2026 = int(datetime(2027, 1, 1, 0, 0, 0, tzinfo=timezone.utc).timestamp())

with open("data/bounties.json", "r", encoding="utf-8") as f:
    bounties = json.load(f)
with open("data/claims.json", "r", encoding="utf-8") as f:
    claims = json.load(f)
with open("data/transactions.json", "r", encoding="utf-8") as f:
    txs = json.load(f)

print(f"Loaded: {len(bounties)} bounties, {len(claims)} claims, {len(txs)} txs")

claim_tx_map = {}
accept_tx_map = {}
earliest_any_claim_tx = {}
poidh_tx_by_wallet_base = Counter()
poidh_tx_by_wallet_all = Counter()

for t in txs:
    addr = (t.get("address") or "").lower()
    cid = t.get("chainId")
    if addr:
        poidh_tx_by_wallet_all[addr] += 1
        if cid == 8453:
            poidh_tx_by_wallet_base[addr] += 1

    action = (t.get("action") or "").lower()
    cl_id = t.get("claimId")
    ts = t.get("timestamp")
    if cl_id is not None and ts is not None:
        key = (cid, cl_id)
        if key not in earliest_any_claim_tx or ts < earliest_any_claim_tx[key]["timestamp"]:
            earliest_any_claim_tx[key] = t
        if "claim" in action and "creat" in action:
            if key not in claim_tx_map or ts < claim_tx_map[key]["timestamp"]:
                claim_tx_map[key] = t
        elif "accept" in action:
            if key not in accept_tx_map or ts < accept_tx_map[key]["timestamp"]:
                accept_tx_map[key] = t

claims_2026 = []
missing_ts = 0
for c in claims:
    key = (c.get("chainId"), c.get("id"))
    tx_obj = claim_tx_map.get(key) or earliest_any_claim_tx.get(key)
    if not tx_obj:
        missing_ts += 1
        continue
    ts = int(tx_obj["timestamp"])
    c_copy = dict(c)
    c_copy["createdAt"] = ts
    c_copy["txHash"] = tx_obj.get("tx")
    c_copy["month"] = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m")
    acc_obj = accept_tx_map.get(key)
    if acc_obj:
        c_copy["acceptedAt"] = int(acc_obj["timestamp"])
    if START_2026 <= ts < END_2026:
        claims_2026.append(c_copy)

bounties_2026 = [
    b for b in bounties
    if b.get("createdAt") and START_2026 <= int(b["createdAt"]) < END_2026
]

print(f"Missing claim timestamps (all-time): {missing_ts}")
print(f"2026 Bounties: {len(bounties_2026)}")
print(f"2026 Claims: {len(claims_2026)}")
print("2026 Claims by month:", sorted(Counter(c["month"] for c in claims_2026).items()))

wallets_2026 = sorted({
    (c.get("issuer") or "").lower()
    for c in claims_2026
    if c.get("issuer")
})
print(f"Unique 2026 claimer wallets: {len(wallets_2026)}")

def rpc_batch(calls, batch_idx):
    payload = json.dumps(calls).encode("utf-8")
    for attempt in range(len(BASE_RPCS) * 2):
        rpc = BASE_RPCS[(batch_idx + attempt) % len(BASE_RPCS)]
        try:
            req = urllib.request.Request(
                rpc,
                data=payload,
                headers={"Content-Type": "application/json", "User-Agent": "poidh-research/1.0"},
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                if isinstance(res, list):
                    return res
        except Exception:
            time.sleep(0.5 * (attempt + 1))
    return []

wallet_onchain = {}
BATCH_SIZE = 15

print("\nQuerying Base Mainnet RPC (nonce + contract code) across 4 public RPCs...")
for b_idx, i in enumerate(range(0, len(wallets_2026), BATCH_SIZE)):
    chunk = wallets_2026[i:i + BATCH_SIZE]
    calls = []
    for idx, w in enumerate(chunk):
        calls.append({"jsonrpc": "2.0", "id": idx * 2, "method": "eth_getTransactionCount", "params": [w, "latest"]})
        calls.append({"jsonrpc": "2.0", "id": idx * 2 + 1, "method": "eth_getCode", "params": [w, "latest"]})

    results = rpc_batch(calls, b_idx)
    res_map = {r["id"]: r.get("result") for r in results if isinstance(r, dict) and "result" in r}
    for idx, w in enumerate(chunk):
        if (idx * 2) not in res_map:
            continue
        nonce = int(res_map[idx * 2] or "0x0", 16)
        code_hex = res_map.get(idx * 2 + 1) or "0x"
        is_contract = len(code_hex) > 2
        poidh_base = poidh_tx_by_wallet_base.get(w, 0)
        wallet_onchain[w] = {
            "base_nonce": nonce,
            "is_contract_on_base": is_contract,
            "poidh_tx_base": poidh_base,
            "poidh_tx_all": poidh_tx_by_wallet_all.get(w, 0),
            "tunnel_vision_ratio": round(min(1.0, poidh_base / nonce), 4) if nonce > 0 else None,
        }
    if (b_idx + 1) % 20 == 0 or (i + BATCH_SIZE) >= len(wallets_2026):
        print(f"  RPC progress: {len(wallet_onchain)}/{len(wallets_2026)} wallets")
    time.sleep(0.25)

with open("data/claims_2026.json", "w", encoding="utf-8") as f:
    json.dump(claims_2026, f)
with open("data/bounties_2026.json", "w", encoding="utf-8") as f:
    json.dump(bounties_2026, f)
with open("data/wallet_onchain.json", "w", encoding="utf-8") as f:
    json.dump(wallet_onchain, f, indent=2)

smart_wallets = sum(1 for v in wallet_onchain.values() if v["is_contract_on_base"])
high_tv = sum(1 for v in wallet_onchain.values() if v["tunnel_vision_ratio"] is not None and v["tunnel_vision_ratio"] >= 0.7 and v["poidh_tx_base"] >= 3)
print(f"\nCoverage: {len(wallet_onchain)}/{len(wallets_2026)} wallets")
print(f"Smart Contract / AA Wallets on Base: {smart_wallets}")
print(f"High Tunnel-Vision (>=70% poidh-only, >=3 tx): {high_tv} wallets")
