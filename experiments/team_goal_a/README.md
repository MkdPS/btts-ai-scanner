# +0,5 TOP — version A (recherche indépendante, 20 décembre 2026)

Aucun changement des trois méthodes principales, des seuils officiels ni de
l'ancien module But Équipe AI. Cette expérience est une reconstruction historique,
pas un signal de pari, une probabilité ni une validation prospective.

## Protocole choisi par l'utilisateur

- Championnat uniquement, analyse pré-match.
- Cinq saisons entièrement terminées avant la saison évaluée. Statut récurrent
  au moins quatre sur cinq : TOP1 prétendant au titre ; TOP2 qualification
  régulière en Ligue des champions ; TOP3 qualification régulière en Ligue Europa
  ou Conférence. Pour l'implémentation, une saison d'un niveau supérieur compte
  pour un niveau inférieur ; la catégorie retenue est la plus haute qui atteint
  quatre sur cinq. Cet ordre cumulatif est une convention de recherche explicite.
- Domicile : TOP1/2/3 après un nul OU une défaite à l'extérieur ; extérieur :
  TOP1/2 après un nul OU une défaite à domicile. Le précédent match de **championnat**
  de la saison est utilisé ; pas de distinction selon l'adversaire du revers.
- Adversaire structurellement inférieur. Pour un promu, vérifier son historique
  en divisions inférieures, sans supposer que son niveau actuel est faible.
- Enjeu sportif concret obligatoire : titre, place européenne, maintien
  (sortir, éviter ou distancer la zone rouge, ou sécuriser le maintien). Un TOP
  en crise reste éligible si son historique le confirme. Un adversaire en
  surperformance n'est pas exclu. Ne pas imposer de classement actuel minimal
  à l'équipe cible, ni de seuil statistique supplémentaire dans la version A.
- Seul résultat étudié : le club cible marque au moins un but en temps réglementaire.
  But en première période mesuré séparément, sans filtrer les dossiers.
- Aucun score de probabilité ni seuil 75 ajouté ici : c'est une grille de
  recherche distincte des scanners existants. Aucun ordre de mise/sélection
  de production.

## Deux niveaux distincts de données

1. **Pré-audit de couverture, non validé.** OpenFootball, données ouvertes.
   Classements de points recomposés sans déductions de points ni départages
   officiels. Bands de rang 1–2 / 3–4 / 5–6 / au-delà, uniquement *proxy* de
   structure : ils ne correspondent pas forcément au statut européen réel,
   à une course au titre ou aux règles d'accès UEFA. Le signal provisoire
   d'enjeu est une proximité de 3 points d'une frontière fictive (titre,
   top4, top6, maintien à 3 relégations) en deuxième moitié de saison.
   Ces choix nécessaires pour auditer la donnée ne font **pas** partie
   de la règle définitive, n'entrent jamais dans la validation stricte.
2. **Dossiers documentés** : qualification via le championnat / statut titre
   attesté pour chaque saison, identité exacte, publication historiquement
   antérieure à la confrontation, enjeu et conséquence sportive concrets
   prouvés par source pré-match, revue indépendante sans résultat connu.
   La fonction vérifie la structure et la chronologie des justificatifs,
   pas leur véracité. La revue humaine est indispensable. Pas d'URL
   supposée, d'enjeu déduit uniquement d'un écart de points ni de note
   de probabilité. Si l'historique est mixte, ambigu ou manque, statut
   non classé (pas de sélection). Absence de résultat indépendant = aucun
   taux publié. Le backtest strict n'a actuellement aucun dossier validé.

