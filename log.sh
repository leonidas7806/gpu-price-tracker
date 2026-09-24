#!/usr/bin/env bash
#
# Ajoute une entrée au journal des interventions (CHANGELOG.md).
#
# Le but : ne jamais avoir à ouvrir le fichier à la main.
# Si c'est pénible, tu ne le feras pas — donc c'est une seule commande.
#
# Usage :
#   ./log.sh scraper "ajout provider Lambda Labs"
#   ./log.sh config  "cron Vast B200 12:22 -> 11:45 UTC"
#
# Note : le bloc ``` du CHANGELOG est volontairement laissé ouvert en fin de
# fichier, pour que l'ajout soit un simple append sans jamais rouvrir le
# fichier en écriture. C'est ce qui garantit qu'une entrée passée ne peut pas
# être écrasée par accident.

set -euo pipefail

# Le journal vit à côté de ce script, quel que soit le dossier courant.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
JOURNAL="$SCRIPT_DIR/CHANGELOG.md"

# Catégories autorisées — volontairement fermé, sinon le journal devient
# un fourre-tout illisible dans six mois.
CATEGORIES=("scraper" "config" "schema" "incident" "anomalie")

usage() {
    echo "Usage : $(basename "$0") <categorie> \"<description>\""
    echo "Catégories : ${CATEGORIES[*]}"
    exit 1
}

# --- Validation des arguments ---

[[ $# -eq 2 ]] || usage

CATEGORIE="$1"
DESCRIPTION="$2"

if [[ ! " ${CATEGORIES[*]} " == *" ${CATEGORIE} "* ]]; then
    echo "Catégorie inconnue : $CATEGORIE"
    usage
fi

[[ -f "$JOURNAL" ]] || { echo "Journal introuvable : $JOURNAL"; exit 1; }

# --- Écriture ---

# Padding de la catégorie pour garder les colonnes alignées à la lecture.
LIGNE="$(date +%Y-%m-%d) | $(printf '%-8s' "$CATEGORIE") | $DESCRIPTION"

# Append pur : le fichier n'est jamais ouvert en écriture, uniquement en ajout.
echo "$LIGNE" >> "$JOURNAL"

echo "Ajouté : $LIGNE"
