# Journal, simulateur et trading de marché

Cette phase ajoute quatre briques en mode prudent :

1. Journal enrichi : cote d'entrée, mises et P&L restent inconnus tant qu'ils ne sont pas réellement enregistrés. Les snapshots live sont conservés comme observations distinctes, jamais assimilées à une cote d'entrée.
2. Simulateur Back/Lay : calcul théorique d'une couverture intégrale et du P&L après commission indicative. Il ne place aucun ordre.
3. GO / NO GO : contrôle explicable du seuil, de la qualité des données, des alertes et contradictions. Un GO n'est pas une prédiction certaine.
4. Mouvements de marché : contrat de données prévu pour meilleure offre Back/Lay, profondeur, volume échangé et dernier prix traité.

## Limites d'intégration
- Le registre actuel ne contient pas systématiquement de cote d'entrée ni de mise ; aucun ROI n'est donc calculé pour les sélections concernées.
- La connexion Betfair n'est pas activée : il faut une application key et des autorisations adaptées. Le panneau indique explicitement « non connecté » plutôt que d'afficher des prix fictifs.
- Le simulateur suppose que les deux jambes sont entièrement exécutées au prix demandé. Il ne modélise pas encore la file d'attente, la liquidité réelle, le slippage ou les délais.
- Aucun placement d'ordre réel n'est exposé.
- Le panneau est une aide à l'analyse et non une recommandation de pari.
