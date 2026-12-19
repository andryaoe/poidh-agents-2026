# poidh 2026 AI Agent Census (December Update)

Reproducible open-source analysis for poidh Bounty #1619 (https://poidh.xyz/base/bounty/1619).

## Key Findings
- Stealth Shift & Daily Acceleration: Total claims rose +59% from 29.9/day (Nov) to 47.6/day (Dec 1-19), uploader bypasses jumped from 13.5/day to 21.4/day (54.6% of readable Dec URIs), while strict AI keywords fell from 18.4% to 7.7%.
- Humans+AI Beat Fair-Share, Agents Lose: On settled bounties, Humans+AI Tools achieved a 9.20% win rate vs 7.84% fair-share baseline (+1.36 pp, 4.41 ETH), Organic Humans achieved 10.32% vs 10.12% (9.12 ETH), while Autonomous AI Agents underperformed at 6.78% vs 8.43% (-1.65 pp, 0.66 ETH).
- Hyper-Fast GitHub Explosion: 22 of 25 repos created within 30 minutes of bounty release in 2026 occurred in December (88%), alongside 101 dead/404/private repo links.
- EOA Tunnel-Vision (100% Base RPC Coverage, 1,503/1,503): Excluding 523 Smart/AA wallets (since poidh's built-in human wallet uses AA), 63 of 980 verified EOAs spend >=70% of their lifetime Base nonces exclusively on poidh.
- Negative-Set & No-AI Audits: 7.91% upper-bound false-flag rate on 2,895 Physical/IRL photo tasks; 4.9% (35/717) silent Auto/Bot intrusion across 68 "no AI" bounties.

## Reproduce (Python Stdlib Only)
    python fetch_poidh.py
    python resume_txs.py
    python step3a_rpc_prep.py
    python step3b_uris_github.py
    python analyze.py
