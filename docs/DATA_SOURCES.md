# Audit des sources de données

Dernière vérification : 17 décembre 2026.

Le scanner doit rester fondé sur des flux gratuits, accessibles et autorisés. Une source n'est pas considérée comme intégrée simplement parce que son site est consultable dans un navigateur.

## Source actuellement intégrée

### PitchAPI — source principale

- Utilisée par le pipeline de fixtures, de résultats, d'événements et de données live.
- Le cache historique est construit par `scripts/sync_history.py`.
- La synchronisation quotidienne est plafonnée à 11 000 requêtes d'événements pour conserver une marge sous le quota journalier annoncé dans le README.
- Les statistiques du modèle utilisent les buts et les événements; xG et xAG restent exclus.
- La couverture réelle est suivie par championnat dans `/api/scan/history/status`.

## Sources gratuites examinées

### Open Matchday — candidat de vérification secondaire, non connecté

Dépôt public : https://github.com/oladeeayo/open-matchday

Le projet publie quotidiennement des CSV pour environ 75 compétitions, avec fixtures et résultats. Les scores à la mi-temps, les statistiques détaillées et les minutes de buts ne sont disponibles que pour une partie des matchs. Le jeu de données n'est pas live et son README indique un usage informatif non commercial.

Décision : ne pas le mélanger automatiquement aux statistiques PitchAPI tant qu'une correspondance fiable des compétitions, équipes, saisons et matchs n'a pas été validée. Il peut être évalué comme source indépendante de contrôle historique, jamais comme source live.

### FootyStats — API gratuite trop limitée pour le scanner mondial actuel

Documentation : https://footystats.org/api

