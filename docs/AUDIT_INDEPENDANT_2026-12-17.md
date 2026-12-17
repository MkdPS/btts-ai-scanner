# Audit indépendant — Football AI Scanner
Date de l'audit : 17 décembre 2026
Dépôt audité : https://github.com/MkdPS/btts-ai-scanner
Périmètre : branche `main`, branche `scanner-results`, code, cache historique, dernier scan, registre de performance et interface.

> Cet audit est une revue technique indépendante du code et des artefacts accessibles. Ce n'est ni une certification par un laboratoire externe, ni une validation des résultats par un bookmaker ou un tiers. Les chiffres ci-dessous sont ceux des fichiers consultés à la date indiquée.

## 1. Synthèse exécutive

Le projet possède une architecture modulaire cohérente et une chaîne automatisée fonctionnelle : FastAPI, PitchAPI, synchronisation historique par GitHub Actions, scans périodiques, registre persistant et tableau de bord. Les tests Python et le dernier backtest consultés se terminent avec succès.

Le principal risque n'est pas aujourd'hui la structure du code : c'est la qualité et la disponibilité des données au moment où chaque stratégie en a besoin, puis la preuve de performance à des cotes réellement capturées.

Aucune modification de coefficient n'est recommandée à ce stade.

## 2. Faits vérifiés

### 2.1 Architecture et automatisation

- API FastAPI organisée en modules distincts : moteurs, normalisation, statistiques historiques, service de scan, récurrences et interface.
- PitchAPI est la seule source active pour le pipeline statistique principal.
- Le cache historique consulté contient 77 compétitions et a été généré le 17 décembre 2026 à 14:51 UTC.
- La synchronisation historique est planifiée quotidiennement. Le README indique un plafond de 11 000 appels d'événements par exécution, afin de rester sous le quota gratuit annoncé par le fournisseur.
- Le scan global couvre les sept jours calendaires à venir et est planifié toutes les 30 minutes.
- Les snapshots de cotes API-Football sont prévus toutes les 20 minutes, sur un workflow séparé.
- Les résultats de scan et le registre de performance sont conservés sur la branche `scanner-results`, séparée de la branche applicative.
- Les exécutions GitHub consultées le 17 décembre à 15:06 UTC montrent les tests Python et le scan global en succès. Le backtest de 14:55 UTC est également en succès.

### 2.2 Fiabilité du cache et historique des événements

Cache consulté :
- 77 compétitions ;
- 35 compétitions avec historique d'événements déclaré complet ;
- 42 compétitions encore incomplètes ;
- 11 731 matchs attendus pour la collecte des événements ;
- 11 589 historiques vérifiés ;
- 142 historiques invalides ou incohérents.

La couverture brute vérifiée est élevée, mais le critère `events_complete` est strict à l'échelle d'une compétition : une couverture proche de 100 % ne signifie donc pas que chaque compétition peut alimenter les scanners événementiels.

Dans le dernier scan :
- First Half Goal : 174 matchs bloqués pour historique d'événements incomplet ;
- Late Goal : 174 matchs bloqués pour la même raison ;
- 93 évaluations effectuées par chacun de ces deux scanners dans ce relevé.

C'est une protection utile : les événements manquants ne sont pas transformés en absence de but.

### 2.3 Attribution des buts et statistiques domicile/extérieur

Le code consulté :
- n'agrège que les matchs considérés comme terminés ;
- déduplique les matchs par identifiant ;
- utilise les scores finaux pour les buts marqués/encaissés ;
- sépare les statistiques domicile et extérieur ;
- vérifie que le nombre d'événements de but concorde avec le score final avant de calculer les statistiques de première mi-temps et de fin de match ;
- utilise le score courant de l'événement, lorsqu'il est disponible, pour attribuer un but à l'équipe créditée, notamment en cas de but contre son camp ;
- refuse de fabriquer une attribution lorsqu'un but contre son camp ne peut pas être résolu.

Cette séparation est saine : un historique d'événements incomplet ne contamine pas automatiquement les totaux de buts utilisés par BTTS.

Limite à garder sous contrôle : les métadonnées PitchAPI de type de compétition sont nulles pour les 77 compétitions du cache (`competition_type`, `is_cup`, `is_league`). Le code s'appuie donc sur les noms, les marqueurs connus et le pays/code pays. Les tests couvrent plusieurs noms de coupes, mais cette classification ne constitue pas une preuve fournisseur qu'aucune coupe domestique atypique n'est incluse. Une liste d'identifiants de compétitions vérifiés serait plus sûre.

