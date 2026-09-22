"""
collect_runpod_b200.py — v0
Récupère le prix affiché du B200 sur RunPod (Secure Cloud et Community Cloud)
et l'ajoute à data/runpod_b200.csv. Une ligne = un type de cloud à l'instant T.
Mêmes colonnes que runpod_h100.csv. Indépendant de collect_runpod.py (H100).

Différence avec le script H100 : pas de garde-fou "aucun prix = échec".
Aucun prix = lignes avec prix vides (le trou reste visible), run vert.
Une erreur HTTP ou GraphQL fait toujours échouer le run (email d'alerte).
"""

import os                                  # lire la clé API et les variables GitHub
from datetime import datetime, timezone    # horodatage UTC
import requests                            # appel HTTP à l'API RunPod
import pandas as pd                        # mise en tableau + écriture CSV

# --- 1. Config -------------------------------------------------------------
API_KEY = os.environ["RUNPOD_API_KEY"]
API_URL = f"https://api.runpod.io/graphql?api_key={API_KEY}"
CSV_PATH = "data/runpod_b200.csv"
GPU_ID = "NVIDIA B200"                     # id RunPod du B200 (B300 exclu)

def graphql(query):
    """Envoie une requête GraphQL et renvoie la partie 'data' (plante si erreur)."""
    r = requests.post(API_URL, json={"query": query}, timeout=30)
    r.raise_for_status()                                            # erreur HTTP -> run rouge
    try:
        body = r.json()
    except ValueError as e:                                         # JSON invalide -> run rouge
        raise SystemExit(f"Réponse RunPod invalide : {e!r} — {r.text[:200]}")
    if body.get("errors"):                                          # erreur GraphQL -> run rouge
        raise SystemExit(f"Erreur GraphQL : {body['errors']}")
    return body["data"]

# --- 2. Contrôle : l'id du B200 existe-t-il toujours ? ----------------------
all_ids = [g["id"] for g in graphql("{ gpuTypes { id } }")["gpuTypes"]]
if GPU_ID not in all_ids:                                          # RunPod a renommé le GPU
    b200 = [i for i in all_ids if "B200" in i]
    raise SystemExit(f"{GPU_ID} introuvable. Ids B200 dispo : {b200}")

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
gpu = graphql(query)["gpuTypes"][0]

# --- 4. Mise en lignes ------------------------------------------------------
ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
rows = []
for cloud in ("secure", "community"):
    p = gpu.get(cloud) or {}                                        # vide si l'offre n'existe pas
    rows.append({
        "timestamp_utc": ts,
        "platform": "runpod",
        "gpu_id": gpu["id"],
        "gpu_name": gpu.get("displayName"),
        "cloud_type": cloud,
        "price_per_gpu_h": p.get("uninterruptablePrice"),
        "stock_status": p.get("stockStatus"),
        "available_gpu_counts": str(p.get("availableGpuCounts")),
    })
df = pd.DataFrame(rows)
print(df.to_string(index=False))

# --- 5. Persistance : ce relevé secure est-il vide, et les 2 précédents l'étaient-ils aussi ? ---
# (community n'a jamais de prix par conception chez RunPod, on ne le compte pas)
# Seuil à 3 relevés vides d'affilée : le B200 peut réellement manquer de stock (contrairement
# au H100), donc on laisse plus de marge avant d'alerter.
N_ALERT = 3
secure_price = next((r["price_per_gpu_h"] for r in rows if r["cloud_type"] == "secure"), None)
current_secure_empty = pd.isna(secure_price)
prev_secure_empty = []                                        # état avant ce run (CSV pas encore écrit)
if os.path.exists(CSV_PATH):
    hist = pd.read_csv(CSV_PATH)
    prev_secure_empty = hist[hist["cloud_type"] == "secure"]["price_per_gpu_h"].tail(N_ALERT - 1).isna().tolist()

# --- 6. Écriture CSV (append) : pas de garde-fou, un trou de prix reste visible
os.makedirs("data", exist_ok=True)
df.to_csv(CSV_PATH, mode="a", header=not os.path.exists(CSV_PATH), index=False)

# --- 7. Récap dans la page du run ------------------------------------------
summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
if summary_path:
    with open(summary_path, "a") as f:
        f.write(f"## Récap B200 RunPod — {ts}\n\n")
        for r in rows:
            f.write(f"- {r['cloud_type']} : {r['price_per_gpu_h']} $/h | stock {r['stock_status']}\n")
        if current_secure_empty:
            f.write("- **Aucun prix secure B200** (API OK) : ligne vide écrite\n")

# --- 8. Garde-fou : N_ALERT relevés secure vides d'affilée (celui-ci + les précédents) = échec (email) ---
# La ligne ci-dessus est déjà écrite/committée : seule l'alerte est déclenchée après coup.
if current_secure_empty and len(prev_secure_empty) == N_ALERT - 1 and all(prev_secure_empty):
    raise SystemExit(f"{N_ALERT} relevés B200 secure vides d'affilée : possible bug RunPod, vérifier")
