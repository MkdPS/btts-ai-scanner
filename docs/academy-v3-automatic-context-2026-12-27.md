# Contextes automatiques — décision utilisateur du 27 décembre 2026

Le 27/12, l'utilisateur a validé :
- disparité : comparer catégories TOP, classements et valeurs marchandes sur
  cinq saisons, laisser les cas ambigus à vérifier ;
- enjeu immédiat : une place sportive précise doit pouvoir être perdue ou
  gagnée dès la journée (écart compatible avec trois points), avec classement
  officiel et calendrier vérifié.

Implémentation conservatrice : deux clubs structurellement documentés,
catégories distinctes (ou adversaire ordinaire explicitement documenté),
classement final ET rang/valeur d'effectif strictement supérieurs ensemble sur
au moins quatre des cinq saisons. TOP4 et contrastes ou égalités ambigus
restent en revue ; aucun ratio financier supplémentaire. Ce choix opérationnel
reprend la récurrence 4/5 et ne modifie pas les catégories.

Enjeu : source officielle autorisée par compétition, classement complet,
règles officielles explicitant les places sportives, calendrier intégral de
la journée, identité exacte de chaque club/match, instantané de moins de 24 h.
Les matchs déjà terminés ne sont admis que s'ils sont confirmés inclus dans
le classement. Le moteur calcule les rangs possibles avec victoire/nul/défaite,
sans supposer de résultat ou de probabilité de victoire. Une perte de place
doit être possible sans départage; une défense/gain avec victoire doit être
possible même avec départage défavorable. Le gain est disponible uniquement
pour +0,5 TOP ; LDEM reste défense uniquement. Un écart de trois points
nécessitant un départage, ou un classement incomplet, reste non validé.
La vérification du calendrier individuel peut être indépendante du classement.

Les sources officielles alimentent le registre initial
docs/academy-v3-official-context-2026-12-27.json et, pour les mises à jour,
academy-v3-official-context.json sur la branche ldem-validation-results.
Schéma academy-v3-official-context-v1 : snapshots (league_id, season, division,
as_of, verified, table_source, calendar_source, rules_source, round_id,
standings avec team_id/rank/points/played, fixtures avec match_id/home_team_id/
away_team_id/round_id/status/kickoff_datetime_utc et included_in_standings pour
les matchs finis, boundaries avec rank/kind), fixture_checks (match_id,
research_identity, kickoff_datetime_utc, division, competition_type,
confirmed, source_url, reviewed_at). La mise à jour des instantanés exige
encore une collecte officielle ; aucun parseur non vérifié ou API payante
n'est introduit. Les doublons sont bloquants. Les preuves peuvent remplir
uniquement les critères absents ; une revue contradictoire n'est jamais
remplacée automatiquement. Les autres critères qualitatifs restent obligatoires.

Premier contrôle : Manchester United–Nottingham Forest, 27 décembre,
16:30 UTC, calendrier concordant Premier League et Manchester United.
La source de la ligue indique également à Noël un écart de deux points
entre United et la 17e place, mais il ne s'agit pas d'un classement complet
et actualisé après les matchs du 26 décembre. Aucun enjeu n'est certifié par
cette seule information. Le dossier structurel de United demeure incomplet.

## Collecte automatique SPFL — 27 décembre 2026

Le registre d'exécution reçoit automatiquement un instantané de la journée
du championnat écossais si le classement officiel a été rapproché de tous
les résultats terminés et daté du jour local, et si six rencontres officielles
non commencées couvrent exactement douze clubs une seule fois. Les six
identités et horaires sont confrontés au calendrier complet PitchAPI du même
jour. Le repère `spfl-complete-date:AAAA-MM-JJ` désigne cette journée complète,
sans prétendre être le numéro de journée officiel. Les preuves existantes
ne sont pas remplacées. Aucun instantané n'est projeté sur un jour futur.

Règlement actuel, 29 juillet 2026 :
https://spfl.co.uk/admin/filemanager/images/shares/pdfs/MASTER%20-%20Rules%20and%20Regulations%20(CLEAN%20-%2029%20July%202026).pdf

C39 (première place, titre) et C18-C19 (12e relégué, 11e barragiste) : seules
les frontières du titre et du maintien direct (10e) sont automatisées.
Les places européennes, le split et les barrages ne sont pas assimilés
à ces frontières. Aucune modification des critères d'admission V3.

## Critères qualitatifs — accords du 27 décembre 2026

L'utilisateur valide les propositions uniquement si facilement automatisables.
Aucun appel API supplémentaire : historique de championnat déjà rapproché,
niveaux structurels présents certifiés et classement officiel disponible.
Les cas sans preuve restent en revue, et une revue contradictoire prévaut.

- +0,5 TOP, profil : adversaire ordinaire documenté, disparité validée et
  classement officiel du jour le situant dans la moitié inférieure. Ce dernier
  choix est un sous-ensemble prudent et mesurable du milieu/bas de tableau ;
  les cas de milieu supérieur et de promu non prouvé restent en revue.
- +0,5 TOP, faiblesse : 4/5 encaissés sur le terrain pertinent inchangé ;
  au moins deux de ces rencontres avec but encaissé contre un ordinaire
  documenté ou un TOP certifié de niveau inférieur/égal à cet adversaire.
- LDEM, comportement : seuils 7 buts, 4/5 et deux derniers à domicile
  inchangés ; au moins un match avec but marqué contre un TOP certifié de
  niveau égal/supérieur à l'outsider. Deux profils ordinaires ne prouvent
  pas à eux seuls un niveau égal.
- Les catégories sont utilisées à la date du contrôle prospectif, pas
  comme catégories historiques à la date de chaque rencontre.
  Les trois règles sont des preuves positives ; absence ne vaut pas échec
  ni validation. Les contrôles sont recalculés à l'admission.
