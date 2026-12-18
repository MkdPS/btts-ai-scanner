# Audit data et plan de validation — décembre 2026

## Décisions non négociables

- Seuil des trois méthodes principales : 75/100 minimum.
- Aucun changement de coefficients pendant la phase de mesure.
- BTTS reste exprimé en pourcentage issu du modèle; les notes First Half Goal et Late Goal restent des points sur 100, pas des probabilités.
- Les données absentes ou non vérifiées restent absentes.
- Les matchs sélectionnés et rejetés doivent tous deux être conservés pour éviter le biais de sélection.

## État confirmé dans le dépôt

### BTTS
- Moteur Poisson simplifié avec statistiques de buts domicile/extérieur; xG exclu.
- Seuils minimaux d'historique et de lieu documentés.
- Backtest walk-forward chronologique disponible.
- Rapport de calibration et Brier Score prévus par le script de backtest.
- Limite : la calibration historique ne remplace pas la validation prospective; les cotes d'entrée historiques restent nécessaires avant tout ROI.

### But en première mi-temps
- Moteur pré-match et backtest walk-forward disponibles.
- Calcul bloqué si l'historique des événements du championnat n'est pas complet.
- Limite : accumuler un échantillon prospectif plus important, en séparant résultats par ligue, période et tranche de score.

### Late Goal
- Moteur strictement live à partir de la 75e minute.
- Le backtest pré-match exclut explicitement cette méthode, à juste titre.
- Constat d'audit : les scans conservaient le dernier état global, mais ne constituaient pas un historique longitudinal dédié de toutes les évaluations Late Goal.
- Première correction : chaque scan archive désormais les observations Late Goal sélectionnées ET rejetées, avec l'horodatage, la minute, le score IA, la version du modèle, les entrées, la qualité des données et les équipes.
- Les champs de résultat final sont initialisés à null et ne sont jamais déduits d'un simple snapshot. Un résolveur de résultats vérifiés reste à construire.

## Archive prospective Late Goal

Le workflow global met à jour `scanner-results/live_goal_predictions.json` à chaque scan.

Identifiant idempotent : horodatage du scan + identifiant du match + version du modèle.

Compteurs conservés :
- snapshots total;
- snapshots sélectionnés;
- snapshots rejetés;
- résultats encore en attente.

Les snapshots répétés d'un même match à des scans différents sont intentionnels : ils représentent des observations distinctes du match en direct. La répétition du même scan est dédupliquée.

## Prochaines tâches

1. Vérifier en production que l'archive reçoit des snapshots lors de vrais matchs à partir de la 75e minute.
2. Ajouter un résolveur qui rapproche les identifiants de match des scores finaux du fournisseur et valide le résultat du marché « au moins un but après 75 minutes ».
3. Vérifier les minutes de but et les scores finaux avant de marquer un résultat comme vérifié.
4. Ajouter une page de tableau de bord Late Goal : snapshots, sélection/rejet, résultats confirmés, taux de couverture et intervalle de confiance.
5. Contrôler le taux de réussite et la stabilité par ligue, tranche de minute et version de modèle.
6. Pour BTTS et First Half Goal, suivre le même protocole prospectif et publier les intervalles de confiance; ne pas recalibrer sur les données qui servent à l'évaluation finale.
7. Réactiver les cotes automatiques uniquement après résolution du statut du compte fournisseur ou validation d'une autre source gratuite et autorisée.

## Critères d'acceptation avant toute conclusion

- Aucun résultat non vérifié n'entre dans les taux de réussite.
- Les sélections rejetées restent dans le dénominateur uniquement si la méthode les avait réellement évaluées.
- Les intervalles de confiance et tailles d'échantillon accompagnent les taux.
- Aucun ROI sans cote d'entrée réellement observée et horodatée.
- Aucun changement de coefficient sans comparaison chronologique indépendante et répétable.
