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

## Simplification approuvée le 28 décembre 2026 — chantier #127

Pour les nouvelles observations seulement, le moteur accepte une preuve
`calendar_mode: targeted` (classement officiel complet et rapproché de
l'historique, `completed_match_reconciled: true`, actualisé depuis moins de
24h, règles de la saison datées et calendrier officiel des équipes concernées).
La preuve intégrale de journée reste compatible. On vérifie le match et tous
les concurrents à +/- 3 points du club cible, car aucun autre club ne peut
inverser leur ordre relatif avec un seul résultat de championnat. Chaque
concurrent doit être couvert par exactement un match de la journée confirmé;
les équipes éloignées n'imposent plus de collecte. Les scénarios victoire,
nul et défaite respectent les oppositions directes et calculent les rangs
possibles sans supposer de résultat. Aucune validation sur l'écart seul.

Urgence maximale : 0–1 point ; forte : 2–3 ; au-delà : non admissible.
Le jour même, une égalité dépendant du départage ne suffit pas à valider
l'enjeu sans preuve spécifique : une revue indépendante reste nécessaire.
+0,5 TOP défend ou gagne ; LDEM défend seulement. Les barrages peuvent être
modélisés si leur frontière est documentée pour la saison. Les autres
critères obligatoires et la règle pré-match restent identiques.

Pilote SPFL : si la journée entière n'est pas vérifiée, une preuve partielle
est produite à partir du classement officiel déjà rapproché (<24h) et des
cartes officielles déjà collectées, croisées avec les identités/horaire de
PitchAPI le même jour local. Aucun appel réseau ajouté. En cas de journées
réparties sur plusieurs jours, une preuve de tour officiel est nécessaire;
la collecte pilote ne suppose pas de numéro de journée. Un match commencé
après la mise à jour ou une contradiction bloque la validation. Le pilote
conserve seulement les frontières de titre et maintien direct déjà sourcées.
Les autres championnats nécessitent encore un collecteur indépendant ou une
preuve ciblée documentée dans le registre. Aucun pari n'est autorisé par le
seul classement calculé ou par un ancien instantané.

## Priorisation des vérifications ciblées — 31 décembre 2026

Le champ `stake_gap_research.calendar_priorities` groupe les dossiers par identité de rencontre et fusionne les concurrents directs à vérifier. Il ne retient en priorité que les écarts potentiels 0–3 points associés à une validation structurelle compatible, sans contradiction ou blocage déjà connu. Les autres critères en attente restent explicites. Le calcul n'effectue aucun appel réseau et ne change ni l'admission ni les preuves d'enjeu.

Rejeu local en lecture seule du worklist du 31 décembre à 17:26:50 UTC (archive `ed1f775f331ce5cbef2a9c664cca2f25a252a4ce`) : 42 dossiers, 7 écarts potentiels, 6 structures encore bloquées, 1 rencontre prioritaire à vérifier. Aucun enjeu ou résultat rétrospectivement validé. Ce lot de 42 dossiers ne constitue pas encore la comparaison complète de 50 dossiers demandée dans #127.

## Politique d'autonomie validée le 31 décembre 2026

- Exploiter les championnats disposant de preuves fiables ; maintenir les autres en revue sans les forcer dans les sélections. Prioriser la couverture opérationnelle.
- Autorisation de basculer vers une API gratuite secondaire pertinente, avec rapprochement d'identité/saison et contrôle de concordance. En cas de pertinence incertaine, demander une décision. Ne pas introduire de service payant ni élargir automatiquement les critères.
- Dernier contrôle pré-match autour de T−60 min, en réutilisant le cycle existant et ses preuves. Fenêtre de 60 à strictement plus de 10 minutes avant le coup d'envoi, cohérente avec l'admission V3 existante. Pas de nouveau scan ni d'appel réseau supplémentaire ; une absence de cycle frais donne un état explicite non confirmé. Un contrôle n'est pas garanti si le workflow échoue ou arrive trop tard.
- Indicateurs par méthode et division : observations prospectives, gagnées/perdues/en attente, taux de réussite sur les seules observations réglées ; sous-cohorte distincte vérifiée dans la dernière heure. La collecte de cotes exactes doit être horodatée et correspondre au marché et à l'identité ; la rentabilité théorique reste nulle au sens de donnée indisponible (`null`), jamais zéro inventé, sans source vérifiée pour ces deux marchés.
- Gestion autonome des erreurs, doublons, quotas et absences ; seules les décisions stratégiques incertaines doivent être escaladées. Cette politique n'est ni une activation de production ni une garantie de performance.

## Robustesse du calendrier LFP — 31 décembre 2026

Le dernier rapport signale `browser_visible_content_timeout`. Le rendu attend désormais 18 identifiants de clubs et neuf identifiants de rencontres visibles distincts plutôt que 27 ancres DOM exactement. Les éventuelles copies de présentation sont dédupliquées seulement lorsque le libellé, le texte du classement, la date et la journée concordent exactement. Toute divergence reste bloquante ; les vérifications de classement, de saison, d'identité, de calendrier et de fraîcheur sont inchangées. Ce correctif traite une cause possible du délai d'expiration sans présumer que des doublons étaient effectivement présents sur le site.

Après un échec quotidien, la nouvelle tentative ciblée est réservée à une rencontre structurellement admissible, sans blocage ou historique à rafraîchir, de T−60 à strictement avant T−10 minutes. Une rencontre commune aux deux méthodes n'est comptée qu'une fois ; une tentative infructueuse ne doit jamais être prise pour une preuve. Aucun deuxième scan mondial ni nouvelle API.
