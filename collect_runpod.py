"""
collect_runpod.py — v0
Récupère le prix affiché du H100 80GB SXM sur RunPod (Secure Cloud et Community Cloud)
et l'ajoute à data/runpod_h100.csv. Une ligne = un type de cloud à l'instant T.
Lancé par .github/workflows/collect_runpod.yml. Indépendant de collect_vast.py.
"""

import os                                  # lire la clé API et les variables GitHub
from datetime import datetime, timezone    # horodatage UTC
import requests                            # appel HTTP à l'API RunPod
import pandas as pd                        # mise en tableau + écriture CSV

# --- 1. Config -------------------------------------------------------------
API_KEY = os.environ["RUNPOD_API_KEY"]                      # secret GitHub, jamais dans le code
API_URL = f"https://api.runpod.io/graphql?api_key={API_KEY}"  # RunPod passe la clé en paramètre d'URL
CSV_PATH = "data/runpod_h100.csv"                           # historique séparé de Vast
GPU_ID = "NVIDIA H100 80GB HBM3"                            # id RunPod du H100 SXM (PCIe et NVL exclus)

def graphql(query):
    """Envoie une requête GraphQL et renvoie la partie 'data' (plante si erreur)."""
    r = requests.post(API_URL, json={"query": query}, timeout=30)   # timeout : ne pas bloquer le job
    r.raise_for_status()                                            # erreur HTTP -> run rouge
    body = r.json()                                                 # réponse JSON
    if body.get("errors"):                                          # erreur GraphQL (champ inconnu, clé invalide...)
        raise SystemExit(f"Erreur GraphQL : {body['errors']}")      # run rouge + email
    return body["data"]                                             # données utiles

# --- 2. Contrôle : l'id du H100 SXM existe-t-il toujours ? -----------------
all_ids = [g["id"] for g in graphql("{ gpuTypes { id } }")["gpuTypes"]]   # liste de tous les GPU RunPod
if GPU_ID not in all_ids:                                                  # RunPod a renommé le GPU
    h100 = [i for i in all_ids if "H100" in i]                             # candidats pour corriger
    raise SystemExit(f"{GPU_ID} introuvable. Ids H100 dispo : {h100}")     # run rouge avec la piste

# --- 3. Prix Secure et Community en une seule requête ----------------------
query = f"""
{{
  gpuTypes(input: {{ id: "{GPU_ID}" }}) {{
    id
    displayName
    secure: lowestPrice(input: {{ gpuCount: 1, secureCloud: true }}) {{
      uninterruptablePrice
      stockStatus
      availableGpuCounts
    }}
    community: lowestPrice(input: {{ gpuCount: 1, secureCloud: false }}) {{
      uninterruptablePrice
      stockStatus
      availableGpuCounts
    }}
  }}
}}
"""
gpu = graphql(query)["gpuTypes"][0]        # un seul GPU demandé

# --- 4. Mise en lignes ------------------------------------------------------
ts = datetime.now(timezone.utc).isoformat(timespec="seconds")   # même format que le CSV Vast
rows = []
for cloud in ("secure", "community"):                           # les deux offres RunPod
    p = gpu.get(cloud) or {}                                    # vide si l'offre n'existe pas
    rows.append({
        "timestamp_utc": ts,                                    # date de collecte
        "platform": "runpod",                                   # pour fusionner avec Vast plus tard
        "gpu_id": gpu["id"],                                    # id technique RunPod
        "gpu_name": gpu.get("displayName"),                     # nom affiché
        "cloud_type": cloud,                                    # secure (datacenter) / community (hôtes tiers)
        "price_per_gpu_h": p.get("uninterruptablePrice"),       # prix on-demand $/h/GPU
        "stock_status": p.get("stockStatus"),                   # High / Medium / Low / None
        "available_gpu_counts": str(p.get("availableGpuCounts")),  # tailles louables (ex. [1, 2, 4, 8])
    })
df = pd.DataFrame(rows)
print(df.to_string(index=False))           # visible dans les logs du run

# --- 5. Garde-fou : aucun prix = échec (déclenche l'email) -----------------
if df["price_per_gpu_h"].isna().all():
    raise SystemExit("Aucun prix RunPod récupéré")

# --- 6. Écriture CSV (append, en-tête au premier run seulement) ------------
os.makedirs("data", exist_ok=True)
df.to_csv(CSV_PATH, mode="a", header=not os.path.exists(CSV_PATH), index=False)

# --- 7. Récap dans la page du run ------------------------------------------
summary_path = os.environ.get("GITHUB_STEP_SUMMARY")    # absent en local
if summary_path:
    with open(summary_path, "a") as f:
        f.write(f"## Récap H100 RunPod — {ts}\n\n")
        for r in rows:
            f.write(f"- {r['cloud_type']} : {r['price_per_gpu_h']} $/h | stock {r['stock_status']}\n")
