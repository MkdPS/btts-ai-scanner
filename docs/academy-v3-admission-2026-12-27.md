# Academy V3 — admission et suivi prospectif

Les deux méthodes restent distinctes. Les dossiers factuels ne sont pas des
sélections. Une validation est gelée uniquement avant le coup d'envoi et après
revue de toutes les preuves obligatoires. Les résultats V2 restent distincts.
Aucune activation de production ni estimation de rentabilité.

| Critère obligatoire | +0,5 TOP | LDEM |
|---|---|---|
| Calendrier officiel, championnat et division | oui | oui |
| Structure certifiée cible, adversaire documenté | oui | oui |
| Dernier match nul ou perdu | équipe TOP, à l'extérieur si elle reçoit | favori, quel que soit le terrain |
| Niveau et lieu | TOP1–4 domicile (TOP4 avec disparité), TOP1–2 extérieur | TOP1–2 extérieur |
| Marque sur 4 des 5 derniers matchs | cible | favori et outsider |
| Encaisse sur 4 des 5 dernières rencontres au terrain pertinent | adversaire | non |
| Enjeu urgent et concret | gagner/défendre une place | défendre une place |
| Disparité documentée et adaptée au match | oui | oui |
| Adversaire approprié, faiblesse défensive documentée | oui | non |
| Outsider : au moins 7 buts en 5 matchs, victoires > défaites, marque sur deux derniers à domicile | non | oui |
| Favori encaisse sur deux derniers déplacements | non | oui |
| Comportement offensif de l'outsider documenté | non | oui |

Possession, tirs, tirs cadrés, corners, xG, buts dans les deux mi-temps et
réaction après avoir été mené restent complémentaires. Jamais de compensation
d'un critère obligatoire absent. Les 18 dossiers non retenus par la
récurrence ordinaire ont des profils documentaires adversaires, pas de
catégorie TOP ni de preuve de disparité automatique. Genk est TOP2 par exception
explicite de l'utilisateur, et sa récurrence sportive réelle reste visible.

Le nouveau collecteur utilise une revue exacte par identifiant de rencontre,
méthode et côté (fichier academy-v3-reviews.json). Une source, une date antérieure
au match et une conclusion explicite sont exigées pour chaque critère
qualitatif. L'enjeu exige une conséquence concrète et une urgence explicite.
La collecte et l'interprétation autonome des preuves qualitatives ne sont
pas terminées : le moteur bloque en l'absence de revue, ne déduit pas la
motivation du classement seul et ne prétend pas disposer d'un seuil de
disparité validé. V3 ne reprend pas les admissions V2. Une rencontre admise
n'est affichée comme actuelle que si une nouvelle vérification la confirme.
Le résultat est calculé d'après l'archive championnat, par identité exacte,
sans condition de victoire pour LDEM.
