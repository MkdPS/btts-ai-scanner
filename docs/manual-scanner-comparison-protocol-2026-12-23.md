# Validation prospective Excel / scanner

Périmètre : +0,5 TOP et LDEM, championnat uniquement, D1 et D2 séparées. Aucun changement de critères ni activation de championnat par ce document.

## Collecte avant match
Conserver une ligne par méthode, identifiant de rencontre et équipe cible. Enregistrer championnat, division, date et heure UTC, identifiants fournisseur des clubs, noms originaux, TOP structurel, critères individuels oui/non/inconnu, source et date de consultation, décision manuelle, décision scanner et version du protocole. Figer les décisions avant le coup d'envoi. Ne pas traiter une absence de données comme un refus sportif.

+0,5 TOP : contre-performance du dernier match de championnat (nul ou défaite), pas deux matchs sans victoire. Les autres critères restent ceux du protocole validé; les divergences domicile/extérieur doivent être résolues avec les preuves de formation avant toute modification.
LDEM : conserver les critères existants, dont outsider au moins sept buts sur cinq derniers matchs de championnat. Ne pas inventer de seuil de répartition.

## Correspondance des identités
Associer identifiant PitchAPI et identifiant Transfermarkt par championnat, division et saison, avec preuve datée. Les variantes de nom ne sont que des candidats; ne jamais valider automatiquement un rapprochement ambigu. Conserver les changements de nom, promotions et relégations. Vérifier les valeurs relatives sur cinq saisons, sans budgets ni salaires. Les ambitions non documentées ne bloquent pas à elles seules.

## Comparaison
Sur un périmètre commun effectivement observé avant match, compter les sélections communes, manuelles seules, scanner seul et refus communs. Séparer les matchs non couverts ou données inconnues. Examiner les divergences critère par critère, sans utiliser le résultat pour modifier rétroactivement les décisions. Dédupliquer par rencontre, méthode et cible.

## Résultats
Conserver gagnée/perdue/en attente/annulée selon le marché exact validé. Pour +0,5 TOP, vérifier le but de l'équipe cible, pas seulement un but dans la rencontre. Taux = gagnées / (gagnées + perdues). Rapporter effectif et intervalle de confiance binomial, séparément par méthode et division. Rentabilité à mise fixe uniquement pour les sélections avec cote décimale réellement enregistrée avant décision de pari; signaler la couverture des cotes. Aucun résultat inventé, aucune assimilation de taux de réussite à rentabilité.

## Reprise technique
Raccorder automated_structural_screen, market_evidence_import et structural_review_queue à sporting-review-v1 pour les nouvelles cohortes uniquement. Préserver les cohortes historiques. Réutiliser les preuves archivées, traiter les 30 championnats disposant de matchs recensés en priorité, respecter exclusions et Portugal D2 conditionnel. Ajouter tests positifs et négatifs, vérifier les identités, preuves datées et absence d'activation sur données incomplètes. Certifier puis activer uniquement après validation des preuves et tests. PR ciblée, CI, contrôle Render. Ne pas confondre documentation, certification et activation.