### 2.4 Résultats du backtest disponible

Rapport généré le 17 décembre 2026 à 14:56 UTC :
- 11 142 matchs dans la fenêtre de l'archive après filtrage ;
- 64 groupes compétition/saison testés ;
- reconstruction chronologique annoncée comme walk-forward, avec exclusion des matchs au même horodatage du jeu de données antérieur.

Résultats au seuil 75 :

| Stratégie | Évaluations | Sélections | Gagnées | Perdues | Réussite |
|---|---:|---:|---:|---:|---:|
| BTTS | 5 450 | 227 | 139 | 88 | 61,23 % |
| First Half Goal | 4 949 | 3 | 3 | 0 | 100 % |
| Late Goal | 4 955 | 0 | 0 | 0 | Non mesurable |

Interprétation :
- BTTS dispose d'un premier échantillon exploitable pour continuer l'observation, mais 227 sélections historiques ne suffisent pas à établir une rentabilité durable.
- First Half Goal n'a que trois sélections : le 3/3 ne constitue pas une preuve de performance.
- Late Goal n'a produit aucune sélection au seuil 75 dans ce backtest.
- Le rapport ne calcule aucun ROI : les cotes historiques d'entrée ne sont pas disponibles.

Le rapport affiche un Brier score BTTS de 0,2725 et des écarts de calibration. Par exemple, dans la tranche 75–80, le score moyen annoncé est de 77,26 % tandis que la fréquence observée est de 57,69 % (130 cas). Dans la tranche 80–90, 83,47 % annoncés contre 64,04 % observés (89 cas). Le score BTTS ne doit donc pas être présenté comme une probabilité fiable ou calibrée à ce stade. Le Brier score doit être suivi avec un modèle de référence et des fenêtres temporelles séparées.

Les comparaisons de seuils 75/80/85/90 présentes dans le rapport sont des analyses rétrospectives. Elles ne justifient pas de déplacer le seuil ou les coefficients sans validation sur une période future distincte.

### 2.5 Registre de performance et cotes

Registre consulté sur `scanner-results` :
- 14 sélections historiques enregistrées ;
- 1 réglée et 13 en attente ;
- 879 évaluations de marchés archivées ;
- 0 cote d'entrée enregistrée parmi les 14 sélections ;
- couverture des cotes : 0 %.

Le dernier état du collecteur API-Football indique :
- dernier sondage : 17 décembre 2026 à 12:34 UTC ;
- 9 rencontres renvoyées par le flux live ;
- 0 sélection BTTS correspondante ;
- 0 snapshot ajouté.

Cela ne prouve pas une panne du workflow : le flux interrogé est un flux de rencontres en direct, et aucune sélection enregistrée ne correspondait aux rencontres live renvoyées à ce sondage. En revanche, la correspondance actuelle repose sur les noms normalisés exacts des deux équipes. Les alias et variations de noms peuvent donc expliquer des non-correspondances. Il faut les journaliser et les traiter prudemment, sans associer deux matchs sur une simple ressemblance.

Point de méthode : une cote live capturée après le coup d'envoi n'est pas une cote pré-match. Le registre doit conserver le type et l'heure de chaque observation et ne pas mélanger prix d'entrée live, prix pré-match et dernier snapshot avant validation du BTTS.

## 3. Évaluation des méthodes

### BTTS

Points solides :
- formule Poisson simplifiée documentée ;
- statistiques de buts marqués/encaissés à domicile et à l'extérieur ;
- échantillon minimal de huit matchs par équipe et cinq matchs dans le split de lieu ;
- absence de xG non vérifié ;
- entrées du modèle exposées dans le résultat pour permettre une vérification.

Limites :
- calibration encore insuffisante ;
- pas de comparaison documentée dans le rapport avec un modèle de référence simple ;
- aucun ROI calculable sans cotes d'entrée fiables ;
- l'indicateur de qualité global contient la couverture des événements, alors que le BTTS repose principalement sur les scores finaux. Il faut présenter une qualité propre à chaque scanner plutôt qu'un seul score qui mélange des besoins de données différents.

### First Half Goal

La définition « au moins un but en première mi-temps » est cohérente avec l'objectif décrit. Le moteur s'appuie sur les événements vérifiés et le code exige cinq événements valides pour la forme récente. Le blocage des compétitions incomplètes évite de considérer un historique absent comme un 0 %.

La limite actuelle est statistique : trois sélections historiques au seuil 75. Il faut accumuler un échantillon futur sans modifier les poids.

### Late Goal et Late Goal Timing

