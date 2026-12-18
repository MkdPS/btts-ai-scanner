# Pilotage comparatif indépendant des modèles

Deux variantes exploratoires à paramètres fixes, sans modification de la production :
- BTTS : régularisation des quatre moyennes domicile/extérieur par cinq observations équivalentes de championnat. Les intensités de Poisson utilisent des moyennes de buts domicile et extérieur distinctes.
- Première mi-temps : moyenne de deux récurrences du marché « au moins un but en première période » dans les matchs domicile du recevant et extérieur du visiteur, chacune lissée par cinq observations équivalentes du championnat. Elle cible le marché entier, contrairement à la moyenne des fréquences individuelles de buts. Ce n'est pas une probabilité validée.
- Comparateurs : modèle actuel exactement recalculé et fréquence du marché dans les matchs antérieurs de la ligue. Seuil 75 conservé. Les mêmes matchs admissibles sont comparés pour chaque marché. Le score de première mi-temps actuel (note, non probabilité) n'a pas de Brier.
- Aucun test Late Goal sur les événements finaux : il faut une observation live horodatée.

Périmètre : 13 ligues domestiques, 2 191 matchs de la saison dans l'archive (blob 5066dacefa34682987f1dd2ea1a9dd12bb129c84), événements PitchAPI (blob 57a0d8cf1ee8c02a1f680655735bcd305544f2dc), 2 190 listes d'événements réconciliées et vérifiées. Cibles du 1er novembre au 17 décembre 2026. Aucune donnée du même jour ou ultérieure ne sert aux calculs ; minimum 30 matchs du championnat, et les minima historiques du moteur sont appliqués. La variante première mi-temps exige également 5 matchs événementiels pour chacun des deux lieux. Les données sont date-only ; la complétude du calendrier n'est pas certifiée. Aucune donnée de cote, enjeu, xG ou effectif n'est inventée. L'essai est rétrospectif et non un test prospectif indépendant.

| Modèle | Évalués | Retenus ≥75 | Gagnés/perdus | Réussite | Brier |
|---|---:|---:|---:|---:|---:|
| BTTS actuel | 670 | 36 | 20/16 | 55,56 % | 0,27072 |
| BTTS lissé | 670 | 9 | 6/3 | 66,67 % | 0,24891 |
| BTTS fréquence ligue | 670 | 0 | 0/0 | — | 0,24897 |
| 1re MT actuelle | 666 | 0 | 0/0 | — | — |
| 1re MT récurrence du marché | 666 | 216 | 161/55 | 74,54 % | 0,20894 |
| 1re MT fréquence ligue | 666 | 192 | 139/53 | 72,40 % | 0,20350 |

Fréquence réelle BTTS tous matchs admissibles : 55,22 %. Première mi-temps : 72,07 %. Brier plus bas = meilleure précision probabiliste au sens de cette métrique, pas meilleure rentabilité. Le BTTS lissé fait quasiment jeu égal avec le simple taux de ligue et seuls 9 matchs sont retenus. La variante première mi-temps est légèrement au-dessus du taux de réussite du comparateur mais son Brier est plus mauvais et son volume trop élevé pour conclure à une forte sélectivité. Les cohortes sont liées : aucun écart n'est présenté comme statistiquement significatif. Les deux variantes restent expérimentales. Il faut une période prospective ultérieure et les comparer à des modèles simples avant tout remplacement.

Reproduction à partir des deux blobs d'archives ci-dessus, depuis la racine :
```bash
PYTHONPATH=. python experiments/model_validation/pilot.py data/matches_archive.json data/goal_events.json
```

Le script accepte également un TSV avec les colonnes d'archive. Aucun modèle n'est ajusté sur les cibles de ce pilote et aucun seuil n'est choisi après observation.
