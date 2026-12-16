# Évaluation de StatCaddie — intégration contrôlée

## Statut

- Statut : source complémentaire à évaluer, non connectée.
- Offre retenue : version gratuite uniquement.
- Aucun abonnement payant ne doit être activé.
- Aucun scraping, robot navigateur, téléchargement automatisé ni appel à un endpoint non documenté.
- Aucun score, coefficient ou sélection ne doit être modifié sur la seule base de StatCaddie.

## Usage autorisé envisagé

Tant qu'un accès automatisé officiel n'est pas confirmé, StatCaddie sert uniquement de référence de comparaison consultée manuellement par l'utilisateur. Les observations éventuellement saisies doivent être identifiées comme saisies manuelles et ne sont pas injectées dans le moteur de prédiction.

## Vérifications préalables

Avant toute intégration automatisée, obtenir de StatCaddie une confirmation écrite précisant :

1. L'existence d'une API ou d'un flux d'export officiellement documenté.
2. Les données accessibles avec le compte gratuit.
3. Les limites de requêtes, conditions de conservation et droits de réutilisation.
4. L'autorisation d'utiliser ces données dans une application privée d'analyse footballistique.
5. Les champs disponibles, leur fraîcheur et leur couverture des compétitions.

Sans réponse positive et vérifiable, aucune collecte automatisée ne sera développée.

## Comparaison des données

Si un accès autorisé devient disponible, un adaptateur isolé pourra normaliser les champs utiles :

- identité du match, équipes, compétition, saison et date ;
- statistiques de buts et BTTS ;
- statistiques première mi-temps ;
- répartition temporelle des buts et seconde période ;
- séparation domicile / extérieur ;
- source, horodatage, couverture et éventuelles erreurs.

Chaque observation devra être rapprochée du match exact (identifiants ou correspondance contrôlée équipes + compétition + date). Les valeurs absentes restent nulles : elles ne sont jamais transformées en zéro ni estimées.

## Règles d'évaluation

- Comparer StatCaddie à la source principale sans fusionner les valeurs par défaut.
- Enregistrer les divergences et les données manquantes.
- Afficher la provenance et la date de collecte.
- Ne pas modifier les coefficients BTTS, First Half Goal ou Late Goal pendant la période d'observation.
- N'envisager une contribution au score qu'après validation de la qualité, de la couverture et de l'historique comparatif.
- Conserver le seuil de sélection de 75/100 et la règle qualité plutôt que quantité.

## Critères de passage à l'étape suivante

L'adaptateur ne pourra être activé qu'après validation des autorisations, des champs, de la fraîcheur, de la correspondance des matchs et de tests démontrant qu'une panne de StatCaddie n'affecte pas les scanners existants.

## Architecture cible

StatCaddie (accès officiellement autorisé uniquement) → adaptateur isolé → contrôle de qualité et rapprochement → comparaison indépendante → éventuelle décision documentée.

La source principale et les trois moteurs de stratégie doivent continuer à fonctionner si StatCaddie est indisponible.