Un problème de cohérence de définition est à résoudre avant d'interpréter les résultats :
- l'endpoint `/api/late-goal/score` exige un statut live et une minute comprise entre 75 et 130 ;
- le scan global évalue pourtant aussi `Late Goal` sur des rencontres à venir et étiquette ces évaluations `pre_match` ;
- le backtest reconstruit également Late Goal avant match, alors qu'il ne dispose pas d'instantanés live historiques ;
- le README présente Late Goal comme une stratégie live à partir de la 75e minute ;
- Late Goal Timing est explicitement live-only et expérimental.

Les chiffres de backtest Late Goal ne doivent donc pas être utilisés comme validation du comportement live. Il faut décider et documenter deux objets distincts si les deux usages sont conservés : « potentiel de but tardif pré-match » et « opportunité live à partir de la 75e minute ». Le moteur Timing doit rester identifié comme expérimental, avec score en points et non en probabilité.

## 4. Évaluation de l'interface

Faits observés :
- quatre vues principales : Scanner, Historique détaillé, Performances et Récurrences ;
- filtres par stratégie dans le scanner ;
- diagnostics de couverture et d'échantillon ;
- suivi des sélections et des matchs sous le seuil ;
- historique chronologique avec date, match, marché, score, résultat et cote ;
- formulaire de secours pour la saisie manuelle des cotes ;
- vues de récurrences et radar des prochains matchs.

Les tests du tableau de bord vérifient notamment l'absence de `innerHTML` pour le contenu dynamique, le tri chronologique, le fuseau Europe/Paris, la non-invention d'horaires, les diagnostics et l'existence des vues de suivi.

Avis d'ergonomie :
- l'interface est riche mais dense ;
- les vues Scanner, Historique et Performances se recoupent partiellement ;
- les cinq filtres de stratégies et les quatre vues principales peuvent donner une impression de navigation chargée ;
- les diagnostics sont utiles, mais devraient être hiérarchisés : d'abord les informations qui expliquent une sélection, puis les détails techniques dans un panneau secondaire.

Recommandation : conserver les fonctions utiles, mais organiser l'écran autour de trois niveaux : 1) sélections du jour classées chronologiquement ; 2) explication courte de chaque sélection (score, échantillon, split domicile/extérieur, alertes) ; 3) historique, calibration, cotes et diagnostics détaillés dans les vues secondaires. Aucun bouton ne doit rester s'il n'a pas d'action vérifiable.

## 5. Comparaison avec des pratiques publiques

Les éléments suivants sont des pratiques publiquement décrites par les plateformes elles-mêmes ; leurs chiffres commerciaux ne sont pas traités comme des performances indépendamment certifiées.

- StatVenue publie une méthode de suivi à mise fixe, cote capturée avant le coup d'envoi, résultats gagnés/perdus/annulés, ROI, cote moyenne et export CSV. C'est une référence utile pour la structure du registre, pas une preuve que ses résultats sont indépendants.
- Tipste publie des statistiques live par scanner, marché, période et tranche de cote, avec nombre de sélections, réussite, cote moyenne et yield. Ses résultats sont déclaratifs et les stratégies/conditions diffèrent de notre BTTS pré-match ; une comparaison directe des taux serait trompeuse.
- FateProp décrit un registre horodaté avant match, une chaîne de hachage, le suivi des gagnés/perdus/en attente, ainsi que Brier score, log-loss et calibration. C'est une référence utile pour la traçabilité et la séparation des sélections réglées et non réglées ; ses données restent celles publiées par le service.

Les références méthodologiques consultées insistent sur la séparation temporelle entre développement et évaluation, la disponibilité des variables au moment de la prédiction, le contrôle des fuites de données, la validation externe et la calibration. Un backtest chronologique est nécessaire, mais il ne remplace pas l'évaluation prospective en conditions réelles.

## 6. Plan d'action recommandé — sans toucher aux coefficients

