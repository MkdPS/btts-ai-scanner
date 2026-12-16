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
- Le tableau de bord contient un formulaire de saisie manuelle des cotes Live BTTS et un historique des captures.
- L'API `POST /api/scan/performance/live-odds` accepte les captures `live_entry` et `pre_validation_goal`.
- Les captures sont associées à une sélection BTTS existante et ajoutées au journal d'audit.
- L'écriture persistante nécessite le secret Render `SCANNER_RESULTS_GITHUB_TOKEN`, avec accès Contents en lecture/écriture au dépôt. Ce secret ne doit jamais être commité.
- Il n'existe pas encore de flux bookmaker de cotes live connecté et autorisé. Le suivi actuel est donc une saisie manuelle horodatée, pas une collecte automatique.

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

### Priorité 5 — Étudier une automatisation autorisée
- Auditer les fournisseurs gratuits ou leurs offres d'essai pour vérifier la disponibilité réelle des cotes BTTS en direct, la couverture des bookmakers, la fréquence des mises à jour et les droits d'utilisation.
- N'intégrer un fournisseur qu'après validation de sa documentation, de son quota et de ses conditions.
- Ne pas scraper les sites de bookmakers ni utiliser des endpoints privés/non documentés.
- Tant qu'aucun flux autorisé n'est disponible, conserver la saisie manuelle comme source clairement identifiée.

## Critères d'acceptation

- Une capture est liée à une sélection BTTS déjà enregistrée.
- Les prix d'entrée et les prix pré-but restent distincts.
- Chaque capture possède un horodatage et une source.
- Les erreurs d'enregistrement sont visibles et ne sont pas présentées comme des succès.
- Le ROI utilise uniquement les cotes d'entrée réellement saisies et les résultats confirmés.
- Les observations manquantes ne sont jamais transformées en zéro.
