# Journal des interventions — gpu-price-tracker

Ce fichier ne contient **pas** les prix collectés (ils sont dans `data/*.csv`).
Il contient uniquement les **modifications faites sur l'outil lui-même**.

But : quand un chiffre surprend, savoir si ça vient du marché ou de moi.

## Règles

1. Une ligne par intervention, ajoutée en bas, **jamais supprimée ni réécrite**
2. **Une seule modification structurante par cycle** — sinon impossible d'attribuer
   un changement observé dans les données à sa cause
3. Format : `DATE | CATÉGORIE | description`
4. Ajouter via `./log.sh <categorie> "<description>"`, pas à la main

## Catégories

| Catégorie  | Quand l'utiliser                                              |
|------------|---------------------------------------------------------------|
| `scraper`  | Ajout/retrait de provider ou de GPU, parsing, colonnes CSV     |
| `config`   | Cron, filtres, garde-fous, seuils de run vide                  |
| `schema`   | Changement de structure d'un CSV ou d'un fichier de données    |
| `incident` | Run échoué, quota, API indisponible, données manquantes        |
| `anomalie` | Chiffre bizarre observé + conclusion (marché ou bug)           |

## Journal

```
2026-09-24 | config   | état initial : Vast+RunPod H100 (cron 12:17/18:43 UTC), Vast B200 (12:22/18:48), RunPod B200 (12:27/18:53) ; garde-fous 2 relevés vides H100 / 3 B200
2026-09-24 | config   | création du journal des interventions
2026-09-24 | config   | cron Vast B200 12:22 -> 11:45 UTC
2026-09-24 | anomalie | les 2 lignes precedentes : ligne cron B200 = test d'installation, aucune modif reelle ; le cron est reste 12:22/18:48/03:22 UTC