1. **P0 — Fixer la définition de Late Goal.** Séparer explicitement le pré-match expérimental du live 75+ ou rendre le code, l'API, le backtest, le README et l'interface cohérents avec une seule définition.
2. **P0 — Améliorer la couverture événementielle.** Continuer à compléter les 42 compétitions incomplètes et auditer les 142 historiques invalides ; garder les scanners événementiels bloqués tant que leur échantillon n'est pas fiable.
3. **P0 — Diagnostiquer les cotes non appariées.** Journaliser les rencontres live reçues, les sélections candidates et la raison du rejet ; ajouter une table de correspondance d'identifiants/alias contrôlée. Ne jamais associer automatiquement un match ambigu.
4. **P1 — Sécuriser le périmètre championnat.** Construire une liste vérifiée des identifiants de compétitions domestiques, car les indicateurs de type de compétition sont absents du cache fournisseur.
5. **P1 — Renforcer l'évaluation BTTS.** Publier chaque sélection avec horodatage immuable, score, version de modèle, cote réellement capturée, résultat, mise fixe et statut. Ajouter un comparateur de référence et une calibration par périodes futures.
6. **P1 — Continuer l'observation First Half Goal.** Ne pas tirer de conclusion à partir de trois sélections.
7. **P2 — Épurer l'interface.** Prioriser les sélections et leur justification, déplacer les diagnostics avancés et les données de cotes dans des vues secondaires sans supprimer les fonctions utiles.

## 7. Conclusion

Le projet dispose d'un socle logiciel réel, modulaire et automatisé. La priorité n'est pas d'ajouter des modèles ni de modifier les pondérations. Elle est de rendre chaque donnée traçable, de résoudre les ambiguïtés de stratégie, de compléter les historiques nécessaires et de constituer un registre prospectif complet avec des cotes réellement observées.

À ce stade, BTTS présente un premier signal historique à surveiller, mais ni la calibration ni le rendement ne sont démontrés. First Half Goal manque de volume de sélections. Late Goal ne peut pas encore être jugé comme stratégie live à partir du backtest actuel. La prochaine étape doit donc être la fiabilisation et la mesure, pas l'optimisation opportuniste.


---

## 8. Addendum — implementation and revalidation (17 décembre 2026, 15:32 UTC)

Les constats ci-dessous remplacent les chiffres initiaux lorsqu'ils concernent les mêmes données.

### 8.1 Late Goal : définition rendue cohérente

- Le scan global n'évalue désormais Late Goal que pour un match réellement live à partir de la minute 75.
- Les rencontres à venir sont explicitement exclues de ce moteur.
- Le backtest pré-match n'essaie plus de reconstruire une stratégie live à partir d'un historique de buts final.
- Le rapport indique `not_evaluable_without_live_snapshots` tant que des snapshots de prédiction live horodatés ne sont pas archivés.
- Late Goal Timing reste un moteur séparé, expérimental.

### 8.2 Historiques d'événements : 125 incohérences réconciliées

Le premier audit trouvait 142 historiques dont le nombre brut d'événements « goal » ne correspondait pas au score final. L'inspection des séquences a montré que certaines réponses PitchAPI contenaient des lignes anciennes/dupliquées : le score courant de l'événement correspond au score avant le but, et non au score après celui-ci.

Une relecture prudente de la séquence a été ajoutée :
- un événement est accepté si le score de l'événement correspond au score courant attendu ;
- l'équipe créditée doit être l'une des deux équipes du match ;
- le score est incrémenté pour cette équipe ;
- une ligne dont le score est déjà en retard sur le score courant peut être ignorée comme doublon obsolète ;
- tout saut de score, identifiant d'équipe inconnu ou désaccord final laisse le match invalide.

Résultat après synchronisation :
- **11 714 historiques vérifiés sur 11 731** ;
- **17 historiques encore invalides** ;
- **61 compétitions complètes sur 77**, contre 35 auparavant ;
- couverture vérifiée : environ **99,85 %**.

Les 17 cas restants demeurent bloqués ; aucune correction automatique n'est tentée lorsqu'une séquence ne peut pas être prouvée.

### 8.3 Attribution domicile/extérieur : correction d'une erreur de lecture du score

Sur les 11 589 historiques qui passaient déjà le contrôle du nombre de buts :
- le comptage direct de `team_id` par équipe reproduit exactement les scores domicile et extérieur dans les 11 589 matchs ;
- ce contrôle inclut 971 matchs comportant au moins un but contre son camp ;
- l'ancienne méthode interprétant les variations de `score_home/score_away` comme des scores après le but attribuait mal au moins un but dans 417 de ces matchs, dont 398 avec but contre son camp.

Le moteur utilise maintenant `team_id` comme équipe créditée. Les événements réconciliés sont aussi utilisés par le règlement des marchés First Half Goal et Late Goal, afin qu'une ligne dupliquée ne bloque pas inutilement le règlement.

La documentation PitchAPI décrit ces champs comme le score courant au moment de l'événement : [référence officielle Events API](https://pitchapi.dev/docs/events).

### 8.4 Périmètre championnat : exception fournisseur vérifiée

