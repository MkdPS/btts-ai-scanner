# Feuille de route officielle — Global Football AI Scanner

Mise à jour : 16 décembre 2026. Seuil de sélection inchangé : **75/100 minimum** (ou 75 % pour la sortie probabiliste BTTS actuelle). Les notes sur 100 ne sont pas des probabilités. xG/xAG restent exclus. Priorité absolue : qualité plutôt que quantité.

## Ordre de développement validé

### Phase 1 — Sécuriser les sélections

1. **Fiabilité des championnats** — suivre les sélections décidées par championnat et stratégie; afficher volume, gagnants, perdants et taux observé; régulariser les petits échantillons vers 50 %; attendre 20 sélections décidées avant un statut de preuve suffisante. Aucun championnat n'est banni automatiquement.
2. **Détecteur de faux signaux** — centraliser les contradictions forme/saison et les alertes qualité; expliquer les avertissements par match. Aucun retrait automatique de points avant validation rétrospective hors échantillon.
3. **Fraîcheur et cohérence des données** — frais ≤3 jours, avertissement 3–7 jours, périmé >7 jours, inconnu si date absente; conserver contrôles d'échantillon et de couverture; bloquer les sélections lorsque les statistiques indispensables sont absentes.

### Phase 2 — Mesurer les stratégies

4. **Laboratoire comparatif des trois stratégies** — comparer BTTS, First Half Goal et Late Goal : volume, attente, décidés, gagnés/perdus et réussite. Calculer net units et ROI uniquement si cote d'entrée réelle et mise connues. Garder les sélections et l'audit append-only.
5. **Confiance statistique et calibration** — séparer score de sélection, taille d'échantillon et calibration. Afficher Brier Score et Log Loss pour BTTS sur les sélections décidées; étiqueter les petits volumes comme expérimentaux, sans présenter les scores comme probabilités calibrées.

### Phase 3 — Apprendre et évaluer les prix

6. **Analyse des sélections perdantes** — regrouper les pertes par stratégie et championnat et conserver les alertes associées. Distinguer corrélation descriptive et causalité. Ajuster uniquement après volume suffisant et validation walk-forward.
7. **Valeur réelle des cotes** — comparer le score BTTS au taux implicite de la cote d'entrée réelle. Signaler si la marge bookmaker n'est pas retirée. Séparer cote d'entrée exécutable et dernier snapshot avant le but validant; ce dernier reste rétrospectif et ne calcule jamais le ROI.

## Premier incrément livré dans cette branche

- app/quality_intelligence.py : fonctions de fiabilité, alertes de signaux, confiance d'échantillon, fraîcheur, comparaison, calibration, analyse des pertes et diagnostic des cotes.
- GET /api/scan/intelligence : rapport consolidé du registre persistant et du dernier scan.
- tests/test_quality_intelligence.py : tests unitaires des calculs et des exclusions de données manquantes.
- Cette feuille de route.

## Garde-fous et critères de validation

- Le seuil 75/100 reste inchangé.
- Les avertissements ne changent pas les scores sans validation hors échantillon.
- Les matchs en attente ne sont jamais comptés comme perdus.
- Le ROI exige une cote d'entrée et une mise connues.
- Les cotes pré-validation restent des observations rétrospectives.
- Les performances par championnat et stratégie restent « données insuffisantes » avant un échantillon adéquat.
- Toute adaptation du moteur doit être testée sur des données chronologiquement postérieures, jamais sur le même échantillon d'ajustement.


## Phase complémentaire validée — Journal et outils de trading

Les quatre extensions suivantes complètent les sept priorités :

8. **Journal enrichi** — cote d'entrée réelle, snapshots live distincts, résultat et P&L uniquement si mise et prix d'entrée sont enregistrés.
9. **Simulateur en argent fictif** — calcul de couverture Back/Lay, P&L théorique et commission indicative, sans placement d'ordre.
10. **GO / NO GO explicable** — contrôle du seuil 75, qualité des données, alertes et contradictions. Un GO ne garantit jamais un résultat.
11. **Mouvements de marché** — meilleure offre Back/Lay, profondeur, volume et dernier prix traité. La connexion Betfair reste désactivée tant que les clés et autorisations ne sont pas configurées.

Détails, hypothèses et limites : [TRADING_TOOLS.md](TRADING_TOOLS.md).
