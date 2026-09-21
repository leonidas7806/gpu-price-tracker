"""
collect_vast_b200.py — v0
Récupère les offres B200 on-demand disponibles sur Vast.ai et les ajoute à data/vast_b200.csv.
Une ligne = une offre (une machine louable) à l'instant T. Mêmes colonnes que vast_h100_v2.csv.
Indépendant de collect_vast.py (H100).

Deux cas distincts :
- l'API répond correctement avec 0 offre -> une ligne vide est écrite (le trou reste visible), run vert
- l'API échoue (timeout, HTTP 4xx/5xx, JSON invalide, réponse sans "offers") -> rien n'est écrit, run rouge
"""

import os                                  # lire la clé API depuis les variables d'environnement
from datetime import datetime, timezone    # horodatage UTC
import requests                            # appel HTTP à l'API Vast.ai
import pandas as pd                        # mise en tableau + écriture CSV

# --- 1. Config -------------------------------------------------------------
API_URL = "https://console.vast.ai/api/v0/bundles"   # endpoint "search offers"
API_KEY = os.environ["VAST_API_KEY"]                  # secret GitHub Actions, jamais dans le code
CSV_PATH = "data/vast_b200.csv"                       # historique B200, séparé du H100
GPU_NAME = "B200"                                     # nom exact côté Vast (vérifié en test)

# Même filtre que le H100 : on-demand, louable, pas déjà occupé
PAYLOAD = {
    "limit": 500,
    "type": "on-demand",
    "gpu_name": {"eq": GPU_NAME},
    "rentable": {"eq": True},
    "rented": {"eq": False},
}

COLUMNS = [                                           # identiques à vast_h100_v2.csv
    "timestamp_utc", "platform", "offer_id", "machine_id", "host_id", "verified",
    "gpu_name", "num_gpus", "dph_total", "dph_per_gpu", "geolocation", "reliability",
]

# --- 2. Appel API : toute erreur fait planter le run (email d'alerte) ------
resp = requests.post(
    API_URL,
    json=PAYLOAD,
    headers={"Authorization": f"Bearer {API_KEY}"},
    timeout=30,                              # timeout -> exception -> run rouge
)
resp.raise_for_status()                      # 4xx/5xx -> run rouge
try:
    offers = resp.json()["offers"]           # JSON invalide ou clé absente -> run rouge
except (ValueError, KeyError) as e:
    raise SystemExit(f"Réponse Vast invalide : {e!r} — {resp.text[:200]}")
if not isinstance(offers, list):
    raise SystemExit(f"'offers' n'est pas une liste : {type(offers)}")

# --- 3. Mise en lignes -----------------------------------------------------
ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
rows = []
for o in offers:
    rows.append({
        "timestamp_utc": ts,
        "platform": "vast",
        "offer_id": o.get("id"),
        "machine_id": o.get("machine_id"),
        "host_id": o.get("host_id"),
        "verified": o.get("verification", o.get("verified")),   # "verified"/"unverified" ; 2e nom en secours
        "gpu_name": o.get("gpu_name"),
        "num_gpus": o.get("num_gpus"),
        "dph_total": o.get("dph_total"),
        "dph_per_gpu": (o.get("dph_total") or 0) / max(o.get("num_gpus") or 1, 1),
        "geolocation": o.get("geolocation"),
        "reliability": o.get("reliability2"),
    })

# API OK mais 0 offre : une ligne avec seulement timestamp/plateforme/GPU, le reste vide
if not rows:
    rows.append({"timestamp_utc": ts, "platform": "vast", "gpu_name": GPU_NAME})

df = pd.DataFrame(rows, columns=COLUMNS)
n_offres = len(offers)
print(f"{n_offres} offres {GPU_NAME} collectées à {ts}")

# --- 4. Écriture CSV (append, jamais d'écrasement) --------------------------
os.makedirs("data", exist_ok=True)
df.to_csv(CSV_PATH, mode="a", header=not os.path.exists(CSV_PATH), index=False)

# --- 5. Récap dans la page du run GitHub Actions ----------------------------
summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
if summary_path:
    with open(summary_path, "a") as f:
        f.write(f"## Récap B200 Vast.ai — {ts}\n\n")
        if n_offres == 0:
            f.write("- **0 offre B200** (API OK) : ligne vide écrite\n")
        else:
            machines = df.drop_duplicates("machine_id")
            prix = machines["dph_per_gpu"]
            f.write(f"- Offres : {n_offres} | Machines : {len(machines)}\n")
            f.write(f"- Prix/GPU min : {prix.min():.2f} $/h\n")
            f.write(f"- Prix/GPU médian : {prix.median():.2f} $/h\n")
            f.write(f"- Prix/GPU max : {prix.max():.2f} $/h\n")
            f.write(f"- Pays : {', '.join(sorted(machines['geolocation'].dropna().unique()))}\n")
