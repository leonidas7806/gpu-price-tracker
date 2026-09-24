# gpu-price-tracker

Collecte automatique des prix de location GPU (H100 et B200), plateforme par plateforme, autour du lancement des futures compute du CME (prévu le 5 octobre 2026, sous-jacents : indices Silicon Data H100 et B200).

## Objectif
- Construire un historique propriétaire des prix réels, offre par offre.
- En janvier 2027 : comparer ces prix à l'indice Silicon Data (SDH100RT), avant et après le lancement CME, pour mesurer ce que l'indice lisse.
- Projet de portfolio pour entretiens en finance de marché, pas une source de revenus.
- D'ici là : 0 h/semaine, pas de dashboard ni d'analyse approfondie.

## Règle n°1 : ne jamais couper la collecte
- Ne jamais modifier les scripts ou workflows H100 sans accord explicite de Léo.
- Ne jamais commit, push ou lancer un workflow sans accord explicite. Toujours montrer le diff avant.
- Un commit par sujet (H100 et B200 séparés), pour pouvoir annuler l'un sans l'autre.
- Toute modification d'un CSV de data/ : git pull juste avant, hors des heures de collecte.

## Sources et fichiers
| Collecte | Script | Workflow | CSV | Crons (UTC) |
|---|---|---|---|---|
| Vast H100 | collect_vast.py | collect.yml (collect-gpu-prices) | data/vast_h100_v2.csv | 03:17, 12:17, 18:43 |
| RunPod H100 | collect_runpod.py | collect_runpod.yml | data/runpod_h100.csv | 03:17, 12:17, 18:43 |
| Vast B200 | collect_vast_b200.py | collect_vast_b200.yml | data/vast_b200.csv | 03:22, 12:22, 18:48 |
| RunPod B200 | collect_runpod_b200.py | collect_runpod_b200.yml | data/runpod_b200.csv | 03:27, 12:27, 18:53 |

- data/vast_h100.csv : ancien fichier v1, figé depuis le 16/09. Ne pas utiliser.
- Secrets GitHub : VAST_API_KEY, RUNPOD_API_KEY. Jamais dans le code.
- Versions épinglées : requests==2.34.2, pandas==3.0.6.
- Lancer un workflow à la main : par son identifiant (gh workflow run <id>), le nom de fichier avec underscore n'est pas trouvé.

## Garde-fous en place
- Les 4 workflows : 3 essais de git pull --rebase + push en cas de conflit.
- Toute erreur API (HTTP, JSON, timeout) = run rouge = email.
- Vast H100 : 0 offre = ligne écrite puis run rouge.
- Vast B200 : 0 offre = ligne vide, run vert (le B200 peut vraiment manquer).
- RunPod : prix vide = ligne vide écrite, run vert. Run rouge après 2 relevés secure vides d'affilée (H100) ou 3 (B200). L'étape de commit tourne même en cas d'échec (if: !cancelled()).

## Ce qui est normal (ne pas corriger)
- GitHub lance les crons avec 3 à 5 h de retard.
- RunPod community toujours vide ; seul le prix secure compte.
- RunPod B200 secure souvent vide (rupture de stock, vérifié : vide aussi sans clé API). Stock "Low" quand il y a un prix.
- Vast B200 : 2 à 9 offres par run, venant de 3 hôtes environ.
- Vast H100 : volume variable (5 à 25 offres). Moins d'offres = plus de machines louées, c'est une donnée de marché.
- verified vide sur les lignes Vast H100 d'avant le 21/09 (colonne ajoutée ensuite).
- Même machine_id sur plusieurs lignes d'un même relevé = offres 1/2/4 GPU. Les doublons se testent sur timestamp + offer_id.

## Historique des incidents
- 16/09 15:41 → 17/09 21:44 : trou de 30 h (run GitHub sauté). Irrécupérable.
- 21/09 22:15 : run RunPod H100 perdu (ancien garde-fou trop strict), corrigé par 942abd3.
- 22/09 : en-tête de vast_h100_v2.csv corrigé (colonne verified manquante), e6905ea.

## Contrôle
- Skill : /check-collecte-gpu (dans .claude/skills/).
- pandas n'est pas installé en local : utiliser un environnement temporaire hors du repo, ou le module csv.

## Reste à faire
- Recopier chaque mois les valeurs SDH100RT depuis Silicon Data (compte gratuit : 30 jours d'historique, pas d'API).
- Janvier 2027 : note de 2 pages + 2 graphiques (prix par plateforme vs indice, avant/après CME).

## Style de code
- Python commenté ligne par ligne, en français.
- Horodatage en UTC ISO 8601.
- Écriture CSV en append uniquement, on n'écrase jamais.
