# Audit de production — 19 décembre 2026

Périmètre : instantané `scanner-results/performance.json` à 21:02:20 UTC, `latest_scan.json` à 21:02:13 UTC, rapport walk-forward à 02:51:27 UTC. Seuil 75 conservé, aucune modification des moteurs.

## Résultats et limites

- Journal brut BTTS : 14 entrées, 4 gagnées, 4 perdues, 6 en attente. Aucun ROI mesurable (0 cote d'entrée couverte). L'entrée Al-Fayha–Al Nassr est datée 16:05:05 UTC pour un coup d'envoi 16:00 UTC : résultat conservé dans le journal historique mais non admissible comme pré-match.
- Contrôle versionné exécuté avec le module `app/prospective_audit.py` : BTTS 11 retenus, 1 gagné, 4 perdus, 6 non résolus ; taux 20 % (IC Wilson indicatif 3,62–62,45 %). Sous seuil : 92/139 (66,19 %). Les 273 snapshots admissibles BTTS ont seulement l'heure du scan, pas une heure de publication certifiée. Première mi-temps : aucune sélection versionnée, 109/137 résultats positifs sous seuil (79,56 %). Late Goal live : aucune observation admissible. Quatre snapshots hors pré-match exclus, 304 anciennes évaluations Late Goal non-live séparées.
- Walk-forward : BTTS 141/233 (60,52 %), Brier 0,27308 sur 5 562 prédictions ; première mi-temps 3/4 (75 %, échantillon insuffisant). Late Goal non évaluable sans archives live horodatées. Ne pas comparer ces cohortes comme si elles étaient identiques.
- Dernier scan : 263 matchs renvoyés, 123 avec historique et scores, 5 sélections BTTS, aucune Première mi-temps (109 évalués ; maximum 72,86), aucun match live à partir de la 75e minute observé. Cache : 60/77 ligues avec événementiel complet ; 14 premiers-temps bloqués pour historique incomplet. Les 304 anciens enregistrements Late Goal d'avant match ne testent pas la cible live.
- API-Football suspendue d'après le journal ; aucune cote d'entrée mesurée. Ne pas extrapoler une rentabilité.

## Contrôle externe ponctuel

Sept scores sur huit résultats BTTS terminés sont concordants avec des sources externes consultées : [Al-Fayha–Al Nassr 2-4](https://www.fotmob.com/en-GB/matches/al-nassr-fc-vs-al-fayha/2zob017r), [Crewe–Salford 1-1 (EFL)](https://www.efl.com/news/2026/december/17/lankester-penalty-earns-crewe-a-point-against-league-leaders-salford/), [Crvena Zvezda–Trabzonspor 2-1](https://www.fotmob.com/matches/fk-crvena-zvezda-vs-trabzonspor/2t827o), [Viktoria Köln–Waldhof 1-0 (club)](https://viktoria1904.de/wintermeister-achter-sieg-in-folge-beschert-froehliche-weihnachten/), [Helmond–Jong AZ 1-0](https://www.vi.nl/wedstrijden/2026-12-18/helmond-sport-vs-jong-az), [Wellington–Auckland 1-3 (ligue)](https://aleagues.com.au/news/news-wellington-phoenix-auckland-match-report/), [Birmingham–West Ham 0-2 (club)](https://std-prd-lb.whufc.com/en). Wycombe–Doncaster (0-1 dans PitchAPI) non confirmé par un compte rendu final indépendant lors de cet audit ; aucun résultat n'a été changé. Ce contrôle vérifie les scores, pas les statistiques historiques, les minutes ou la provenance en amont.

## Infrastructure et corrections

[Dernier run réussi](https://github.com/MkdPS/btts-ai-scanner/actions/runs/50539246869) : 204 tests réussis, contrôle de santé, déploiement, API, validation du scan et publication. Trois exécutions récentes ont échoué au contrôle Render : [50535990260](https://github.com/MkdPS/btts-ai-scanner/actions/runs/50535990260), [50520382831](https://github.com/MkdPS/btts-ai-scanner/actions/runs/50520382831), [50517237057](https://github.com/MkdPS/btts-ai-scanner/actions/runs/50517237057). Les journaux du premier montrent des HTTP 502 répétés. Cause côté infrastructure non établie, sans accès direct aux logs Render.

Corrections limitées au tableau de bord : statut `not_started` passé non assimilé à un statut live, indication de fraîcheur du dernier scan (alerte après 75 min ou sans horodatage valide), affichage de l'observation live datée (90 s, cohérent avec le contrôle prospectif), distinction entre zéro observation live admissible et zéro score au-dessus du seuil, heure de Paris et différenciation lecture de cache / nouveau scan. Tests de non-régression et vérification de syntaxe JavaScript réalisés en local. Aucun changement de seuil, de formule, de données de production, de cotes, de fournisseur ni de fréquence planifiée.

Prochain contrôle : examiner les distributions des scores et les écarts de calibration sur une période prospective distincte ; rapprocher les événements et les données de plusieurs sources sur un échantillon fixé à l'avance ; mesurer la disponibilité des scans et le délai des observations live. Un taux de réussite seul ne prouve pas la rentabilité.
