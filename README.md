# poidh 2026 AI Agent Census (December Update)

Reproducible open-source analysis for poidh Bounty #1619 (https://poidh.xyz/base/bounty/1619).

## Key Findings
- 61.4% Autonomous + Bot Share in Dec, yet Humans+AI win 1.7x more often (7.61% vs 4.52% win rate) and Organic Humans win 9.36%.
- 22 of 25 hyper-fast GitHub repos (<30m after bounty release) happened in December (88%), plus 101 dead/404/private repo links in 2026.
- 100% Base RPC Wallet Coverage (1,503/1,503): 523 smart-contract/AA wallets and 110 Tunnel-Vision burner wallets (>=70% poidh-only txs).
- Slop Tax nuance: Heavy-flood bounties keep an 89.1% acceptance rate, but median first-claim time dropped to 43.2 mins and open/stale rate doubled (4.7% -> 9.4%).

## Reproduce (Python Stdlib Only)
    python fetch_poidh.py
    python resume_txs.py
    python step3a_rpc_prep.py
    python step3b_uris_github.py
    python analyze.py
