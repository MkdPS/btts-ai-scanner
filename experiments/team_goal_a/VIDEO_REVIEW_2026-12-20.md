# Revue documentaire des 17 vidéos publiques — 20 décembre 2026

**Statut :** recherche et spécification, pas un nouveau modèle validé. Corpus initial : 15 transcriptions horodatées YouTube en français (2 702 segments, environ 340 minutes) accessibles. Analyse par extraction ciblée et lecture des passages pertinents, pas d'écoute directe ni d'audit des résultats commerciaux. Les titres annonçant des gains ou une certitude ne sont pas des preuves statistiques. Les exemples des vidéos ne sont pas un échantillon de validation indépendant.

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


## Complément — deux vidéos supplémentaires (20 décembre 2026)

**Corpus total : 17 vidéos publiques**, environ 379 minutes. Deux transcriptions automatiques intégralement lues en complément des extractions précédentes (304 segments supplémentaires); pas d'écoute directe. Les exemples ci-dessous reflètent le récit du formateur, non une vérification indépendante des feuilles de match.

### Vidéo 16 — [Analyse en début de saison, avec peu de statistiques](https://www.youtube.com/watch?v=mk6QtSvoqQE)

- **1:22–3:28, Alavés–Atlético Madrid :** disparité structurelle et retard sur l'objectif habituel, même après seulement deux journées. Enjeu apprécié relativement au projet du club, à ses concurrents et à la menace de perdre des places, et non au seul rang actuel.
- **3:37–6:51 :** Alavés a concédé à domicile contre Levante, jugé moins fort que l'Atlético. L'Atlético avait marqué lors de ses deux premiers matchs malgré un nul et une défaite. Le choix du marché but d'équipe est distinct de la victoire. Il s'agit de preuves contextuelles, pas d'une récurrence statistiquement établie sur deux observations.
- **9:52–10:39 :** le formateur rapporte un 1–1 avec ouverture du score de l'Atlético à la 7e minute, sans pari effectivement pris, faute de cote atteinte. Distinguer une prévision d'événement réussie d'un pari réellement exécuté (le second n'a pas eu lieu dans cet exemple).
- **Protocole proposé :** ajouter une branche expérimentale « début de saison », avec antécédents de championnat des saisons précédentes, historique de niveau connu avant le match, continuité/ changements d'effectif si sources fiables, effectifs d'échantillons séparés et estimation prudente (rétrécissement vers taux de ligue / équipe documenté). Ne pas transformer une observation unique en preuve de fragilité récurrente. Comparer les journées 1–5 et les suivantes hors échantillon, conserver A stricte, refuser les dossiers insuffisants. Les bornes 1–5 et le rétrécissement sont des hypothèses techniques, non des seuils donnés par le formateur.

### Vidéo 17 — [Analyse BTTS, Villarreal–Gérone](https://www.youtube.com/watch?v=at9y-CbFO20)

**Élément nouveau confirmé :** cette vidéo traite expressément des deux équipes qui marquent. Elle complète la revue initiale, où le transfert des signaux au BTTS n'était qu'une hypothèse.

- **1:11–3:20 :** vérifier séparément les résultats et buts pour chaque équipe; le favori est mal en point mais son adversaire, en réussite offensive, concède aussi face à des équipes moins fortes.
- **3:29–5:38 :** statut habituel et situation actuelle distincts. Le favori historique Villarreal est en retard sur son objectif européen et proche de la zone rouge; Gérone affiche une forme supérieure. Le formateur interprète une pression asymétrique et des espaces possibles. Cette interprétation est une hypothèse contextuelle, aucun état psychologique ni espace tactique ne doit être inféré comme fait à partir du classement seul.
- **5:45–10:34 :** contre-performance à l'extérieur puis retour du favori à domicile; buts concédés face à diverses équipes, dont des adversaires eux-mêmes peu performants; ouverture du score adverse, réaction, puis parfois but décisif encaissé; timing tardif de certains buts du favori. Ne pas traiter des buts tardifs comme preuve causale d'une faiblesse.
- **11:10–13:46 :** capacité de l'outsider à marquer face à des équipes comparables/supérieures, réagir après avoir été mené et reprendre l'avantage. Le formateur accorde moins de poids aux buts sur penalty lorsqu'il apprécie la capacité à marquer dans le jeu; calculer buts officiels et buts hors penalty séparément, sans enlever les penalties au résultat du marché. Les CSC doivent aussi être distingués des buts offensifs produits. 
- **13:46–16:06 :** Gérone concède également, y compris en menant largement; Villarreal possède un enjeu et concède; la sélection BTTS exige quatre confirmations (attaque du favori, défense friable de l'outsider, attaque de l'outsider, défense friable du favori) plus disparité/enjeu. Le cas illustre un favori structurel à domicile et une contre-performance extérieure, et non une preuve que le cadre LDEM strict déjà retenu (favori TOP1/2 extérieur) doit être changé.
- **17:07–18:24 :** résultat positif rapporté; le formateur sépare qualité de l'analyse et décision de mise selon la cote. Un exemple choisi ne prouve ni l'efficacité globale ni la rentabilité. Ne pas importer son seuil de cote dans le scanner sans validation.

### Traduction en variables vérifiables — version expérimentale uniquement