Le catalogue PitchAPI étiquetait `1. Lig` avec `country=INT`, ce qui faisait exclure à tort ce championnat domestique turc. Une exception limitée à l'identifiant exact `l_1BFfna` et au nom `1. Lig` a été ajoutée. La Fédération turque confirme que TFF 1. Lig est le deuxième niveau professionnel national : [statut officiel TFF 2026/2027](https://www.tff.org/Resources/TFF/Documents/STATULER/2026-2027/2026-2027-sezonu-tff-1-lig-musabakalari-statusu.pdf).

Le backtest mis à jour inclut maintenant 65 groupes compétition/saison et 11 321 matchs dans sa fenêtre.

### 8.5 Backtest après correction des événements et du périmètre championnat

| Stratégie | Évaluations | Sélections | Gagnées | Perdues | Réussite |
|---|---:|---:|---:|---:|---:|
| BTTS | 5 523 | 230 | 140 | 90 | 60,87 % |
| First Half Goal | 5 341 | 4 | 3 | 1 | 75,00 % |
| Late Goal | Non testé | Non testé | — | — | Non mesurable |

Le taux First Half Goal de 75 % repose sur quatre sélections seulement : il n'est pas interprétable comme une preuve de performance. Le rendement reste indisponible faute de cotes historiques d'entrée. Aucun coefficient n'a été modifié.

### 8.6 Cotes : collecteur pré-match ajouté, fournisseur bloqué

Deux flux séparés sont maintenant prévus :
- snapshots de cotes pré-match par bookmaker, conservés dans `prematch_odds_quotes` ;
- snapshots live, conservés séparément dans `live_odds_quotes`.

Un prix live ne remplit plus automatiquement la cote d'entrée d'une sélection BTTS pré-match. Les prix pré-match sont archivés avec bookmaker et horodatage, mais aucun bookmaker n'est choisi automatiquement et aucun ROI n'est calculé sur un prix théorique.

**Blocage constaté en exécution :** le premier appel API-Football du nouveau collecteur a répondu explicitement `Your account is suspended`. Le secret GitHub a bien permis d'atteindre l'API, mais le compte fournisseur est suspendu. Aucune nouvelle cote n'a donc pu être capturée. Il faut réactiver le compte dans le tableau de bord API-Football ou choisir une autre source gratuite avant de pouvoir valider ce volet.

### 8.7 État des vérifications et travaux restants

- Les tests Python ont réussi après les corrections de réconciliation et de classification.
- Le backtest actualisé a été exécuté avec succès.
- Le scan Render a réussi les contrôles de santé, la validation de ses seuils et le déclenchement du scanner ; une première publication du registre a échoué parce que le workflow n'exposait pas `PYTHONPATH` au script de mise à jour. Le workflow a été corrigé et sa nouvelle exécution est en cours au moment de cet addendum ; la publication finale doit encore être confirmée.
- L'épuration de l'interface n'a pas encore été commencée : elle reste après la stabilisation du registre de cotes et des résultats.
- Les coefficients restent inchangés.

**Conclusion mise à jour :** la fiabilité des historiques événementiels et l'attribution des buts ont progressé de façon mesurable. Les limites restantes sont circonscrites : 17 historiques non résolus, fournisseur de cotes suspendu, validation prospective insuffisante et interface à simplifier.


### 8.8 Confirmation finale du déploiement et du scan (15:32 UTC)

Le workflow de scan a ensuite terminé avec succès après correction du `PYTHONPATH` du script de publication. Le scan Render a été déclenché, validé et publié sur `scanner-results`.

Dernier scan publié :
- 315 matchs contrôlés ;
- BTTS : 271 évaluations, 11 sélections au seuil 75 ;
- First Half Goal : 251 évaluations, 0 sélection ; meilleur score 72,86 ;
- Late Goal : 0 évaluation, car aucun match n'était live à partir de la 75e minute ; 313 matchs à venir explicitement exclus ;
- aucun item Late Goal pré-match n'est publié.

Le registre de performance conserve 14 sélections historiques, mais toujours **0 cote d'entrée et 0 snapshot pré-match**, car l'API-Football a répondu que le compte était suspendu. Le nouveau collecteur ne transforme pas les prix live en cotes d'entrée pré-match.

Les tests Python et le backtest ont tous deux terminé avec succès après les corrections de réconciliation et de classification. Le dernier backtest publié est celui de 15:31 UTC, avec 65 groupes compétition/saison.

Le déploiement et le scan sont donc confirmés. Le blocage restant sur les cotes est externe au code : réactivation du compte API-Football ou choix d'un fournisseur gratuit alternatif. L'épuration graphique reste le prochain chantier une fois ce point clarifié.
