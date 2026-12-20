# Revue documentaire des 15 vidéos publiques — 20 décembre 2026

**Statut :** recherche et spécification, pas un nouveau modèle validé. 15 transcriptions horodatées YouTube en français (2 702 segments, environ 340 minutes) accessibles. Analyse par extraction ciblée et lecture des passages pertinents, pas d'écoute directe ni d'audit des résultats commerciaux. Les titres annonçant des gains ou une certitude ne sont pas des preuves statistiques. Les exemples des vidéos ne sont pas un échantillon de validation indépendant.

## Décisions utilisateur déjà confirmées

- Marché +0,5 d'une **équipe déterminée**, en championnat, présélection pré-match.
- Classification structurelle sur cinq saisons antérieures complètes, récurrence au moins quatre sur cinq : TOP1 prétendant au titre, TOP2 Ligue des champions, TOP3 Europa/Conférence, TOP4 équipe habituellement engagée dans le maintien.
- TOP1/2/3/4 à domicile; TOP1/2 à l'extérieur. Nul ou défaite au match de championnat précédent au lieu opposé; conserver version A initiale et ses résultats séparément.
- Disparité, enjeu urgent (place à prendre ou à défendre, y compris maintien), adversaire approprié. Un promu en surperformance ou un TOP en difficulté n'est pas exclu automatiquement.
- TOP4 est une catégorie large, pas synonyme de tout club non européen. La supériorité au sein d'une même classe doit être documentée, pas déduite d'un classement courant. Le code historique regroupe les autres clubs sous le niveau 4 : **l'extension TOP4 exige une migration testée, non activée au moment de cette note.**
- Sources gratuites légitimement accessibles uniquement. Ne modifier ni les quatre scanners existants ni les résultats archivés sur la base de cette note.

## Enseignements nouveaux ou renforcés

1. **Présélection séparée de l'analyse approfondie.** Le contexte favorable ne suffit pas. Disparité + enjeu urgent + match de référence sont les trois repères récurrents dans les vidéos publiques les plus récentes.
2. **Match de référence (preuve de capacité).** Identifier un match antérieur où la cible a marqué face à une opposition au moins aussi forte que celle du jour; vérifier que cela concorde avec son évolution, et ne pas choisir a posteriori le meilleur exemple. Un seul match ne valide pas la régularité. Le formateur prend notamment en compte les scénarios, timings et niveaux des adversaires. Pas de fenêtre ou fréquence universelle chiffrée établie.
3. **Caractère offensif.** Reconstruire l'ordre des buts, états de score, capacité à ouvrir, marquer après avoir été menée, reprendre l'avantage après égalisation et réagir sous pression. Différencier un 0-0, une défaite avec but, une réaction après deux buts encaissés. Les cartons rouges, penalties, CSC, adversaires et lieu peuvent modifier le contexte; ne pas les confondre avec une capacité intrinsèque.
4. **Fragilité adverse dite « douleur ».** Identifier des pertes d'avantage, égalisations ou buts décisifs encaissés, buts répétés, notamment contre des équipes faibles ou moyennes. Rechercher la répétition au fil des matchs: signal isolé ≠ signal confirmé. Vérifier si l'équipe cible a les caractéristiques offensives permettant d'exploiter les faiblesses vues chez l'outsider. Une série de buts encaissés contre les seuls ultra-favoris ne constitue pas le même signal.
5. **Comparer au sein d'une catégorie.** Le formateur utilise aussi des « dominos » avec ordre inverse de la numérotation TOP dans ses exemples (petit domino = plus faible). Il distingue des niveaux au sein d'un groupe. Ne pas importer une conversion arbitraire des dominos, ni assimiler automatiquement deux TOP au même niveau.
6. **Souplesse du cadre.** Certaines analyses publiques admettent des configurations hors cadre quand une réaction est observée; la règle stricte de contre-performance choisie par l'utilisateur reste intacte pour A. Une éventuelle variante ouverte devra être préenregistrée et testée séparément.
7. **Marchés séparés.** Les vidéos évoquent parfois le BTTS et le late goal comme marchés distincts, mais ne fournissent pas, dans les passages identifiés, de nouvelle checklist BTTS LDEM complète. Ne pas fusionner les méthodes ou convertir les résultats. Le formateur décrit parfois une prise de position en live après présélection; elle ne valide pas la prédiction du premier but en 1re période et ne change pas notre exigence pré-match.

## Variables expérimentales (propositions de data science, non prescriptions chiffrées du formateur)

| Variable | Définition prospective | Limites |
|---|---|---|
| Reference match | Dans fenêtre historique fixée avant test, cible a marqué contre adversaire de force >= adversaire du jour | historique strict, lieu, échantillon, sources |
| Reference rate | Matchs avec but / matchs admissibles face à adversaires comparables ou supérieurs | aucune preuve si dénominateur nul |
| Recovery goal rate | Matchs où cible marque **après** avoir concédé le premier but / matchs où elle a concédé en premier | état du score tiré des événements; pas synonyme de retour au score |
| Opening rate | Matchs où cible marque en premier / matchs à événements complets | nul 0-0 compté au dénominateur |
| Regain lead rate | Matchs avec reprise d'avantage après égalisation adverse / matchs où cible avait mené puis été rejointe | faible échantillon possible |
| Lead lost rate | Matchs où adversaire concède une égalisation après avoir mené / matchs où il avait pris l'avantage | distingue perte d'avantage et simple but concédé |
| Conceded vs low/equal | Matchs avec au moins un but encaissé contre niveau comparable ou inférieur / matchs correspondants | historique par catégorie; séparer domicile/extérieur |
| Repeated pain | occurrences des scénarios de fragilité ci-dessus dans fenêtre récente | proxy comportemental, pas un état psychologique observé |
| Timing | Buts marqués/encaissés avant pause, après 75e; calculés séparément par équipe/lieu | minutes d'arrêt et horodatages corrects; événements incomplets = inconnu |
| Context flags | cartons rouges et ordre des événements, penalties, CSC; niveau adverse | tests avec/sans cas atypiques; pas d'exclusion mécanique sans validation |

