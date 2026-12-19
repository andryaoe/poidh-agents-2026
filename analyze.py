import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone

with open("data/bounties.json", "r", encoding="utf-8") as f:
    all_bounties = json.load(f)
with open("data/bounties_2026.json", "r", encoding="utf-8") as f:
    bounties_2026 = json.load(f)
with open("data/claims_2026.json", "r", encoding="utf-8") as f:
    claims_2026 = json.load(f)
with open("data/wallet_onchain.json", "r", encoding="utf-8") as f:
    wallet_onchain = json.load(f)
with open("data/uri_meta.json", "r", encoding="utf-8") as f:
    uri_meta = json.load(f)
with open("data/github_repos.json", "r", encoding="utf-8") as f:
    gh_repos = json.load(f)
with open("data/snapshot_meta.json", "r", encoding="utf-8") as f:
    snapshot_meta = json.load(f)

bounty_by_id = {(b.get("chainId"), b.get("id")): b for b in all_bounties}
bounty_by_onchain = {(b.get("chainId"), b.get("onChainId")): b for b in all_bounties}

def get_bounty(c):
    return bounty_by_id.get((c.get("chainId"), c.get("bountyId"))) or bounty_by_onchain.get((c.get("chainId"), c.get("bountyId")))

KW_AGENT_RE = re.compile(
    r"\b(ai\s+agent|autonomous\s+agent|ai-powered|llm|gpt-?4|gpt-?5|claude|openai|anthropic|gemini|deepseek|langchain|autogpt|agentic|mcp|skill\.md)\b",
    re.I,
)
DISCLOSURE_RE = re.compile(
    r"\b(i am an ai|i'm an ai|as an ai|autonomous agent|ai agent submitting|built by an ai|written by an ai|agent research by|submitted autonomously)\b",
    re.I,
)
WEBAPP_RE = re.compile(
    r"https?://[^\s)\]]+\.(?:vercel\.app|github\.io|surge\.sh|workers\.dev|netlify\.app|run402\.com|githack\.com|pages\.dev|replit\.app|railway\.app)",
    re.I,
)
GH_RE = re.compile(r"https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)")
SKIP_GH = {"orgs", "topics", "sponsors", "features", "marketplace", "explore", "settings"}

NO_AI_RE = re.compile(r"\b(no\s+ai|no\s+bots?|human\s+only|humans\s+only|no\s+autonomous|real\s+photo\s+only|no\s+ai-generated)\b", re.I)
IRL_RE = re.compile(r"\b(photo|pic|picture|selfie|video|irl|outside|woods|street|coffee|food|pet|dog|cat|handwritten|paper|draw|sketch|receipt|park|sunset|sky|bike|car|walk|sign)\b", re.I)
DIGITAL_RE = re.compile(r"\b(code|github|website|web\s*app|dashboard|script|api|python|contract|solidity|research|analysis|analyze|audit|scraper|dataset|json|chart|design|logo|meme|agent|ai|bot|tool|cli)\b", re.I)

def classify_bounty(b):
    text = f"{b.get('title', '')} {b.get('description', '')}"
    is_no_ai = bool(NO_AI_RE.search(text))
    is_ai_themed = bool(KW_AGENT_RE.search(text)) and not is_no_ai
    irl_hits = len(IRL_RE.findall(text))
    dig_hits = len(DIGITAL_RE.findall(text))
    if dig_hits > irl_hits and dig_hits >= 1:
        cat = "Digital / Research / Code"
    elif irl_hits >= dig_hits and irl_hits >= 1:
        cat = "Physical / IRL / Photo"
    else:
        cat = "General / Other"
    return {"category": cat, "is_no_ai": is_no_ai, "is_ai_themed": is_ai_themed}

bounty_meta_map = {(b.get("chainId"), b.get("id")): classify_bounty(b) for b in all_bounties}

img_bounties = defaultdict(set)
for c in claims_2026:
    um = uri_meta.get((c.get("url") or "").strip(), {})
    iref = um.get("image_ref") or ""
    if iref:
        img_bounties[iref].add((c.get("chainId"), c.get("bountyId")))
reused_images = {iref for iref, bset in img_bounties.items() if len(bset) >= 2}

