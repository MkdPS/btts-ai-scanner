# Comparaison indépendante de scanners et sources publiques

Date de consultation : 17 décembre 2026  
Projet : Football AI Scanner  
Périmètre : comparaison documentaire de fonctionnalités et de méthodes publiquement décrites. Cette note ne certifie pas les performances annoncées par les services comparés.

## Synthèse

Trois catégories doivent rester distinctes :

1. **Outils de statistiques descriptives** (ex. StatCaddie) : utiles pour contrôler des fréquences et des découpages, mais ils ne constituent pas nécessairement un moteur de prédiction.
2. **Modèles de prévision et de valeur** (ex. Oddsbook) : combinent statistiques de buts, modèles Poisson et informations de marché.
3. **Registres de sélections horodatés** (ex. OddsIntel) : mettent l'accent sur la preuve de publication, les cotes disponibles et le suivi intégral des pertes comme des gains.

Aucun taux de réussite annoncé par un service n'est directement comparable au nôtre sans harmoniser les marchés, périodes, seuils, cotes, règles de règlement et tailles d'échantillon.

## 1. StatCaddie — référence de statistiques, pas une API à intégrer

**Faits publiquement annoncés :**
- StatCaddie présente des statistiques BTTS, buts, mi-temps, corners, cartons et autres marchés.
- Les statistiques peuvent être consultées selon domicile/extérieur, saison, cinq ou dix derniers matchs et périmètre championnat ou toutes compétitions.
- Le site indique que les chiffres sont recalculés à partir des matchs réels et que les matchs derrière une statistique peuvent être consultés.
- La majorité des pages de statistiques sont annoncées comme gratuites ; les fonctionnalités avancées relèvent de Pro.
- Le service précise qu'il ne donne pas de scores live et qu'il fournit des statistiques, pas des pronostics.
- Ses conditions interdisent la copie, l'extraction ou le téléchargement massif des statistiques.

**Conséquence pour notre projet :**
- Utilisation recommandée : contrôle manuel ponctuel de quelques statistiques et de leur définition, en particulier les découpages championnat / domicile / extérieur / cinq ou dix derniers matchs.
- Intégration automatique par scraping ou collecte massive : non retenue, car incompatible avec les conditions publiées.
- Aucune API publique ou autorisation d'intégration automatisée n'a été identifiée dans les pages consultées. Ne pas supposer qu'une API existe.
- Ne pas acheter StatCaddie Pro : cela ne fait pas partie du plan et n'est pas nécessaire à l'audit actuel.

Sources officielles :
- https://statcaddie.co.uk/about
- https://statcaddie.co.uk/terms
- https://statcaddie.co.uk/pro

## 2. Oddsbook — comparaison de méthode de prévision

**Faits publiquement annoncés :**
- Le service décrit un modèle Poisson alimenté par les performances offensives et défensives récentes, avec séparation domicile/extérieur et moyenne de buts de la ligue.
- Il décrit aussi des entrées liées à la force des équipes, aux cotes sans marge, aux mouvements de cotes et aux séries.
- Il distingue les probabilités de modèle du registre des sélections réellement publiées.
- Sa page de transparence affiche des résultats, des tailles d'échantillon, une calibration annoncée et les séries de pertes.

**Comparaison avec Football AI Scanner :**
- Similarité : notre BTTS utilise déjà une approximation Poisson à partir des buts marqués/encaissés, séparés domicile/extérieur, avec moyenne de championnat.
- Différence : Oddsbook indique intégrer des prix de marché et plusieurs autres signaux ; notre BTTS reste volontairement sans xG ni cote dans le calcul du score.
- Amélioration utile à retenir : afficher systématiquement, côte à côte, le score du modèle, la fréquence observée, la taille d'échantillon et la calibration. Ne pas appeler le score BTTS une probabilité fiable tant que la calibration ne le justifie pas.
- Les performances publiées par Oddsbook sont des déclarations du service et ne sont pas traitées ici comme une certification indépendante.

Source : https://oddsbook.com/algorithms/

## 3. OddsIntel — référence de traçabilité des sélections

**Faits publiquement annoncés :**
- Les sélections des stratégies actives sont comptées, pertes incluses ; les stratégies en test conservent un registre séparé.
- Les sélections enregistrées après le début du match ne sont pas comptées.
- Le service décrit un scellement avant coup d'envoi, un registre public, des instantanés horodatés et un contrôle de prix par rapport à des bookmakers de référence.
- Les stratégies en test ne sont promues qu'après un minimum annoncé de 50 sélections réglées et une validation moyenne contre la closing line.

**Comparaison avec Football AI Scanner :**
- Notre registre scanner-results conserve les sélections et les statuts, mais la couverture actuelle des cotes d'entrée est nulle.
- Priorité : enregistrer la sélection avant le coup d'envoi avec horodatage, version de modèle, marché, score, seuil et preuve de prix réellement disponible ; ne jamais réécrire la sélection après le résultat.
- Garder les stratégies expérimentales séparées des statistiques officielles.
- Une empreinte cryptographique ou un scellement externe pourra être étudié plus tard, après la stabilisation du registre et sans coût obligatoire.

Source : https://oddsintel.app/methodology

## 4. Écarts observés dans notre scanner

Les fichiers du dépôt et le dernier rapport de backtest consulté montrent :
- BTTS : 230 sélections historiques, 140 gagnées et 90 perdues, soit 60,87 % dans le backtest publié ; ROI indisponible faute de cotes historiques d'entrée.
- Calibration BTTS : dans la tranche de score 75–80, score moyen annoncé 77,24 % contre 56,82 % de BTTS observés (132 cas) ; dans la tranche 80–90, 83,44 % contre 64,44 % (90 cas).
- First Half Goal : quatre sélections historiques, dont trois gagnées ; échantillon insuffisant pour conclure.
- Late Goal : stratégie live à partir de la 75e minute ; pas de backtest pré-match substitutif, car les snapshots de prédiction live historiques n'existent pas.
- Le registre contient des sélections en attente mais aucune cote d'entrée enregistrée dans le dernier état audité.

Ces chiffres sont ceux du backtest du dépôt, pas une preuve de performance future.

## 5. Décisions recommandées

1. Conserver les trois moteurs et le seuil 75 ; ne pas modifier les coefficients sur la base de petits échantillons.
2. Conserver l'exclusion des événements incomplets pour First Half Goal et Late Goal.
3. Continuer l'audit de la classification championnat avec des identifiants de compétition vérifiés ; les métadonnées de type de compétition du cache PitchAPI sont absentes.
4. Ne pas intégrer StatCaddie par scraping. L'utiliser uniquement comme référence manuelle ponctuelle, dans les limites de ses conditions.
5. Prioriser un registre prospectif complet avec prix d'entrée capturé, bookmaker, horodatage, version de modèle et règlement.
6. Présenter le score BTTS comme un score de modèle tant que sa calibration n'est pas satisfaisante ; ne pas l'assimiler à une probabilité calibrée.
7. Mesurer les stratégies en production sur une période future distincte du backtest.

## Limites de cette comparaison

- Les pages comparées sont des publications des services eux-mêmes ; les déclarations de performance ne sont pas vérifiées indépendamment dans cette note.
- Les services n'utilisent pas tous les mêmes marchés ni les mêmes critères de sélection.
- Cette revue compare des pratiques de transparence et des descriptions méthodologiques, pas la qualité prédictive relative des produits.
