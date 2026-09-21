"""
collect_vast.py — v0
Récupère les offres H100 on-demand disponibles sur Vast.ai et les ajoute à un CSV.
Une ligne = une offre (une machine louable) à l'instant T.
Lancé une fois par jour par GitHub Actions.
"""

import os                      # lire la clé API depuis les variables d'environnement
from datetime import datetime, timezone   # horodatage UTC (pas d'heure locale, pas de DST)
import requests                # appel HTTP à l'API Vast.ai
import pandas as pd            # mise en tableau + écriture CSV

# --- 1. Config -------------------------------------------------------------
API_URL = "https://console.vast.ai/api/v0/bundles"   # endpoint "search offers"
API_KEY = os.environ["VAST_API_KEY"]                  # secret GitHub Actions, jamais dans le code
CSV_PATH = "data/vast_h100_v2.csv"                    # v2 : ajoute machine_id/host_id ; l'ancien CSV reste en archive

# Filtre : H100 80GB (SXM), on-demand uniquement, machines vérifiées et louables
PAYLOAD = {
    "limit": 500,                            # assez pour couvrir toutes les H100 disponibles
    "type": "on-demand",                     # pas d'interruptible (le périmètre l'exclut)
    "gpu_name": {"eq": "H100 SXM"},          # nom exact côté Vast — à vérifier au 1er run
    "rentable": {"eq": True},                # effectivement louables
    "rented": {"eq": False},                 # pas déjà occupées
}

# --- 2. Appel API ----------------------------------------------------------
resp = requests.post(
    API_URL,
    json=PAYLOAD,
    headers={"Authorization": f"Bearer {API_KEY}"},
    timeout=30,                              # ne pas bloquer le job si l'API rame
)
resp.raise_for_status()                      # plante le job si code HTTP != 2xx (visible dans Actions)
offers = resp.json()["offers"]               # liste de dicts, un par offre

# --- 3. Sélection des colonnes utiles --------------------------------------
ts = datetime.now(timezone.utc).isoformat(timespec="seconds")   # ex : 2026-09-16T14:00:00+00:00
rows = []
for o in offers:
    rows.append({
        "timestamp_utc": ts,                          # date de collecte
        "platform": "vast",                           # utile quand on ajoutera RunPod/Lambda
        "offer_id": o.get("id"),                      # identifiant de l'offre
        "machine_id": o.get("machine_id"),            # identifiant de la machine physique (dédoublonnage)
        "host_id": o.get("host_id"),                  # identifiant du loueur (qui fixe le prix)
               "verified": o.get("verification", o.get("verified")),   # statut Vast ("verified"/"unverified") ; 2e nom en secours               # True si l'hôte est certifié Vast (filtre à l'analyse)
        "gpu_name": o.get("gpu_name"),                # contrôle : doit être une H100
        "num_gpus": o.get("num_gpus"),                # nb de GPU dans la machine
        "dph_total": o.get("dph_total"),              # $/heure pour toute la machine
        "dph_per_gpu": (o.get("dph_total") or 0) / max(o.get("num_gpus") or 1, 1),  # $/h/GPU — la série cible
        "geolocation": o.get("geolocation"),          # pays/région (filtre "une seule région" plus tard)
        "reliability": o.get("reliability2"),         # score de fiabilité de l'hôte
    })

df = pd.DataFrame(rows)                        # tableau pandas
print(f"{len(df)} offres H100 collectées à {ts}")   # log lisible dans GitHub Actions

# --- 4. Écriture CSV (append) ----------------------------------------------
os.makedirs("data", exist_ok=True)             # crée le dossier au 1er run
first_run = not os.path.exists(CSV_PATH)       # en-tête seulement si le fichier n'existe pas
df.to_csv(CSV_PATH, mode="a", header=first_run, index=False)   # on ajoute, on n'écrase jamais
# --- 5. Garde-fou : 0 offre = échec (déclenche l'email d'alerte) -----------
if df.empty:                                             # aucune offre renvoyée par l'API
    raise SystemExit("0 offre H100 : filtre ou API à vérifier")   # le run passe en rouge

# --- 6. Récap dans la page du run GitHub Actions ---------------------------
summary_path = os.environ.get("GITHUB_STEP_SUMMARY")     # fichier fourni par GitHub (absent en local)
if summary_path:                                         # on n'écrit le récap que sur GitHub
    machines = df.drop_duplicates("machine_id")          # 1 ligne par machine physique
    prix = machines["dph_per_gpu"]                       # prix $/h par GPU, dédoublonnés
    with open(summary_path, "a") as f:                   # "a" = ajout au résumé du run
        f.write(f"## Récap H100 Vast.ai — {ts}\n\n")                         # titre
        f.write(f"- Offres : {len(df)} | Machines : {len(machines)}\n")      # volume
        f.write(f"- Prix/GPU min : {prix.min():.2f} $/h\n")                  # moins cher
        f.write(f"- Prix/GPU médian : {prix.median():.2f} $/h\n")            # milieu du marché
        f.write(f"- Prix/GPU max : {prix.max():.2f} $/h\n")                  # plus cher
        f.write(f"- Dispersion max/min : x{prix.max() / prix.min():.2f}\n")  # ce que l'indice efface
        f.write(f"- Pays : {', '.join(sorted(machines['geolocation'].dropna().unique()))}\n")  # couverture