claims_by_wallet = defaultdict(list)
for c in claims_2026:
    w = (c.get("issuer") or "").lower()
    if w:
        claims_by_wallet[w].append(c)

wallet_cadence = {}
claim_burst_set = set()
for w, clist in claims_by_wallet.items():
    cs = sorted(clist, key=lambda x: x["createdAt"])
    min_gap = None
    burst_hits = 0
    for idx in range(1, len(cs)):
        p, cur = cs[idx - 1], cs[idx]
        if (p.get("chainId"), p.get("bountyId")) != (cur.get("chainId"), cur.get("bountyId")):
            gap = cur["createdAt"] - p["createdAt"]
            if min_gap is None or gap < min_gap:
                min_gap = gap
            if gap <= 120:
                burst_hits += 1
                claim_burst_set.add((p.get("chainId"), p.get("id")))
                claim_burst_set.add((cur.get("chainId"), cur.get("id")))
    wallet_cadence[w] = {"min_gap_sec": min_gap, "has_burst_120s": burst_hits > 0}

enriched_claims = []
gh_velocity_records = []

for c in claims_2026:
    w = (c.get("issuer") or "").lower()
    u = (c.get("url") or "").strip()
    um = uri_meta.get(u, {})
    title, desc = c.get("title") or "", c.get("description") or ""
    blob = f"{title} {desc} {u}"
    b = get_bounty(c)
    bm = bounty_meta_map.get((b.get("chainId"), b.get("id"))) if b else {"category": "General / Other", "is_no_ai": False, "is_ai_themed": False}

    readable = um.get("status") in (200, 206)
    is_poidh_up = bool(um.get("is_poidh_uploader"))
    uploader_bypass = bool(readable and not is_poidh_up)
    iref = um.get("image_ref") or ""
    is_img_reuse = bool(iref and iref in reused_images)

    has_kw = bool(KW_AGENT_RE.search(blob))
    has_disclosure = bool(DISCLOSURE_RE.search(blob))
    has_webapp = bool(WEBAPP_RE.search(blob))

    gh_slugs = []
    for owner, repo in GH_RE.findall(blob):
        if owner.lower() in SKIP_GH:
            continue
        repo = repo.rstrip(".,);]").removesuffix(".git")
        if repo:
            gh_slugs.append(f"{owner}/{repo}")
    has_github = len(gh_slugs) > 0

    fast_gh = False
    for slug in gh_slugs[:1]:
        gd = gh_repos.get(slug)
        if gd:
            if not gd.get("ok"):
                gh_velocity_records.append({"month": c["month"], "slug": slug, "bucket": "Dead / 404 / Private", "lag_mins": None})
            elif b and b.get("createdAt"):
                lag_mins = round((gd["created_at"] - int(b["createdAt"])) / 60.0, 1)
                if lag_mins < 0:
                    bucket = "Pre-existing Repo (<0m)"
                elif lag_mins <= 30:
                    bucket = "Hyper-fast (0-30m)"
                    fast_gh = True
                elif lag_mins <= 180:
                    bucket = "Fast (30m-3h)"
                    fast_gh = True
                else:
                    bucket = "Iterative (>3h)"
                gh_velocity_records.append({"month": c["month"], "slug": slug, "bucket": bucket, "lag_mins": lag_mins})

    oc = wallet_onchain.get(w, {})
    is_smart = bool(oc.get("is_contract_on_base"))
    tv_ratio = None if is_smart else oc.get("tunnel_vision_ratio")
    is_tv_eoa = bool((not is_smart) and tv_ratio is not None and tv_ratio >= 0.70 and oc.get("poidh_tx_base", 0) >= 3)
    in_cadence = (c.get("chainId"), c.get("id")) in claim_burst_set or wallet_cadence[w]["has_burst_120s"]

    amt_eth = 0.0
    if c.get("isAccepted") and b and b.get("amount"):
        try:
            amt_eth = float(b["amount"]) / 1e18
        except Exception:
            amt_eth = 0.0

    enriched_claims.append({
        "id": c.get("id"),
        "chainId": c.get("chainId"),
        "bountyId": c.get("bountyId"),
        "bountyKey": f"{c.get('chainId')}:{c.get('bountyId')}",
        "month": c["month"],
        "createdAt": c["createdAt"],
        "wallet": w,
        "isAccepted": bool(c.get("isAccepted")),
        "ethWon": amt_eth,
        "descLen": len(desc),
        "readable": readable,
        "uploaderBypass": uploader_bypass,
        "imgReuse": is_img_reuse,
        "hasKw": has_kw,
        "hasDisclosure": has_disclosure,
        "hasGithub": has_github,
        "hasWebapp": has_webapp,
        "fastGh": fast_gh,
        "cadenceWallet": in_cadence,
        "tvEoa": is_tv_eoa,
        "smartWallet": is_smart,
        "bountyCat": bm["category"],
        "bountyNoAi": bm["is_no_ai"],
        "bountyAiThemed": bm["is_ai_themed"],
    })

