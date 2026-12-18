# But Équipe AI +0,5 — protocole expérimental

Module en lecture seule. Aucun signal n'entre dans le scanner principal. Le score
de recherche, seuil 75/100, n'est pas une probabilité. Le proxy Elo de saison est
uniquement une aide de priorisation ; il ne valide pas le niveau structurel.

Cohorte figée 18 décembre 2026 à 22:56 UTC : 212 équipes-cibles dans 106 matchs,
13 championnats du pilote, 107 signaux au seuil, 105 contrôles, 6 priorités
Elo. Noms ajoutés à partir du rapprochement existant ; pas de changement des
scores, horaires ou dates. Quatre calendriers confirmés séparément le 18
décembre à 23:05 UTC. Zéro dossier avec contexte complet.

Un dossier unique, examiné avant le coup d'envoi, contient une justification,
un lien HTTPS et l'heure de vérification pour chaque critère. Classements des
trois saisons terminées pour les deux clubs, valeurs d'effectif estimées
(et non budgets), classement actuel, supériorité relative, championnat régulier,
enjeu concret et immédiat, direction dominante (défendre/conquérir), adéquation
attaque/adversaire. La porte contrôle le format des preuves, non la vérité
du contenu : la vérification humaine reste indispensable. Aucun critère ne
peut compenser un autre. Aucun dossier incomplet n'est une sélection.

Le rapport compare les 4 croisements lieu/enjeu et suit les contrôles. Les
résultats sont rapprochés seulement après le jour UTC du match, à partir de
l'archive finale PitchAPI (exactitude ID, club cible et adversaire, championnat,
saison, jour et scores). Absence ou ambiguïté = en attente. L'archive est
actualisée par l'infrastructure existante ; aucune nouvelle observation
automatique n'est encore produite. Aucune cote ni rentabilité n'est déduite.
Le pilote historique du 1 nov. au 17 déc. est exploratoire, non validation.

## Automatic collection (isolated deployment)

The independent GitHub workflow runs every three hours, minute 45 UTC, plus
on integration and manual dispatch. This is a schedule, not a guaranteed
execution SLA. It consumes the existing scanner snapshot and daily archive
without additional PitchAPI requests, publishing only `team_goal_state.json`
and `team_goal_report.json` to the dedicated `team-goal-results` branch.
It never calls existing production model functions or changes the thresholds.
Source status, last success, stale (>6h), and blocked run are explicit.
Snapshots older than 2h, archives older than 48h, and mismatched league archive
counts block new observations. The first observation for each team/match is
preserved, and changed kickoff/identity is quarantined. No post-kickoff
context is accepted. A failed secondary source does not become a zero statistic.
The report retains the original frozen cohort and adds new observations,
not revised scores. Results use the daily archive, not live settlement.

OpenFootball (public-domain JSON, https://github.com/openfootball/football.json)
is a secondary research source for 13 pilot competitions. Known division
codes and conservative exact name matching/explicit aliases only. A complete
double round robin is required for an historical points table. Rank ranges
reflect tied points (official tie-breaks and point deductions not inferred).
Three completed seasons from the same division are sought; promotions and
relegations require manual cross-division evidence. Current source schedules
can be incomplete; their freshness/quality is not assumed. Reconstructed
PitchAPI points, matches and neighboring point gaps are available even if
the independent source is incomplete. Cross-source disagreement quarantines
the observation (no final result counted for it). These comparisons are
NOT automatic proof of actual sporting stakes, urgency, or structural level.
Market valuations require dated documentation, no unauthorized scrapers or
paid sources enabled. The strict gate rejects valuations older than 180 days,
current level older than 7 days, and urgency checked more than 72h before kickoff.
These freshness limits are conservative project choices, not course rules.

Four mutually exclusive venue/dominant-stakes groups track known-context
denominators, strict validations, finished outcomes, pending, rate, and
nominal Wilson 95% interval. Under 30 resolved cases is flagged exploratory;
30 is only a display threshold, not proof of significance. Repeated teams
and fixtures are correlated. Never compare rates as guarantees of profit.
No new method outputs in the scanner's production selection list. 