Pour une revue historique en aveugle, séparer matériellement les dossiers
pré-match et les résultats avant l'examen ; ne pas consulter `proxy_records`
(qui contient les issues) lors de cette revue. Ne jamais cocher
`outcome_blinded` pour un dossier où l'issue est connue. Une preuve datée
uniquement du jour du match est bloquée faute d'heure vérifiable.
La classification stricte utilise les preuves disponibles avant le premier
match de la saison évaluée, par prudence. Le contrôle par match a lieu
avant le jour du match (pas d'informations du même jour).

## Données et reproductibilité

Sources : 5 premières divisions et leurs deuxièmes divisions, 2016/17 à 2024/25.
Les fenêtres testées sont 2021/22 à 2024/25 ; 5 saisons servent à établir le
statut de chaque équipe au début de la fenêtre. Un fichier incomplet, une
collision de noms ou d'identités, un calendrier non double aller-retour, une
saison non terminée/non chronologique est exclu. Les barrages non réguliers
sont exclus. Les rapprochements de clubs sont exacts, pas de similarité
automatique. Des variantes de noms abaissent donc la couverture.
Chaque fichier du rapport porte son URL, sa couverture et une empreinte SHA-256
du JSON canonique quand disponible. Les données sont ouvertes, mais pas
supposées exactes sans contrôle de source indépendante.

```bash
python experiments/team_goal_a/fetch_sources.py --manifest experiments/team_goal_a/report.json --output sources
python experiments/team_goal_a/backtest.py --sources sources --output /tmp/team_goal_a.json
python -m unittest discover -s tests -p test_team_goal_a.py -v
```

Entrée optionnelle `--evidence evidence.json` :
```json
{"seasonal": [], "stakes": []}
```
- Seasonal : league = code de division supérieure, team = nom exact,
  season = année initiale, band = 1 (titre), 2 (UCL par championnat),
  3 (UEL/UECL par championnat), 4 (non européen ou division inférieure),
  source_url HTTPS, published_date ISO, reason, reviewer.
- Stakes : league, day, home, away, team, kind (title, champions_league,
  europa, conference, survival), direction (defend/gain),
  concrete_consequence=true, outcome_blinded=true, source_url,
  published_date, reason, reviewer. Ne remplir aucun champ non démontré.

## Cas réel illustratif (hors validation, résultat déjà connu)

Séville – Osasuna, 28 janvier 2024 : exemple de TOP structurel en difficulté.
Séville avait fini 6e en 2018/19 (UEL par le championnat), puis 4e trois saisons
consécutives (UCL par le championnat), puis 12e en 2022/23 (titre UEL,
pas qualification UCL via le championnat). Sous la convention cumulative,
quatre saisons sur cinq de qualification au moins UEL, donc TOP3. Osasuna :
deuxième division en 2018/19, puis 10e, 11e, 10e, 7e. Le 27 janvier 2024,
l'avant-match du club décrivait Séville 17e à un point du premier relégable
et Osasuna 12e, dix points au-dessus de la zone rouge. La journée précédente,
Séville avait perdu 5–1 à Gérone. Le résultat officiel du 28 janvier est 1–1,
but sévillan à la 24e. Cas choisi rétrospectivement, **ne compte pas** comme
prévision indépendante ni dossier validé en aveugle.

Sources :
- UEFA, qualification UEL après 2018/19 : https://www.uefa.com/uefaeuropaleague/news/0260-1013a44dc2ca-4594e1699f5a-1000/
- FBref, historique championnat Séville : https://fbref.com/en/squads/ad2be733/history/Sevilla-Stats-and-History
- FBref, historique Osasuna : https://fbref.com/en/squads/03c57e2b/history/
- Sevilla FC, avant-match 27 janvier : https://sevillafc.es/actualidad/noticias/previa-sevilla-osasuna-laliga-2324
- LaLiga, journée précédente : https://www.laliga.com/partido/temporada-2023-2024-laliga-easports-girona-fc-sevilla-fc-21
- LaLiga, résultat : https://www.laliga.com/partido/temporada-2023-2024-laliga-easports-sevilla-fc-ca-osasuna-22

## Mesure et limites

Rapports strict et proxy indépendants, par statut et lieu, avec contrôle
précédente victoire dans les mêmes conditions. Ce contrôle n'est pas apparié
par club/saison et ne démontre aucun effet causal. Scores à la mi-temps manquants
jamais transformés en défaite ; bornes basse et haute. Aucune minute précise des
buts des archives sauf cas vérifié manuellement. Sans historique des cotes,
pas de ROI. Corrélation des équipes et saisons ; faible échantillon, recherche
descriptives. Objectif de 1 000 confrontations strictement documentées non atteint.

### Registre documentaire indépendant (Premier League)

`qualification_registry.json` consigne les droits européens par classement
2018/19–2025/26 avec liens officiels. Les voies de coupe seules restent distinctes.
Le titre est attesté positivement, jamais déduit de l'absence de source.
`documentary.py` produit une file historique 2023/24–2024/25 sans résultat
du match cible, à partir de cinq saisons précédentes et du précédent match de
championnat. Les niveaux documentaires ne sont pas des TOP définitifs.
`context_evidence.json` contient uniquement des enjeux sourcés avant la date
du match. Ces dossiers sont rétrospectifs et non validés en aveugle.

Reproduction avec les archives déjà téléchargées par `fetch_sources.py` :

```sh
python -m experiments.team_goal_a.documentary --sources sources \
  --registry experiments/team_goal_a/qualification_registry.json \
  --stakes experiments/team_goal_a/context_evidence.json \
  --queue experiments/team_goal_a/review_queue.json \
  --summary experiments/team_goal_a/documentary_report.json
```

Le registre n'alimente aucun scanner de production. Les statistiques strictes
restent distinctes du pré-audit. Étape suivante : revue indépendante des
dossiers, avec preuve du statut, de la disparité et de l'enjeu avant
rapprochement avec les résultats, puis validation prospective.

### Suivi prospectif

Le registre distinct `top-a-results/prospective.json` est lu par l'API
`/api/experimental/team-goal-a/prospective`. Chaque nouvelle observation est
ajoutée avant coup d'envoi après vérification humaine ou documentaire des
sources, avec la date de saisie, les cinq saisons précédentes, le statut,
la disparité, le précédent match opposé, l'enjeu pré-match et la récurrence
défensive. `prospective.py` contrôle la cohérence du dossier, pas l'exactitude
des pages distantes. Le registre n'est pas un modèle de probabilité ni un
backtest et n'alimente aucun scanner de production.

La version A top-flight conserve le TOP 3 exclusivement à domicile.
Les divisions inférieures, où les qualifications européennes ne sont pas
applicables, nécessitent une variante séparée. Un classement actualisé
doit être revérifié avant le match. Après coup d'envoi sans résultat
officiel, le dossier passe en attente, jamais automatiquement en perte.

Une observation proposée par l'utilisateur et vérifiée sur sources est
conservée comme telle ; elle ne constitue pas un test prospectif indépendant
du processus automatique. Résultat à renseigner uniquement après la fin
du match avec source et date de vérification. Pour reproduire la validation
du premier dossier :

```sh
python -m experiments.team_goal_a.prospective tests/fixtures/team_goal_a_first_observation.json
```

### Contexte v1 — extension expérimentale (20/12/2026)

Revue des 17 vidéos : `VIDEO_REVIEW_2026-12-20.md`.
`context_features.py` produit des fréquences avec numérateur et dénominateur
sur fenêtres 5/10/20, même lieu dans la fenêtre. Match de référence,
concessions contre adversaires comparables ou inférieurs, première période,
séquences (ouverture, réaction, égalisation, perte et reprise d'avantage),
buts après 75e et buts hors penalty/CSC. Les séquences doivent être vérifiées,
ordonnées, réconciliées avec le score final. Aucun événement manquant n'est
une absence de but. Les niveaux passés nécessitent des preuves antérieures.
Pas d'inférence psychologique ni de probabilité attribuée.

Le rapport `context_report.json` est exclusivement descriptif ; le pré-audit
des 18 dossiers A-1 rangs proxy et un échantillon BTTS distinct sont rejoués
chronologiquement (pas d'issue du jour dans les variables) :

```sh
python -m experiments.team_goal_a.context_audit --sources sources \
  --baseline experiments/team_goal_a/report.json \
  --output experiments/team_goal_a/context_report.json
```

Dix matchs, lieu correspondant, trois observations par critère et 70 % pour
le test technique (pas une règle enseignée, non optimisée). L'audit ne
valide pas ces seuils. Les résultats BTTS ne sont ni ceux du LDEM ni ceux du
scanner initial. Les séquences ne sont pas disponibles dans ces archives.
API `/api/experimental/context` et détails sur la page +0,5 TOP.

**Nouveau dossier prospectif :** `context_history` reste facultatif, à figer
avant l'observation ; format : `verified_at` (ISO avec fuseau), listes
`target` et `opponent` de 0 à 20 derniers matchs de championnat vérifiés
avant le jour de l'observation. Chaque objet : `match_id`, `day` (ISO date),
`venue` home/away, `opponent`, `competition_type` league, `status` finished,
`scored`, `conceded`, `source` HTTPS ; facultatifs `ht_scored`, `ht_conceded`,
`opponent_level` 1–4 (si connu : `level_source`, `level_as_of` strictement
avant le match historique). `goals` uniquement si séquence intégrale vérifiée :
liste ordonnée d'objets `side` team/opponent (équipe à laquelle le but est
officiellement crédité), `period` 1/2, `minute` minute absolue avec temps
additionnel, `kind` open_play/penalty/own_goal/other/unknown et
`event_source` HTTPS, `goal_order_verified: true`. Ne pas déduire le score
intermédiaire du score final. Laisser le champ absent si non disponible.
Le code vérifie la structure, pas le contenu distant des sources.
Aucun critère expérimental ne bloque un dossier A initial valide.

**Extension TOP4** (cohorte distincte `method_version: team-goal-A-top4-1`).
Exclusivement à domicile après contre-performance au lieu opposé. En plus
des critères A : maintien attesté pour au moins quatre saisons de D1 sur
cinq (`maintenance_attested: true`, `maintenance_reason`,
`maintenance_source`, `maintenance_as_of` sur chaque saison attestée).
La catégorie historique 4 non européenne ne prouve pas le maintien.
Adversaire de catégorie historique inférieure/non européenne 4 ; supériorité
documentée (division supérieure ou meilleur rang dans la même division
pour au moins quatre saisons, seuil conservateur expérimental), avec objet
`disparity` contenant `reason`, `source` et `as_of`. Si la comparaison
n'est pas démontrée : pas de dossier. Le registre A-1 reste compatible ;
les taux des deux cohortes ne sont jamais fusionnés. Ne jamais modifier
un dossier ancien pour lui attribuer les nouvelles conditions a posteriori.