# Hitung jumlah klaim per bounty & apakah bounty sudah settled (ada pemenang) untuk Fair-Share Win Rate
claims_by_bounty = defaultdict(list)
for ec in enriched_claims:
    claims_by_bounty[ec["bountyKey"]].append(ec)

settled_bounties = {bk for bk, clist in claims_by_bounty.items() if any(x["isAccepted"] for x in clist)}
for ec in enriched_claims:
    b_len = len(claims_by_bounty[ec["bountyKey"]])
    ec["fairShareProb"] = (1.0 / b_len) if (ec["bountyKey"] in settled_bounties and b_len > 0) else None

# Skor Kuadran 2x2 (Tanpa menghukum Smart Wallet poidh!)
wallet_stats = {}
by_w = defaultdict(list)
for ec in enriched_claims:
    by_w[ec["wallet"]].append(ec)

for w, clist in by_w.items():
    n = len(clist)
    oc = wallet_onchain.get(w, {})
    is_smart = bool(oc.get("is_contract_on_base"))
    tv = None if is_smart else oc.get("tunnel_vision_ratio")
    poidh_base = oc.get("poidh_tx_base", 0)
    cad = wallet_cadence.get(w, {})

    readable_n = sum(1 for x in clist if x["readable"])
    bypass_rate = (sum(1 for x in clist if x["uploaderBypass"]) / readable_n) if readable_n else 0.0
    reuse_rate = sum(1 for x in clist if x["imgReuse"]) / n
    art_rate = sum(1 for x in clist if (x["hasGithub"] or x["hasWebapp"])) / n
    kw_rate = sum(1 for x in clist if (x["hasKw"] or x["hasDisclosure"])) / n
    fast_gh_any = any(x["fastGh"] for x in clist)
    lens = sorted(x["descLen"] for x in clist)
    med_len = lens[n // 2]

    # Autonomy Score (0-100) - strictly machine/EOA/bypass signals (NO smart-wallet penalty!)
    autonomy = 0
    if (not is_smart) and tv is not None and poidh_base >= 3:
        if tv >= 0.70:
            autonomy += 35
        elif tv >= 0.40:
            autonomy += 18
    if cad.get("has_burst_120s"):
        autonomy += 30
    if bypass_rate >= 0.50 and readable_n >= 1:
        autonomy += 30
    elif bypass_rate > 0 and readable_n >= 1:
        autonomy += 12
    if reuse_rate >= 0.30 and n >= 2:
        autonomy += 15
    autonomy = min(100, autonomy)

    ai_tool = 0
    if art_rate >= 0.30:
        ai_tool += 35
    elif art_rate > 0:
        ai_tool += 15
    if med_len >= 300:
        ai_tool += 25
    elif med_len >= 120:
        ai_tool += 12
    if kw_rate >= 0.25 or any(x["hasDisclosure"] for x in clist):
        ai_tool += 25
    elif kw_rate > 0:
        ai_tool += 10
    if fast_gh_any:
        ai_tool += 15
    ai_tool = min(100, ai_tool)

    if autonomy >= 40 and ai_tool >= 35:
        quadrant = "Autonomous AI Agent"
    elif autonomy >= 40 and ai_tool < 35:
        quadrant = "Silent / Programmatic Bot"
    elif autonomy < 40 and ai_tool >= 35:
        quadrant = "Human + AI Tools"
    else:
        quadrant = "Organic Human"

    wins = sum(1 for x in clist if x["isAccepted"])
    eth_won = sum(x["ethWon"] for x in clist)
    dec_claims = sum(1 for x in clist if x["month"] == "2026-12")

    wallet_stats[w] = {
        "wallet": w,
        "claims2026": n,
        "claimsDec": dec_claims,
        "wins": wins,
        "winRate": round(wins / n * 100, 2),
        "ethWon": round(eth_won, 4),
        "baseNonce": None if is_smart else oc.get("base_nonce"),
        "poidhTxBase": poidh_base,
        "tunnelVision": tv,
        "isSmartWallet": is_smart,
        "bypassRate": round(bypass_rate * 100, 1),
        "artRate": round(art_rate * 100, 1),
        "medDescLen": med_len,
        "hasBurst120s": bool(cad.get("has_burst_120s")),
        "autonomyScore": autonomy,
        "aiToolScore": ai_tool,
        "quadrant": quadrant,
    }

for ec in enriched_claims:
    ec["quadrant"] = wallet_stats[ec["wallet"]]["quadrant"]

months = sorted({ec["month"] for ec in enriched_claims})

def compute_monthly(subset_claims):
    by_m = defaultdict(list)
    for x in subset_claims:
        by_m[x["month"]].append(x)
    out = []
    for m in months:
        rows = by_m[m]
        n = len(rows)
        if n == 0:
            out.append({"month": m, "claims": 0})
            continue
        read_n = sum(1 for x in rows if x["readable"])
        q_counts = Counter(x["quadrant"] for x in rows)
        out.append({
            "month": m,
            "claims": n,
            "activeWallets": len({x["wallet"] for x in rows}),
            "keywordPct": round(sum(1 for x in rows if x["hasKw"]) / n * 100, 1),
            "disclosurePct": round(sum(1 for x in rows if x["hasDisclosure"]) / n * 100, 1),
            "uploaderBypassPct": round(sum(1 for x in rows if x["uploaderBypass"]) / read_n * 100, 1) if read_n else 0.0,
            "imgReusePct": round(sum(1 for x in rows if x["imgReuse"]) / n * 100, 1),
            "cadencePct": round(sum(1 for x in rows if x["cadenceWallet"]) / n * 100, 1),
            "githubPct": round(sum(1 for x in rows if x["hasGithub"]) / n * 100, 1),
            "webappPct": round(sum(1 for x in rows if x["hasWebapp"]) / n * 100, 1),
            "tunnelVisionPct": round(sum(1 for x in rows if x["tvEoa"]) / n * 100, 1),
            "qAutonomousPct": round(q_counts["Autonomous AI Agent"] / n * 100, 1),
            "qBotPct": round(q_counts["Silent / Programmatic Bot"] / n * 100, 1),
            "qHumanAiPct": round(q_counts["Human + AI Tools"] / n * 100, 1),
            "qOrganicPct": round(q_counts["Organic Human"] / n * 100, 1),
        })
    return out

no_top1_claims = []
for m in months:
    m_rows = [x for x in enriched_claims if x["month"] == m]
    if m_rows:
        top_w = Counter(x["wallet"] for x in m_rows).most_common(1)[0][0]
        no_top1_claims.extend(x for x in m_rows if x["wallet"] != top_w)

seen_wb = set()
one_per_bounty_claims = []
for x in sorted(enriched_claims, key=lambda r: r["createdAt"]):
    k = (x["month"], x["wallet"], x["bountyKey"])
    if k not in seen_wb:
        seen_wb.add(k)
        one_per_bounty_claims.append(x)

no_ai_bounty_claims = [x for x in enriched_claims if not x["bountyAiThemed"]]

lenses = {
    "all": compute_monthly(enriched_claims),
    "no_top1": compute_monthly(no_top1_claims),
    "one_per_bounty": compute_monthly(one_per_bounty_claims),
    "exclude_ai_bounties": compute_monthly(no_ai_bounty_claims),
}

# Negative-Set Self-Check: Physical/IRL photo tasks from non-declaring, non-code wallets
neg_irl_claims = [
    x for x in enriched_claims
    if x["bountyCat"] == "Physical / IRL / Photo"
    and not x["hasGithub"] and not x["hasWebapp"] and not x["hasKw"] and not x["hasDisclosure"]
]
neg_flagged = sum(1 for x in neg_irl_claims if x["quadrant"] in ("Autonomous AI Agent", "Silent / Programmatic Bot"))
neg_validation = {
    "irlSampleClaims": len(neg_irl_claims),
    "flaggedAutoOrBot": neg_flagged,
    "falseFlagUpperBoundPct": round(neg_flagged / len(neg_irl_claims) * 100, 2) if neg_irl_claims else 0.0,
}

# Per-day rate comparison (Nov 30.0 days vs Dec partial days)
dec_max_ts = max(x["createdAt"] for x in enriched_claims if x["month"] == "2026-12")
dec_start_ts = int(datetime(2026, 12, 1, 0, 0, 0, tzinfo=timezone.utc).timestamp())
dec_days = max(1.0, (dec_max_ts - dec_start_ts) / 86400.0)

nov_claims_list = [x for x in enriched_claims if x["month"] == "2026-11"]
dec_claims_list = [x for x in enriched_claims if x["month"] == "2026-12"]
daily_rates = {
    "decDaysElapsed": round(dec_days, 2),
    "novClaimsPerDay": round(len(nov_claims_list) / 30.0, 1),
    "decClaimsPerDay": round(len(dec_claims_list) / dec_days, 1),
    "novBypassPerDay": round(sum(1 for x in nov_claims_list if x["uploaderBypass"]) / 30.0, 1),
    "decBypassPerDay": round(sum(1 for x in dec_claims_list if x["uploaderBypass"]) / dec_days, 1),
    "novAutoBotPerDay": round(sum(1 for x in nov_claims_list if x["quadrant"] in ("Autonomous AI Agent", "Silent / Programmatic Bot")) / 30.0, 1),
    "decAutoBotPerDay": round(sum(1 for x in dec_claims_list if x["quadrant"] in ("Autonomous AI Agent", "Silent / Programmatic Bot")) / dec_days, 1),
}

# Displacement & Slop Tax
displacement = []
for m in months:
    m_rows = [x for x in enriched_claims if x["month"] == m]
    dig = [x for x in m_rows if x["bountyCat"] == "Digital / Research / Code"]
    irl = [x for x in m_rows if x["bountyCat"] == "Physical / IRL / Photo"]
    displacement.append({
        "month": m,
        "digitalClaims": len(dig),
        "irlClaims": len(irl),
        "digitalOrganicPct": round(sum(1 for x in dig if x["quadrant"] == "Organic Human") / len(dig) * 100, 1) if dig else 0.0,
        "irlOrganicPct": round(sum(1 for x in irl if x["quadrant"] == "Organic Human") / len(irl) * 100, 1) if irl else 0.0,
        "digitalAutoBotPct": round(sum(1 for x in dig if x["quadrant"] in ("Autonomous AI Agent", "Silent / Programmatic Bot")) / len(dig) * 100, 1) if dig else 0.0,
        "irlAutoBotPct": round(sum(1 for x in irl if x["quadrant"] in ("Autonomous AI Agent", "Silent / Programmatic Bot")) / len(irl) * 100, 1) if irl else 0.0,
    })

DEC_10_TS = int(datetime(2026, 12, 10, 0, 0, 0, tzinfo=timezone.utc).timestamp())
slop_buckets = defaultdict(lambda: {"bounties": 0, "accepted": 0, "canceled": 0, "openStale": 0, "firstClaimMins": []})
no_ai_audit = {"bounties": 0, "claims": 0, "autoBotClaims": 0, "bypassClaims": 0, "humanAiClaims": 0, "keywordClaims": 0}

for b in bounties_2026:
    bk = f"{b.get('chainId')}:{b.get('id')}"
    b_claims = sorted(claims_by_bounty.get(bk, []), key=lambda x: x["createdAt"])
    bm = bounty_meta_map.get((b.get("chainId"), b.get("id")), {})

    if bm.get("is_no_ai"):
        no_ai_audit["bounties"] += 1
        no_ai_audit["claims"] += len(b_claims)
        no_ai_audit["autoBotClaims"] += sum(1 for x in b_claims if x["quadrant"] in ("Autonomous AI Agent", "Silent / Programmatic Bot"))
        no_ai_audit["bypassClaims"] += sum(1 for x in b_claims if x["uploaderBypass"])
        no_ai_audit["humanAiClaims"] += sum(1 for x in b_claims if x["quadrant"] == "Human + AI Tools")
        no_ai_audit["keywordClaims"] += sum(1 for x in b_claims if x["hasKw"])

    if int(b["createdAt"]) > DEC_10_TS:
        continue
    fast_flood = sum(1 for x in b_claims if (x["createdAt"] - int(b["createdAt"])) <= 7200)
    if len(b_claims) == 0:
        bkt = "0 Claims"
    elif fast_flood >= 5 or len(b_claims) >= 15:
        bkt = "Heavy Flood (>=5 in 2h or >=15 total)"
    elif len(b_claims) >= 5:
        bkt = "Moderate (5-14 claims)"
    else:
        bkt = "Low Competition (1-4 claims)"

    has_winner = any(x["isAccepted"] for x in b_claims)
    slop_buckets[bkt]["bounties"] += 1
    if has_winner:
        slop_buckets[bkt]["accepted"] += 1
    elif b.get("isCanceled"):
        slop_buckets[bkt]["canceled"] += 1
    else:
        slop_buckets[bkt]["openStale"] += 1
    if b_claims:
        slop_buckets[bkt]["firstClaimMins"].append(max(0.0, (b_claims[0]["createdAt"] - int(b["createdAt"])) / 60.0))

slop_summary = []
for bkt in ["Low Competition (1-4 claims)", "Moderate (5-14 claims)", "Heavy Flood (>=5 in 2h or >=15 total)", "0 Claims"]:
    d = slop_buckets[bkt]
    tot = d["bounties"] or 1
    fc = sorted(d["firstClaimMins"])
    slop_summary.append({
        "bucket": bkt,
        "bounties": d["bounties"],
        "acceptedPct": round(d["accepted"] / tot * 100, 1),
        "canceledPct": round(d["canceled"] / tot * 100, 1),
        "openStalePct": round(d["openStale"] / tot * 100, 1),
        "medianFirstClaimMins": round(fc[len(fc) // 2], 1) if fc else None,
    })

first_claim_trend = []
for m in months:
    m_bounties = [b for b in bounties_2026 if datetime.fromtimestamp(int(b["createdAt"]), tz=timezone.utc).strftime("%Y-%m") == m]
    lags = []
    for b in m_bounties:
        bc = sorted(claims_by_bounty.get(f"{b.get('chainId')}:{b.get('id')}", []), key=lambda x: x["createdAt"])
        if bc:
            lags.append(max(0.0, (bc[0]["createdAt"] - int(b["createdAt"])) / 60.0))
    lags.sort()
    first_claim_trend.append({"month": m, "bountiesWithClaims": len(lags), "medianFirstClaimMins": round(lags[len(lags) // 2], 1) if lags else None})

# Quadrant Summary + Fair-Share Expected Win Rate
quadrant_summary = []
for q in ["Organic Human", "Human + AI Tools", "Silent / Programmatic Bot", "Autonomous AI Agent"]:
    q_claims = [x for x in enriched_claims if x["quadrant"] == q]
    q_wallets = [ws for ws in wallet_stats.values() if ws["quadrant"] == q]
    wins = sum(1 for x in q_claims if x["isAccepted"])
    eth = sum(x["ethWon"] for x in q_claims)
    settled_q = [x for x in q_claims if x["fairShareProb"] is not None]
    fair_wr = round(sum(x["fairShareProb"] for x in settled_q) / len(settled_q) * 100, 2) if settled_q else 0.0
    settled_actual_wr = round(sum(1 for x in settled_q if x["isAccepted"]) / len(settled_q) * 100, 2) if settled_q else 0.0
    quadrant_summary.append({
        "quadrant": q,
        "wallets": len(q_wallets),
        "claims": len(q_claims),
        "decClaims": sum(1 for x in q_claims if x["month"] == "2026-12"),
        "wins": wins,
        "winRatePct": round(wins / len(q_claims) * 100, 2) if q_claims else 0.0,
        "settledActualWinPct": settled_actual_wr,
        "fairShareWinPct": fair_wr,
        "ethWon": round(eth, 4),
    })

gh_vel_counts = Counter(r["bucket"] for r in gh_velocity_records)
gh_vel_dec = Counter(r["bucket"] for r in gh_velocity_records if r["month"] == "2026-12")
gh_velocity_summary = [
    {"bucket": k, "all2026": gh_vel_counts[k], "dec2026": gh_vel_dec[k]}
    for k in ["Pre-existing Repo (<0m)", "Hyper-fast (0-30m)", "Fast (30m-3h)", "Iterative (>3h)", "Dead / 404 / Private"]
]

scatter_wallets = [ws for ws in wallet_stats.values() if ws["claims2026"] >= 2 or ws["claimsDec"] >= 1]
all_wallets_sorted = sorted(wallet_stats.values(), key=lambda x: (x["claimsDec"], x["claims2026"]), reverse=True)

with open("data/monthly_summary.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(lenses["all"][0].keys()))
    writer.writeheader()
    writer.writerows(lenses["all"])

with open("data/wallet_quadrants.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(all_wallets_sorted[0].keys()))
    writer.writeheader()
    writer.writerows(all_wallets_sorted)

nov_row = next(r for r in lenses["all"] if r["month"] == "2026-11")
dec_row = next(r for r in lenses["all"] if r["month"] == "2026-12")
eoa_count = sum(1 for v in wallet_onchain.values() if not v.get("is_contract_on_base"))
tv_eoa_count = sum(1 for ws in wallet_stats.values() if (not ws["isSmartWallet"]) and ws["tunnelVision"] is not None and ws["tunnelVision"] >= 0.70 and ws["poidhTxBase"] >= 3)

dashboard = {
    "meta": {
        "fetchedAtUtc": snapshot_meta.get("fetched_at_utc"),
        "totalBounties2026": len(bounties_2026),
        "totalClaims2026": len(enriched_claims),
        "uniqueWallets2026": len(wallet_stats),
        "rpcCoverageWallets": len(wallet_onchain),
        "eoaWalletsBase": eoa_count,
        "smartWalletsBase": len(wallet_onchain) - eoa_count,
        "uriReadable2026": sum(1 for x in enriched_claims if x["readable"]),
        "githubReposChecked": len(gh_repos),
    },
    "headlines": {
        "novKeywordPct": nov_row["keywordPct"],
        "decKeywordPct": dec_row["keywordPct"],
        "novBypassPct": nov_row["uploaderBypassPct"],
        "decBypassPct": dec_row["uploaderBypassPct"],
        "decAutoPlusBotPct": round(dec_row["qAutonomousPct"] + dec_row["qBotPct"], 1),
        "decHumanAiPct": dec_row["qHumanAiPct"],
        "decOrganicPct": dec_row["qOrganicPct"],
        "tunnelVisionEoaWallets": tv_eoa_count,
        "eoaWalletsBase": eoa_count,
        "smartWalletsBase": len(wallet_onchain) - eoa_count,
        "reusedImageClaimsDec": sum(1 for x in enriched_claims if x["month"] == "2026-12" and x["imgReuse"]),
    },
    "dailyRates": daily_rates,
    "negValidation": neg_validation,
    "lenses": lenses,
    "quadrantSummary": quadrant_summary,
    "displacement": displacement,
    "slopSummary": slop_summary,
    "firstClaimTrend": first_claim_trend,
    "noAiAudit": no_ai_audit,
    "githubVelocity": gh_velocity_summary,
    "scatterWallets": scatter_wallets,
    "allWallets": all_wallets_sorted,
}

with open("data/dashboard.json", "w", encoding="utf-8") as f:
    json.dump(dashboard, f)

print("=== UPDATED ANALYSIS COMPLETE ===")
print("Headlines:", json.dumps(dashboard["headlines"], indent=2))
print("Daily Rates:", daily_rates)
print("2026 IRL Negative Validation:", neg_validation)
print("Quadrant Summary (incl. Fair-Share):")
for q in quadrant_summary:
    print(" ", q)
print("No-AI Audit:", no_ai_audit)
