import concurrent.futures
import json
import os
import re
import subprocess
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone

HEADERS = {"User-Agent": "poidh-research-termux/1.0"}
GOOD_RPCS = ["https://base-rpc.publicnode.com", "https://mainnet.base.org"]

with open("data/claims_2026.json", "r", encoding="utf-8") as f:
    claims_2026 = json.load(f)
with open("data/transactions.json", "r", encoding="utf-8") as f:
    txs = json.load(f)
with open("data/wallet_onchain.json", "r", encoding="utf-8") as f:
    wallet_onchain = json.load(f)

# 1. Lengkapi sisa wallet RPC yang terlewat
all_wallets = sorted({(c.get("issuer") or "").lower() for c in claims_2026 if c.get("issuer")})
missing_wallets = [w for w in all_wallets if w not in wallet_onchain]

if missing_wallets:
    print(f"Retrying {len(missing_wallets)} missing RPC wallets...")
    poidh_base = {}
    poidh_all = {}
    for t in txs:
        a = (t.get("address") or "").lower()
        if not a:
            continue
        poidh_all[a] = poidh_all.get(a, 0) + 1
        if t.get("chainId") == 8453:
            poidh_base[a] = poidh_base.get(a, 0) + 1

    for i in range(0, len(missing_wallets), 10):
        chunk = missing_wallets[i:i + 10]
        calls = []
        for idx, w in enumerate(chunk):
            calls.append({"jsonrpc": "2.0", "id": idx * 2, "method": "eth_getTransactionCount", "params": [w, "latest"]})
            calls.append({"jsonrpc": "2.0", "id": idx * 2 + 1, "method": "eth_getCode", "params": [w, "latest"]})
        payload = json.dumps(calls).encode("utf-8")
        for r_idx in range(4):
            rpc = GOOD_RPCS[(i + r_idx) % len(GOOD_RPCS)]
            try:
                req = urllib.request.Request(rpc, data=payload, headers={"Content-Type": "application/json", **HEADERS})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                if isinstance(res, list):
                    rmap = {r["id"]: r.get("result") for r in res if isinstance(r, dict) and "result" in r}
                    for idx, w in enumerate(chunk):
                        if (idx * 2) in rmap:
                            nonce = int(rmap[idx * 2] or "0x0", 16)
                            is_c = len(rmap.get(idx * 2 + 1) or "0x") > 2
                            pb = poidh_base.get(w, 0)
                            wallet_onchain[w] = {
                                "base_nonce": nonce,
                                "is_contract_on_base": is_c,
                                "poidh_tx_base": pb,
                                "poidh_tx_all": poidh_all.get(w, 0),
                                "tunnel_vision_ratio": round(min(1.0, pb / nonce), 4) if nonce > 0 else None,
                            }
                    break
            except Exception:
                time.sleep(0.7)
        time.sleep(0.35)

    with open("data/wallet_onchain.json", "w", encoding="utf-8") as f:
        json.dump(wallet_onchain, f, indent=2)
print(f"RPC Coverage now: {len(wallet_onchain)}/{len(all_wallets)} wallets")

# 2. Fetch 2 KB awal dari unique claim.url (IPFS / Metadata / Image Reuse)
uri_path = "data/uri_meta.json"
if os.path.exists(uri_path):
    with open(uri_path, "r", encoding="utf-8") as f:
        uri_meta = json.load(f)
else:
    uri_meta = {}

unique_urls = sorted({(c.get("url") or "").strip() for c in claims_2026 if (c.get("url") or "").strip()})
todo_urls = [u for u in unique_urls if u not in uri_meta]
print(f"\nUnique claim URLs in 2026: {len(unique_urls)} (already cached: {len(uri_meta)}, to fetch: {len(todo_urls)})")

def normalize_url(u):
    if u.startswith("ipfs://"):
        return "https://ipfs.io/ipfs/" + u[7:].lstrip("/")
    return u

def normalize_img_ref(img):
    if not img or not isinstance(img, str):
        return ""
    img = img.strip()
    m = re.search(r"(Qm[1-9A-HJ-NP-Za-km-z]{44,}|bafy[a-zA-Z0-9]{40,})", img)
    if m:
        return m.group(1)
    return img[:160]

def inspect_uri(raw_url):
    target = normalize_url(raw_url)
    if not target.startswith("http"):
        return raw_url, {"status": "non_http", "is_poidh_uploader": False, "is_json": False, "ctype": "", "image_ref": ""}

    req = urllib.request.Request(target, headers={**HEADERS, "Range": "bytes=0-3071"})
    try:
        with urllib.request.urlopen(req, timeout=7) as resp:
            status = getattr(resp, "status", 200)
            ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            chunk = resp.read(3072)
            text = chunk.decode("utf-8", errors="ignore").strip()

            is_json = False
            is_poidh = False
            image_ref = ""

            if text.startswith("{") or "json" in ctype:
                is_json = True
                # Cek external_url poidh uploader & field image (bahkan jika JSON terpotong di 3KB)
                if '"external_url"' in text and "https://poidh.xyz" in text:
                    is_poidh = True
                m_img = re.search(r'"image"\s*:\s*"([^"]+)"', text)
                if m_img:
                    image_ref = normalize_img_ref(m_img.group(1))
            elif ctype.startswith("image/"):
                image_ref = normalize_img_ref(raw_url)

            return raw_url, {
                "status": status,
                "ctype": ctype,
                "is_json": is_json,
                "is_poidh_uploader": is_poidh,
                "image_ref": image_ref,
            }
    except urllib.error.HTTPError as e:
        return raw_url, {"status": f"http_{e.code}", "ctype": "", "is_json": False, "is_poidh_uploader": False, "image_ref": ""}
    except Exception:
        return raw_url, {"status": "err", "ctype": "", "is_json": False, "is_poidh_uploader": False, "image_ref": ""}

