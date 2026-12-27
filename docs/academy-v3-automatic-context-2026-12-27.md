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