La formule gratuite annoncée est limitée à la Premier League et aux saisons passées (jusqu'à 2025/26), avec un quota horaire et des endpoints restreints. La clé de démonstration `example` permet d'essayer les données de démonstration de la Premier League 2025/26. La FAQ précise que l'API ne fournit pas de scores ni de statistiques en direct.

Décision : ne pas la présenter comme une source active du scanner 2026/27 mondial. Elle pourra servir à un test comparatif historique, dans les limites de son offre et de ses conditions.

### SoccerStats — pas d'API officielle annoncée

FAQ : https://www.soccerstats.com/nodeweb/en-gb/info/faq

SoccerStats indique ne pas fournir de service API.

Décision : aucune extraction automatisée du site n'est intégrée. Une utilisation future nécessiterait un accès explicitement autorisé ou un flux de données documenté.

### Flashscore — pas de flux développeur public vérifié

Conditions d'utilisation : https://docs.livesport.services/terms/terms-of-use/tou_2_web_en_v3.pdf

Aucun endpoint développeur public et documenté n'a été identifié. Les conditions publiées réservent l'utilisation/copie du contenu et demandent une autorisation préalable.

Décision : pas de scraping, de flux interne non documenté ni de service tiers qui republie des données extraites sans licence vérifiable.

## Seuils de qualité des échantillons

Pour le scanner BTTS, une rencontre n'est pas évaluée si l'une des deux équipes dispose de moins de 8 matchs de saison ou si l'échantillon domicile de l'équipe à domicile / extérieur de l'équipe visiteuse contient moins de 5 matchs. Ces seuils visent à éviter les pourcentages extrêmes issus de trop peu d'observations. Les exclusions sont comptabilisées dans les diagnostics du scan.

## Règles d'intégration

1. Gratuité vérifiée avant tout ajout; aucun abonnement payant ne doit être activé automatiquement.
2. Pas de scraping de sites qui ne proposent pas d'accès automatisé autorisé.
3. Ne jamais convertir une donnée absente en zéro ou en statistique inventée.
4. Garder la source, la date de collecte, la couverture et les erreurs traçables.
5. Une source secondaire ne modifie pas un score ni une sélection tant que son rapprochement avec le match exact n'est pas fiable.
6. Les données live doivent provenir d'un flux live réel; un CSV quotidien ne peut pas remplacer le suivi en direct.


## Module indépendant — récurrences des équipes

Le module `/api/recurrence/teams` classe séparément les tendances de chaque équipe en première mi-temps (0–45') et en fin de match (75'+), sur ses 10 et 20 derniers matchs. Il distingue les buts marqués par l'équipe, les buts encaissés et les matchs avec au moins un but dans la période.

- Les taux récents sont calculés uniquement sur les matchs dont la liste d'événements a été vérifiée.
- Fenêtre de 10 matchs : au moins 8 historiques d'événements vérifiés; fenêtre de 20 matchs : au moins 15.
- Les matchs sans historique d'événements sont signalés dans la couverture et ne sont jamais transformés en 0%.
- Le module est descriptif et n'influence ni les scores, ni les seuils, ni les coefficients BTTS / First Half Goal / Late Goal.
- Les 20 derniers résultats événementiels par équipe sont conservés dans le cache reconstruit par `scripts/sync_history.py`.


## Radar des prochains matchs par récurrence

L'API `/api/recurrence/fixtures` croise les calendriers PitchAPI des sept prochains jours avec les profils récents des deux équipes. Elle expose séparément les tendances domicile et extérieur sur les 10 ou 20 derniers matchs, lorsqu'au moins 4 ou 5 matchs de ce lieu disposent d'événements vérifiés. Si l'échantillon de lieu est insuffisant, le profil global peut être utilisé, avec la base explicitement indiquée dans la réponse.

L'indice de concordance est un outil descriptif de classement, pas une probabilité, pas un score de scanner et pas une recommandation de pari. Les matchs non documentés sont exclus. Le radar ne modifie aucun seuil ni coefficient BTTS, First Half Goal ou Late Goal.


### StatCaddie — source examinée, non intégrable sans autorisation explicite

Vérification documentaire : 17 décembre 2026.

- Les pages publiques présentent StatCaddie comme un site de statistiques consultables avant et après match, sans annoncer d'API développeur publique.
- Les conditions d'utilisation interdisent de copier, scraper, télécharger en masse ou republier les statistiques, car les données sous-jacentes sont fournies sous licence pour le site.
- L'accès gratuit au site ne constitue donc pas une autorisation d'extraction automatisée ni une licence de réutilisation dans Football AI Scanner.

Décision : aucune collecte automatisée, aucun scraping et aucun contournement technique. StatCaddie reste une référence de comparaison manuelle. Une intégration ne pourra être réévaluée qu'avec une API documentée ou une autorisation écrite couvrant l'usage envisagé, sans abonnement payant imposé.

Sources : https://statcaddie.co.uk/about ; https://statcaddie.co.uk/terms


## Suivi des cotes en direct — état opérationnel vérifié

Le collecteur BTTS existe dans `scripts/capture_live_odds.py` et le workflow GitHub Actions `.github/workflows/live-odds.yml`. Le dernier essai automatique observé le 17 décembre 2026 a échoué parce que l'API-Football a explicitement répondu : `Your account is suspended`.

Décisions de fiabilité :
- La programmation automatique toutes les 20 minutes est désactivée tant que le compte fournisseur reste suspendu. Le workflow reste déclenchable manuellement après réactivation.
- Le collecteur enregistre désormais un état explicite `suspended` ou `unavailable` au lieu de terminer en erreur non gérée ou de faire croire qu'une cote a été collectée.
- Aucune cote n'est fabriquée. Les snapshots automatiques et les captures manuelles restent horodatés et distincts.
- Les cotes live ne sont jamais utilisées comme cote d'entrée pré-match pour calculer le ROI.

La saisie manuelle durable via `POST /api/scan/performance/live-odds` nécessite la variable Render `SCANNER_RESULTS_GITHUB_TOKEN`, un jeton GitHub limité au dépôt `MkdPS/btts-ai-scanner` avec permission Contents: Read and write. La variable est déclarée dans `render.yaml` avec `sync: false`; sa valeur doit être configurée dans Render et ne doit jamais être commitée dans le dépôt.

## Validation statistique — dernier rapport disponible

Le backtest walk-forward publié le 17 décembre 2026 rapporte :
- BTTS : 5 524 matchs évaluables, 230 sélections au seuil de 75, 140 gagnées et 90 perdues, soit 60,87 % de réussite sur les sélections réglées.
- But en première mi-temps : 5 342 matchs évaluables, 4 sélections, 3 gagnées et 1 perdue, soit 75 % sur un échantillon beaucoup trop faible pour conclure.
- ROI historique non calculable : les cotes historiques d'entrée ne sont pas disponibles.
- Late Goal et Late Goal Timing ne sont pas inclus dans le backtest pré-match : ces stratégies sont live-only et ne doivent pas être reconstruites artificiellement à partir des seuls résultats finaux.

Ces chiffres sont descriptifs, ne garantissent aucun résultat futur et ne justifient pas de modifier les coefficients. Les versions des modèles sont conservées dans le rapport pour rendre les évaluations traçables.