| Signal | +0,5 équipe | BTTS/LDEM |
|---|---|---|
| Niveau de long terme et statut actuel | Disparité documentée sur 4/5 saisons; conserver TOP1–4 domicile, TOP1/2 extérieur | Mesurer structure vs forme actuelle des deux équipes; garder LDEM existante |
| Attaque face à opposition comparable | Référence et fréquence de buts, fenêtre préfixée | Références A et B indépendantes, à domicile/extérieur |
| Faiblesses défensives | Concessions répétées de l'adversaire et qualité offensive de ses précédents adversaires connue avant leurs rencontres | Deux fragilités indépendantes; forme offensive des précédents adversaires, pas seulement statut |
| Réaction et scénario | But après avoir été mené, ouverture, reprise d'avantage | Les quatre directions restent nécessaires; mesurer réactions et conservation du score pour chaque club |
| Type de but | Fréquences de buts officiels et hors penalty/CSC séparées si vérifiables | Idem, sans modifier la règle de règlement BTTS |
| Enjeu / classement | Enjeu daté, retard sur projet ou statut, places accessibles et menaces | Pression sur le favori et état de l'outsider, hypothèses testées séparément |
| Début de saison | Cohorte à faible effectif, données antérieures datées; prudence accrue | Même restriction et couverture, pas de dérogation automatique |

Ajouter un test prospectif BTTS **concordance à quatre branches** confronté au modèle actuel et au LDEM initial; ne pas relâcher les règles LDEM par analogie avec une seule vidéo. Tester une variante distincte avec favori à domicile si le protocole est préenregistré. Comparer taux constaté, nombre de sélections, couverture, calibration (s'il existe une probabilité), incertitude et résultats par ligue, lieu, niveau et mois de saison. Pour +0,5, séparer marqueur ≥1 au match entier et en première période, sans conditionner au résultat final. Distinguer sélection pré-match de mise effectivement possible : ne jamais compter un pari non exécuté comme gain réel. Aucune modification du moteur, des seuils, du registre de sélections ou des historiques archiviés dans cette mise à jour documentaire.


## Complément : découverte de la chaîne et trois vidéos supplémentaires (20 décembre 2026)

Chaîne publique : https://www.youtube.com/@parissportifsacademy44/videos ; catalogue observé : 123 vidéos, 34,5 k abonnés. Trois retranscriptions publiques supplémentaires lues (19 min 58 s au total). Corpus de recherche cumulé : 20 vidéos, environ 399 minutes. Transcriptions automatiques parfois imprécises ; pas d'écoute directe, ni d'audit indépendant des résultats revendiqués.

- [I-z5UXOXeoY](https://www.youtube.com/watch?v=I-z5UXOXeoY), 5:34. 1:48–3:08 : ne pas confondre championnat réputé offensif et pertinence d'un match particulier. 4:10–5:10 : commencer par établir la vulnérabilité défensive du favori, puis examiner l'outsider. Ce n'est pas une garantie de but.
- [mBpLfvl3uks](https://www.youtube.com/watch?v=mBpLfvl3uks), 7:26. 2:47–4:07 : deux vérifications distinctes, vulnérabilité du favori et aptitude de l'outsider à marquer ; la bonne forme brute de l'outsider ne suffit pas. 4:07–6:54 : références contre adversaires comparables ou supérieurs, dont réaction après ouverture du score adverse ; exemple hypothétique Bilbao–Atlético. Ne pas traiter les exemples imaginés comme des matchs historiques. Distinguer réaction avec un but ultérieur et égalisation.
- [MxafAFHZ7CM](https://www.youtube.com/watch?v=MxafAFHZ7CM), 6:58. 0:14–3:32 : ne pas exclure une ligue uniquement pour sa réputation ni assimiler renommée d'un club et résultat. 3:41–6:27 : concept de frustration accumulée après plusieurs mauvais résultats, puis opposition à portée. Le formateur mentionne une spécificité du +0,5 sans l'expliquer ici ; aucun nouveau critère formel déduit. 

### Conséquences expérimentales

- LDEM : confirmer séparément les quatre branches déjà prévues. Priorité documentaire à la défense du favori et aux références offensives de l'outsider. Enregistrer effectifs et fenêtres des références comparables, lieu, et séquence des buts quand les événements sont exhaustifs. Une absence de données n'est ni un échec ni une validation.
- +0,5 : tester la longueur de la série de contre-performances (1, 2, 3+) **comme variable contextuelle**, sans remplacer le critère obligatoire de version A ni assouplir les conditions TOP/lieu/enjeu/disparité. Mesurer par cohorte contre une sélection de référence prédéfinie, en données connues avant le match. La motivation subjective ne peut être présentée comme une mesure observée.
- Couverture : conserver les championnats disposant d'historiques gratuits, complets et vérifiés ; pas de restriction sur la réputation offensive. Comparer les résultats par ligue, avec tailles d'échantillon et incertitude.
- Aucun changement des règles actives, seuils, données ni moteur dans ce complément. Les déclarations commerciales des vidéos ne démontrent ni rentabilité ni certitude. Prochaine étape : vérifier la disponibilité et la qualité des références historiques, puis évaluer les signaux ajoutés sur un échantillon indépendant.
