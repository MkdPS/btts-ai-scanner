# Feuille de route — suivi des cotes Live BTTS

Dernière mise à jour : 16 décembre 2026.

## Objectif

Mesurer la performance réelle des sélections BTTS en tenant compte du prix réellement disponible au moment de la prise de pari, puis étudier séparément l'évolution de la cote jusqu'au but qui valide BTTS.

Le suivi des cotes ne modifie jamais le seuil de sélection du scanner : seules les sélections déjà validées à **75/100 minimum** sont suivies. La qualité prime sur la quantité.

## Deux séries de prix à ne jamais confondre

1. **Entrée Live (exécutable)** : cote décimale observée et saisie au moment où le pari aurait réellement été pris. C'est cette cote qui sert au calcul du rendement simulé, sous réserve d'une saisie horodatée et d'une règle de mise constante.
2. **Avant le but validant (rétrospectif)** : dernière cote observée juste avant l'événement qui fait passer le score à BTTS. Elle sert à analyser la variation du prix, jamais à remplacer la cote d'entrée ni à calculer un ROI comme si le pari avait été pris à ce moment.

Chaque observation conserve le match, le bookmaker, la minute, le score, l'horodatage, le type de capture et la source. Une cote absente reste absente : aucune cote ne sera reconstruite ou inventée.

## État actuel du dépôt

- Le registre de performance persistant est publié sur la branche `scanner-results` dans `performance.json`.
- Le collecteur automatique `scripts/capture_live_odds.py` interroge l'API-Football `/odds/live` et ne retient que le marché BTTS « Yes » pour les sélections BTTS déjà enregistrées avec un score ≥75.
- Le workflow `.github/workflows/live-odds.yml` est planifié toutes les 20 minutes et écrit les snapshots dans `performance.json` sur `scanner-results`.
- Le premier snapshot disponible devient la cote d'entrée de référence pour le calcul de rendement; les snapshots suivants documentent l'évolution du prix.
- Lorsque le flux détecte pour la première fois un score où les deux équipes ont marqué, le dernier snapshot précédent est copié sous `pre_validation_goal`, avec une mention explicite qu'il s'agit du dernier relevé disponible et non d'une cotation à la seconde précédant le but.
- La saisie manuelle reste disponible comme solution de secours, clairement séparée des données automatiques.
- L'activation nécessite le secret GitHub Actions `API_FOOTBALL_KEY` (clé API-Football), à ajouter dans Settings → Secrets and variables → Actions. La clé ne doit jamais être committée.
- Le forfait gratuit API-Football annonce 100 requêtes/jour; une fréquence de 20 minutes représente environ 72 requêtes/jour, hors déclenchements manuels et découverte initiale du marché. La fréquence et la couverture réelle restent limitées par le forfait et les marchés effectivement renvoyés par le fournisseur.
- Le collecteur ne peut pas garantir la disponibilité d'un marché BTTS pour chaque bookmaker, championnat ou rencontre. Aucune cote absente n'est inventée.

## Feuille de route priorisée

### Priorité 1 — Fiabiliser la collecte et l'historique
- Conserver les deux types de capture séparément.
- Contrôler les valeurs, le score, la minute, le bookmaker et l'horodatage.
- Préserver les observations dans le registre durable et le journal d'audit.
- Ajouter des contrôles de doublons et de conflits d'écriture.
- Vérifier que les cotes d'entrée seules alimentent le rendement simulé.

### Priorité 2 — Mesurer l'évolution de la cote
Pour chaque sélection BTTS, calculer uniquement à partir des observations réellement enregistrées :
- cote d'entrée Live ;
- dernière cote observée avant le but validant ;
- variation absolue et variation en pourcentage ;
- bookmaker et délai entre les deux observations ;
- nombre de captures et couverture des données.

Ne pas comparer des bookmakers différents comme s'il s'agissait d'une même série sans l'indiquer.

### Priorité 3 — Tableau de bord
Créer une vue dédiée « Cotes Live » avec :
- historique chronologique par match ;
- comparaison entrée / dernière cote avant validation ;
- filtres par bookmaker, période et stratégie ;
- nombre de sélections avec cotes complètes ;
- indicateur explicite « données insuffisantes » lorsque les observations manquent.

### Priorité 4 — Évaluation sur six semaines
Conserver chaque sélection, gagnée ou perdue, et analyser :
- taux de réussite BTTS ;
- cote moyenne réellement prise ;
- rendement simulé avec une règle de mise fixe ;
- résultats par tranche de cote ;
- évolution entrée → pré-validation ;
- nombre de cas documentés et taux de couverture.

Aucune conclusion de rentabilité avant un échantillon suffisant. Les cotes pré-but rétrospectives ne doivent jamais être utilisées pour simuler un prix d'entrée.

### Priorité 5 — Automatisation autorisée (intégration initiale réalisée)
- API-Football est intégrée via son endpoint documenté `/odds/live`; la documentation indique une mise à jour de l'endpoint de quelques secondes à une minute selon la charge.
- Le forfait gratuit annonce 100 requêtes/jour et inclut les cotes In-play; notre cadence prudente est de 20 minutes (~72 appels/jour).
- La collecte doit être activée par le secret GitHub Actions `API_FOOTBALL_KEY`.
- Ne pas scraper les sites de bookmakers ni utiliser des endpoints privés/non documentés.
- Étape suivante après activation : mesurer la couverture réelle des championnats et la disponibilité du marché BTTS, puis ajuster la cadence seulement si le quota le permet.

## Critères d'acceptation

- Une capture est liée à une sélection BTTS déjà enregistrée.
- Les prix d'entrée et les prix pré-but restent distincts.
- Chaque capture possède un horodatage et une source.
- Les erreurs d'enregistrement sont visibles et ne sont pas présentées comme des succès.
- Le ROI utilise uniquement les cotes d'entrée réellement saisies et les résultats confirmés.
- Les observations manquantes ne sont jamais transformées en zéro.

## Limite importante de la collecte automatique

La fréquence de 20 minutes est une contrainte volontaire du forfait gratuit, pas du temps réel bookmaker. Un snapshot est un prix fourni par l'API au moment de la requête; il ne garantit pas que le prix soit encore accepté au guichet du bookmaker. Le dernier snapshot avant validation est donc un proxy horodaté, jamais une cote exacte « juste avant le but ». Pour une cadence proche du direct, un forfait avec quota supérieur ou un autre fournisseur autorisé sera nécessaire.