if todo_urls:
    BATCH = 300
    for start in range(0, len(todo_urls), BATCH):
        batch = todo_urls[start:start + BATCH]
        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
            for u, res in ex.map(inspect_uri, batch):
                uri_meta[u] = res
        with open(uri_path, "w", encoding="utf-8") as f:
            json.dump(uri_meta, f)
        done = min(start + BATCH, len(todo_urls))
        print(f"  URI check progress: {done}/{len(todo_urls)}")

# 3. GitHub Repo Velocity
gh_token = os.environ.get("GITHUB_TOKEN", "").strip()
if not gh_token:
    try:
        gh_token = subprocess.check_output(["gh", "auth", "token"], stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        gh_token = ""

print(f"\nGitHub API mode: {'AUTHENTICATED (5000/hr)' if gh_token else 'UNAUTHENTICATED (capped to 50 Dec repos)'}")

GH_RE = re.compile(r"https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)")
SKIP_OWNERS = {"orgs", "topics", "sponsors", "features", "marketplace", "explore", "settings"}

repo_claims = []
for c in claims_2026:
    blob = f"{c.get('title', '')} {c.get('description', '')} {c.get('url', '')}"
    for owner, repo in GH_RE.findall(blob):
        if owner.lower() in SKIP_OWNERS:
            continue
        repo = repo.rstrip(".,);]").removesuffix(".git")
        if repo:
            repo_claims.append((c.get("month"), f"{owner}/{repo}"))

# Prioritaskan repo bulan Desember terlebih dahulu
dec_repos = sorted({r for m, r in repo_claims if m == "2026-12"})
all_repos = sorted({r for _, r in repo_claims})
target_repos = all_repos if gh_token else dec_repos[:50]

gh_path = "data/github_repos.json"
if os.path.exists(gh_path):
    with open(gh_path, "r", encoding="utf-8") as f:
        gh_data = json.load(f)
else:
    gh_data = {}

todo_repos = [r for r in target_repos if r not in gh_data]
print(f"Unique GitHub repos in 2026: {len(all_repos)} (Dec: {len(dec_repos)}), querying: {len(todo_repos)}")

for idx, slug in enumerate(todo_repos):
    url = f"https://api.github.com/repos/{slug}"
    hdrs = {**HEADERS, "Accept": "application/vnd.github+json"}
    if gh_token:
        hdrs["Authorization"] = f"Bearer {gh_token}"
    try:
        req = urllib.request.Request(url, headers=hdrs)
        with urllib.request.urlopen(req, timeout=10) as resp:
            d = json.loads(resp.read().decode("utf-8"))
            created_ts = int(datetime.fromisoformat(d["created_at"].replace("Z", "+00:00")).timestamp())
            pushed_ts = int(datetime.fromisoformat(d["pushed_at"].replace("Z", "+00:00")).timestamp())
            gh_data[slug] = {
                "ok": True,
                "created_at": created_ts,
                "pushed_at": pushed_ts,
                "size_kb": d.get("size", 0),
                "fork": d.get("fork", False),
                "owner_type": (d.get("owner") or {}).get("type"),
                "stars": d.get("stargazers_count", 0),
            }
    except urllib.error.HTTPError as e:
        gh_data[slug] = {"ok": False, "status": e.code}
        if e.code in (403, 429):
            print("  GitHub rate limit reached, stopping early gracefully.")
            break
    except Exception:
        gh_data[slug] = {"ok": False, "status": "err"}

    if (idx + 1) % 30 == 0:
        with open(gh_path, "w", encoding="utf-8") as f:
            json.dump(gh_data, f, indent=2)
        print(f"  GitHub progress: {idx+1}/{len(todo_repos)}")
    time.sleep(0.08 if gh_token else 0.25)

with open(gh_path, "w", encoding="utf-8") as f:
    json.dump(gh_data, f, indent=2)

ok_uris = sum(1 for v in uri_meta.values() if v.get("status") == 200 or v.get("status") == 206)
poidh_up = sum(1 for v in uri_meta.values() if v.get("is_poidh_uploader"))
print(f"\nDONE! URI readable: {ok_uris}/{len(uri_meta)}, poidh-uploader metadata: {poidh_up}")
print(f"GitHub repos recorded: {sum(1 for v in gh_data.values() if v.get('ok'))}/{len(gh_data)}")