Toutes les informations sont reconstruites avec les seules observations connues avant le coup d'envoi. À titre d'hypothèse, comparer les fenêtres de 5, 10, 20 matchs de championnat, avec séparation domicile/extérieur et taille d'échantillon affichée. Les mesures de la psychologie sont des proxies comportementaux, pas des diagnostics psychologiques.

## BTTS LDEM — transfert à tester, pas nouvelle règle enseignée

Mesurer séparément attaque A vs fragilité B, attaque B vs fragilité A. LDEM existante (TOP1/2 extérieur, contre-performance, enjeu, conditions offensives du club à domicile, etc.) reste intacte. Tester séparément l'ajout du match de référence, des réactions après but adverse et du niveau des adversaires. Ne pas multiplier des probabilités marginales supposées indépendantes pour obtenir un BTTS calibré; estimer directement la probabilité conjointe si données suffisantes. Ne pas réduire BTTS à une simple addition de scores.

## Validation

- Préenregistrer la version A, A + match de référence, A + fragilité contextualisée, A + réaction, A + combinaison; isoler l'extension TOP4 et la variante ouverte. Pour BTTS, comparer baseline et LDEM avec/sans les variables nouvelles. Aucun seuil arbitraire présenté comme enseigné.
- Rejouer chaque saison avec classif et données disponibles à la date d'avant-match; walk-forward, pas de fuite ni de choix après résultat. Une absence d'événements vérifiés est inconnue, pas une défaite, ni un critère satisfait.
- Publier taux sur n, intervalle d'incertitude, couverture et groupe (TOP, lieu, enjeu, adversaire et ligue), séparément FT/HT et méthodes. Comparer à un contrôle pour l'effet incrémental de chaque nouveau filtre. Dépendance des matchs d'un club et saisons à prendre en compte.
- Seule simulation prospective avant décision de déploiement. Sans cotes historiques horodatées, pas de résultat économique mesurable. Aucun pari automatique, aucune promesse de gain.

## Références (liens et horodatages des passages pertinents)

| Vidéo | Passages utiles / rôle |
|---|---|
| https://www.youtube.com/watch?v=o4g86YBm8HA | 21:20–23:28 contexte, enjeu, but d'équipe, distinction sélection et moment live. |
| https://www.youtube.com/watch?v=sJCVITrEOZA | 10:05–13:42 marché spécifique, exemple hypothétique PSG–Metz; BTTS évoqué parmi les options. |
| https://www.youtube.com/watch?v=_KuVBp0FZDE | 14:14–20:19 synthèse complète; référence, caractère, fragilité; 9:17–10:00 spécialisation des marchés. |
| https://www.youtube.com/watch?v=kdXIvI4WO2Q | 2:12–7:59 analyse Albirex–Imabari; 15:15–20:29 analyse adversaire et synthèse. |
| https://www.youtube.com/watch?v=zcEkOx9gOEo | 12:29–15:38 présélection, référence, analyse et processus; témoignage non audité. |
| https://www.youtube.com/watch?v=fXIVVpjZxfs | 9:32, 12:25–12:48 filtrage et interprétation des données; témoignage non audité. |
| https://www.youtube.com/watch?v=SkE5NHbV4hs | 4:20–7:03 Toulouse, écart au sein des dominos et référence; 9:07–15:10 réaction défensive adverse. |
| https://www.youtube.com/watch?v=c9fAtPsOlms | Témoignage / démarche; aucun nouveau critère quantitatif identifié par l'extraction. |
| https://www.youtube.com/watch?v=1MnWHvFXmoo | 4:45–6:09 Raja, confirmation de référence; 13:21–17:18 vulnérabilité, cartons rouges et conservation du score. |
| https://www.youtube.com/watch?v=1ytYkmj2Hxo | 12:30–16:37 contexte, adversaires accessibles et analyse du but d'équipe en groupe international (hors protocole ligues). |
| https://www.youtube.com/watch?v=7obRjhqhMlI | 10:47–17:39 distinguer les marchés et les étapes de l'analyse. |
| https://www.youtube.com/watch?v=tvCK9Ilb1Xg | 11:00–13:51 distinguer victoire/défaite et but; 24:40–33:37 scénarios et souplesse hors cadre. |
| https://www.youtube.com/watch?v=Wpsgx5TqKcM | 10:27–13:53 enjeu/disparité; 14:43–18:36 fragilité adverse; 18:44–20:40 réaction de l'équipe cible. |
| https://www.youtube.com/watch?v=1Mm0HdRc9lo | 6:50–13:40 trois étapes de fragilité : signal, confirmation, confrontation. |
| https://www.youtube.com/watch?v=dvsy0G6Rqeg | 2:11–4:47 Tammeka/Harju, contexte des buts; 7:37–10:59 potentiel de but même pour équipe en difficulté. |

Les transcriptions automatiques déforment parfois les noms et termes; les exemples doivent être vérifiés indépendamment avant toute utilisation comme données de match. Aucun gain affiché dans les vidéos n'a été vérifié. Aucun changement de code, registre ou données n'est effectué par cette note.
