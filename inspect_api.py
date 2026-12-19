import json
import urllib.request

URLS = [
    "https://indexer.poidh.xyz/openapi/doc",
    "https://indexer.poidh.xyz/swagger-json",
    "https://indexer.poidh.xyz/api/v1/openapi.json",
    "https://indexer.poidh.xyz/swagger/json",
]

headers = {"User-Agent": "poidh-research-termux/1.0", "Accept": "application/json"}

for url in URLS:
    print(f"Checking: {url}")
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            data = json.loads(raw)
            paths = data.get("paths", {})
            if paths:
                print(f"SUCCESS from {url}! Found {len(paths)} endpoints:\n")
                for path, methods in paths.items():
                    for method, meta in methods.items():
                        params = [p.get("name") for p in meta.get("parameters", [])]
                        print(f"  {method.upper():6} {path}  params={params}")
                break
            else:
                print("  JSON valid, tapi tidak ada key 'paths'. Keys:", list(data.keys())[:10])
    except Exception as e:
        print(f"  Skip ({e})")
