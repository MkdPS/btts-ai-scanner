# Contrôle chronologique des méthodes

Le journal d'origine est conservé. Le tableau de bord distingue désormais ses taux bruts du contrôle versionné. Ce contrôle ne modifie ni les formules existantes ni le seuil de 75.

- BTTS et First Half Goal : le statut fournisseur doit indiquer un match à venir ET une heure de coup d'envoi UTC explicite doit être postérieure au calcul et à la fin du scan. First Half Goal mesure toute la première période : un scan après le coup d'envoi ne convient pas à cette cible.
- Late Goal et Late Goal Timing : conserver le moment de réception du score, le score réellement observé, la minute, le temps additionnel écoulé lorsqu'il est connu et la version de la formule. Un résultat futur doit concorder avec les événements et le score final. Sans ces éléments il reste non résolu. Une capture live datant de plus de 90 secondes à la publication est exclue du contrôle versionné. Cela ne constitue pas un historique de paris exécutés.
- Comparaison : une première observation admissible par match, marché et version. Une observation à chaque minute ne devient pas un match indépendant. Les décisions ultérieures ne changent pas le premier signal. Un résultat de match ancien peut servir à constater l'issue, jamais à reconstituer une décision.
- Les snapshots anciens ne disposent que de l'horodatage du scan : le contrôle les identifie séparément, sans prétendre certifier l'heure de publication. Les coups d'envoi absents ou contradictoires, les versions manquantes, les décisions incohérentes et les événements contradictoires sont écartés/non résolus. Les résultats restent exploratoires en dessous de 30 décisions ; ce seuil n'est pas une validation statistique. Les intervalles de Wilson sont indicatifs (dépendances entre matchs possibles).
- Les cotes d'entrée vérifiées et leur disponibilité ne sont pas prouvées par un score ; aucun ROI du contrôle n'est calculé.

Lecture du fichier de résultats du 18 décembre 2026 à 21:32 UTC (blob dcbbd9f204a5cd24e1597e0491d00dac25f8a800) : 2 évaluations pré-match et 1 sélection pré-match après le coup d'envoi dans les journaux bruts, 304 anciennes évaluations Late Goal non-live, 4 snapshots versionnés non admissibles pré-match. Sur 273 snapshots BTTS admissibles selon l'heure du scan, 11 retenus : 1 gagné, 2 perdus, 8 non résolus ; sur les 262 sous le seuil, 17 gagnés, 9 perdus, 236 non résolus. Pour First Half Goal, 256 admissibles sous le seuil : 25 gagnés, 3 perdus, 228 non résolus. Aucune conclusion prospective possible sur les sélections ou le Late Goal à ce stade. Ne pas mélanger ces cohortes et le journal brut.

## Expériences séparées

Voir [pilotage comparatif](../experiments/model_validation/README.md). Les prototypes ne sont pas importés par l'application et ne fournissent aucune sélection de production. La nouvelle méthode But équipe (+0,5) reste sur sa branche distincte.
