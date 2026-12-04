# Merchant Pay Crédit : le score de crédit des commerçants

Module complémentaire de Merchant Pay (challenge FINOVIA – ENSM × SATIM). Il transforme les paiements électroniques d'un commerçant en une **probabilité d'obtenir un crédit** (score de confiance sur 100), calculée en un clic, expliquée par les données utilisées et accompagnée de conseils, que la banque peut utiliser pour décider d'un financement. Il est intégré au site (espace commerçant, espace banque, page d'accueil) et commercialisé par **abonnement mensuel**.

## 1. En bref

| Point | Merchant Pay Crédit |
|---|---|
| Problème | Beaucoup de commerçants n'ont pas d'historique de prêts : la banque ne sait pas les évaluer et refuse, ou demande des garanties qu'ils n'ont pas. |
| Idée | Leurs encaissements par carte CIB, Edahabia, mobile, sans contact et en ligne racontent pourtant la solidité de leur activité, jour après jour. |
| Ce que fait Merchant Pay | 20 indicateurs calculés sur 5 mois de paiements, comparés à la catégorie et corrigés de la saison ; un modèle d'apprentissage automatique donne la probabilité que l'activité reste saine dans les deux mois suivants. Score = 100 × probabilité. |
| Résultat sur des commerçants jamais vus | 86,7 % de bonnes décisions, précision 84,6 %, rappel 89,2 %, AUC 0,925 (75 commerçants de test). |
| Garde-fous | Pas de score avant 30 jours de paiements, score provisoire avant 90 jours, auto-transactions repérées (21 commerçants sur 22 dans le jeu augmenté, 1 fausse alerte sur 278 autres), comparaison à la catégorie, la banque décide toujours. |
| Offre | Essai gratuit 30 jours, puis **2 900 DA HT par mois**, sans engagement (prix de lancement réglable). Banques et SATIM : sur devis. |
| Dans le site | Commerçant : page « Score crédit » avec le bouton **« Calculer ma probabilité d'obtenir un crédit »** (résultat, pourquoi, conseils, données utilisées, méthode K-Means, historique des calculs), abonnement dans « Mon commerce », dossier imprimable. Banque : page « Crédit » (portefeuille, demandes, fiche du modèle). Accueil : section « Offres », chapitre 7 de la vidéo. |

## 2. Pourquoi un score de crédit dans Merchant Pay

**Pour les commerçants.** Le score leur donne un accès au financement fondé sur ce qu'ils font vraiment (vendre, encaisser), et non sur des garanties. Surtout, il est **actionnable** : chaque point qui manque est relié à un levier concret (« +11 pts en ouvrant plus de jours », « réduisez les refus : vérifiez la connexion du TPE »), avec un simulateur pour voir l'effet d'une amélioration. Le dossier imprimable leur évite de reconstituer leur activité à la main pour la banque.

**Pour les banques.** Un portefeuille de commerçants noté chaque jour, à partir de flux que la banque ne voit pas en entier (le commerçant peut encaisser sur plusieurs canaux). Les demandes de financement arrivent avec le score, l'avis du modèle et les garde-fous déclenchés ; la décision (accord ou refus motivé) est tracée au journal d'audit et notifiée par e-mail. La banque garde la main : le score éclaire, il ne décide pas.

**Pour SATIM.** C'est le levier d'adoption le plus direct : **plus un commerçant encaisse électroniquement, plus son dossier est solide**. Le score récompense exactement ce que SATIM cherche à développer (acceptation des cartes CIB et Edahabia, paiement mobile et sans contact, moins de refus techniques). Il crée aussi un service à valeur ajoutée sur l'interbancaire, que SATIM peut proposer aux banques membres du réseau.

## 3. Limites et garde-fous

| Limite | Risque | Garde-fou dans Merchant Pay | Où |
|---|---|---|---|
| **Pas de visibilité sur le cash** | Un commerçant qui encaisse surtout en espèces paraît plus petit qu'il n'est. | Le score compare chaque commerçant aux autres commerces de **sa catégorie** (un épicier n'est pas jugé comme un site de voyage) ; il est présenté comme un score des paiements électroniques, jamais comme un bilan ; le commerçant voit que « plus vous encaissez par carte et par mobile, plus il vous représente fidèlement » ; la banque décide avec ses propres pièces. Piste : déclaration des espèces et relevés bancaires (section 12). | `features.py` (indicateurs relatifs), page « À savoir », dossier imprimable |
| **Biais de saisonnalité** | Un restaurant en août ou une agence de voyage hors saison seraient pénalisés à tort ; un pic de l'Aïd gonflerait un score. | Indice saisonnier **par catégorie et par semaine** : les tendances et la régularité sont calculées sur des encaissements corrigés de la saison ; l'évolution des 30 derniers jours est comparée à celle de la catégorie sur la même période ; la fenêtre de 5 mois couvre l'été, l'Aïd el-Adha et la rentrée. | `features.py` (`Reference.stats`, `saison`, `ratio_30j`) |
| **Fraude par auto-transaction** | Un commerçant se paie lui-même (montants ronds répétés, souvent la nuit) pour gonfler son activité juste avant une demande. | Deux indicateurs dédiés, comparés à la catégorie : **part de montants ronds** et **part de paiements entre 0 h et 6 h** ; au-delà de +12 points (ronds) ou +8 points (nuit), l'avis devient « **à vérifier par un conseiller** », quel que soit le score. Le modèle a aussi appris ces signaux : 22 commerçants « gonflement » dans le jeu, 0 % notés favorables, 21 signalés par les garde-fous. La concentration sur quelques très grosses journées est un autre indicateur. | `service.py` (`_guards`, seuils `ROUND_ALERT`, `NIGHT_ALERT`) |
| **Démarrage à froid** | Un nouveau commerçant n'a pas d'historique : un score sur 3 semaines serait du bruit. | **Pas de score avant 30 jours** (« revenez dans n jours ») ; **score provisoire** avant 90 jours ou 40 transactions, signalé partout (bandeau, pastille, dossier) ; l'ancienneté est un indicateur du modèle ; la fenêtre de calcul commence à la première transaction ; deux profils « nouveau commerçant » (sain et fragile) dans l'entraînement. | `service.py` (`MIN_DAYS`, `FULL_DAYS`, `MIN_TX`) |
| Biais entre secteurs | Les secteurs à petit panier ou à fort taux de refus seraient toujours mal notés. | Toutes les grandeurs (encaissé, jours actifs, rejets, panier, montants ronds, nuit) sont **relatives à la catégorie** ; contrôle du score moyen par catégorie dans l'espace banque. | `features.py`, page « Crédit » |
| Boîte noire | Un refus sans explication est inacceptable pour le commerçant comme pour la banque. | Chaque score vient avec **ses leviers** (points gagnés si l'indicateur rejoignait les commerces favorables), **ses atouts** (points perdus s'il tombait au niveau des commerces défavorables) et ses points de vigilance ; un simulateur ; la fiche du modèle (données, étiquette, comparaison, test, importances, contrôle par profil) est publique côté banque. | `service.py` (`_explain`, `simulate`, `model_card`) |
| Dérive du modèle | Les comportements changent (nouveaux canaux, crise, inflation). | Version et date d'entraînement affichées ; réentraînement en une commande ; reconstruction automatique si le fichier du modèle manque ou vient d'une autre version de scikit-learn. | `train.py`, `service.artifact()` |
| Données personnelles | Données financières d'un commerçant identifié. | Traitement au titre de la loi 18-07 (consentement à l'inscription), score visible seulement par le commerçant et par l'espace administrateur (banque ou SATIM), abonnement résiliable, paiement simulé dans la démonstration (aucune donnée de carte demandée). | `routers/credit.py` |

## 4. Architecture

```
Paiements du commerçant (table transactions, 7 colonnes du cahier des charges)
   │
   ▼
features.py : 20 indicateurs par merchant_id sur les 153 derniers jours,
   │          relatifs à la catégorie et corrigés de la saison
   ▼
models/credit_model.pkl : forêt aléatoire calibrée → probabilité p
   │
   ▼
service.py : score = round(100 × p) ; avis (favorable ≥ 50, défavorable,
   │         à vérifier) ; tranche ; fiabilité ; leviers, atouts, vigilance ;
   │         historique mensuel ; simulation ; financement ; cache
   ▼
routers/credit.py : /api/credit, /api/credit/simulation, /api/credit/demandes,
   │                /api/abonnement, /api/admin/credit (portefeuille, demandes,
   │                fiche du modèle), décision de la banque + e-mail
   ▼
Interface : « Score crédit » et dossier imprimable (commerçant), abonnement
            dans « Mon commerce », « Crédit » (banque), « Offres » (accueil)
```

**Entraînement hors ligne** (`python scripts/credit_scoring.py`) : jeu augmenté → profils par commerçant → étiquette K-Means → comparaison de 4 modèles → calibration → test → export du `.pkl` et du rapport JSON. **Service en ligne** : le serveur charge le `.pkl` au démarrage (en arrière-plan), calcule les indicateurs à la volée sur les vraies transactions du commerçant et les met en cache tant qu'aucune transaction n'est ajoutée.

**Conception temporelle (pas de fuite d'information).** Les indicateurs d'entraînement sont calculés du 1er mai au 30 septembre 2026 (fenêtre d'observation), l'étiquette du 1er octobre au 22 novembre (fenêtre de performance). Le modèle apprend donc à **prévoir** la santé future d'un commerçant à partir de son passé, sans voir la période qu'il doit prédire. En service, la fenêtre glisse : les 153 jours qui précèdent la date de référence.

## 5. Jeu de données augmenté (CSV)

`data/credit/transactions_credit.csv` : **435 625 transactions** de **300 commerçants fictifs**, du 1er mai au 22 novembre 2026 (la période du jeu officiel), avec **exactement les 7 colonnes** du cahier des charges, **triées chronologiquement** :

| transaction_id | merchant_id | transaction_date | amount | payment_channel | transaction_status | merchant_category |
|---|---|---|---|---|---|---|
| TXN-60000001 | MER-5363 | 2026-05-01 00:05:00 | 8913.50 | Contactless / NFC | Accepted | Food & Dining |
| TXN-60000002 | MER-4969 | 2026-05-01 00:29:00 | 3957.05 | TPE / POS Terminal | Accepted | Groceries & Supermarkets |

**Réalisme.** Les montants, les statuts par canal, le mix des canaux, les horaires et le calendrier algérien (Aïd el-Adha, rentrée, jours fériés, week-end vendredi-samedi) reprennent le générateur calibré sur le jeu officiel FINOVIA. Répartition obtenue : Accepted 79 %, Declined 10 %, Cancelled 6 %, Refunded 5 % ; TPE 44 %, application mobile 21 %, e-commerce CIB / Edahabia 17 %, sans contact 14 %, virement 3 %. Les identifiants (`TXN-6…`, `MER-…`) ne recoupent ni le jeu officiel ni les commerçants de l'application.

**Équilibre : 150 profils réguliers, 150 profils fragiles.**

| Famille | Profil | Commerçants | Ce qui se passe |
|---|---|---|---|
| Régulier | Stable | 82 | activité constante, rejets normaux |
| Régulier | En croissance | 38 | +25 % à +70 % sur la période |
| Régulier | Saisonnier | 15 | vagues saisonnières, mais sain sur l'année |
| Régulier | Nouveau, sain | 15 | démarre entre juillet et août, monte en charge |
| Fragile | En déclin | 53 | volume en baisse, fermetures et rejets en hausse |
| Fragile | Irrégulier | 38 | marche aléatoire, trous de plusieurs jours |
| Fragile | Beaucoup de rejets | 22 | terminal ou connexion défaillants |
| Fragile | Nouveau, fragile | 15 | démarre et peine |
| Fragile | Auto-transactions | 22 | montants ronds, souvent la nuit, juste avant l'analyse, puis effondrement |

Pour que le problème ne soit pas trivial, le profil ne donne pas mécaniquement l'étiquette : 15 % des réguliers subissent un choc en octobre (travaux, panne, concurrent), 20 % des commerçants en déclin ou irréguliers se redressent, 30 % des commerçants à rejets règlent leur problème de terminal, et 20 % des réguliers ont un peu plus de rejets. Le fichier `profils_generation.csv` garde le profil de chaque commerçant (pour le contrôle, jamais donné au modèle).

## 6. Variable résultat sans données de remboursement : K-Means

Sans historique de prêts remboursés ou non, l'étiquette `credit_accorde` est construite **objectivement**, sans règle écrite à la main :

1. Pour chaque commerçant, trois indicateurs agrégés sur la **fenêtre de performance** (1er octobre – 22 novembre) : **chiffre d'affaires accepté** (log du mensuel, relatif à la médiane de la catégorie), **jours actifs** (part des jours avec au moins une vente, relative à la catégorie) et **taux de rejet** (relatif à la catégorie).
2. Centrage-réduction, puis **K-Means à 2 groupes** (25 initialisations, graine fixe).
3. Le groupe « sain » est celui dont le centre a le meilleur bilan (encaissé + jours actifs − rejets). Centres obtenus (en écarts-types) : sain (+0,52 ; +0,09 ; −0,02), fragile (−1,02 ; −0,25 ; +0,09).
4. **Partage exact 50 / 50** : les commerçants sont classés par leur marge (distance au centre fragile − distance au centre sain) ; la moitié la plus proche du groupe sain reçoit `credit_accorde = 1`. Le K-Means brut plaçait 166 commerçants dans le groupe sain : l'étiquette finale reprend ses groupes pour **94,7 %** des commerçants.
5. **Une seule étiquette par merchant_id** : `data/credit/etiquettes_credit.csv` (300 lignes, 150 fois 1 et 150 fois 0, avec les trois indicateurs, le groupe K-Means et la marge). `python -m app.credit joindre` écrit les transactions avec leur étiquette (`transactions_credit_etiquetees.csv`), jointure vérifiée « plusieurs pour un ».

## 7. Les 20 indicateurs (regroupement par merchant_id)

| Indicateur | Mesure | Comparé à la catégorie |
|---|---|---|
| Encaissé accepté par mois | log de l'encaissé mensuel / médiane de la catégorie | oui |
| Jours d'activité par mois | part des jours avec au moins une vente acceptée | oui |
| Taux de rejet (5 mois) | part des paiements refusés | oui |
| Paiements remboursés, annulés | part des remboursements, des annulations | non |
| Panier moyen | log du panier / panier médian de la catégorie | oui |
| Tendance hebdomadaire | pente des encaissements hebdomadaires corrigés de la saison | saison |
| Variations d'une semaine à l'autre | coefficient de variation des semaines corrigées | saison |
| Semaines normales | part des semaines à au moins la moitié de la semaine médiane | saison |
| Plus longue période sans vente | jours consécutifs sans paiement accepté | non |
| Canaux de paiement utilisés | diversité (1 − somme des parts au carré) | non |
| Paiements mobile, sans contact et en ligne | part des paiements digitaux | non |
| Évolution des rejets | rejets du dernier tiers − rejets du premier tiers | non |
| Meilleure journée / journée normale | log du meilleur jour / jour médian | non |
| Montants ronds | part de montants ronds − part de la catégorie | oui |
| Paiements entre 0 h et 6 h | part de paiements de nuit − part de la catégorie | oui |
| Évolution des 30 derniers jours | 30 derniers jours / 60 précédents, moins l'évolution de la catégorie | oui |
| Rejets des 30 derniers jours | taux de rejet récent − celui de la catégorie | oui |
| Jours actifs des 30 derniers jours | part de jours actifs récente − celle de la catégorie | oui |
| Historique de paiements | jours depuis la première transaction (fenêtre) | non |

Les références de catégorie sont calculées sur une **population de référence** (le jeu augmenté) conservée dans le `.pkl` : un commerçant est toujours comparé aux mêmes repères, en entraînement comme en service.

## 8. Modèles, entraînement et évaluation

Les 300 profils sont séparés en 225 commerçants d'entraînement et **75 de test** (stratifié, jamais vus). Quatre modèles sont comparés en **validation croisée stratifiée à 5 plis** sur l'entraînement :

| Modèle | AUC | Exactitude | F1 | Brier |
|---|---|---|---|---|
| Régression logistique | 0,947 ± 0,018 | 90,2 % | 0,904 | 0,078 |
| **Forêt aléatoire (Random Forest)**, retenue | **0,952 ± 0,009** | 92,0 % | 0,918 | 0,075 |
| Gradient boosting (HistGradientBoosting) | 0,947 ± 0,021 | 91,1 % | 0,911 | 0,078 |
| Extra Trees | 0,941 ± 0,019 | 92,9 % | 0,927 | 0,076 |

La forêt aléatoire (400 arbres, 2 commerçants au moins par feuille) a la meilleure AUC et la plus faible variance entre plis. Elle est **calibrée** (méthode sigmoïde, validation croisée à 5 plis) pour que la probabilité soit fiable : un score de 80 signifie bien « environ 8 chances sur 10 ». Elle est ensuite réentraînée sur les 300 commerçants et exportée.

**Test sur les 75 commerçants jamais vus** : exactitude **86,7 %**, précision **84,6 %**, rappel **89,2 %**, F1 0,868, AUC **0,925**, Brier 0,103. Matrice de confusion : 33 accords justes, 32 refus justes, 6 accords à tort, 4 refus à tort.

**Indicateurs les plus utiles** (baisse d'AUC quand on mélange l'indicateur) : jours d'activité par mois, encaissé accepté par mois, jours actifs des 30 derniers jours, rejets des 30 derniers jours, évolution des rejets, taux de rejet, montants ronds, paiements de nuit.

**Contrôle par profil** (prédictions hors échantillon, validation croisée sur les 300 commerçants : 90,0 % de bonnes décisions, AUC 0,943) :

| Profil | Avis favorables | Score moyen | Signalés par les garde-fous |
|---|---|---|---|
| Stable | 92 % | 84 | 0 |
| En croissance | 95 % | 91 | 0 |
| Saisonnier | 80 % | 75 | 0 |
| Nouveau, sain | 93 % | 79 | 0 |
| En déclin | 9 % | 16 | 0 |
| Irrégulier | 11 % | 10 | 0 |
| Beaucoup de rejets | 14 % | 22 | 0 |
| Nouveau, fragile | 7 % | 21 | 1 |
| Auto-transactions | **0 %** | 17 | **21 sur 22** |

Les profils saisonniers sont bien notés (80 % favorables) : la correction saisonnière fonctionne. Les erreurs restantes sont surtout des commerçants dont la trajectoire a changé (choc en octobre, redressement), ce que l'historique ne pouvait pas encore montrer.

## 9. Du score à la décision

- **Score** = round(100 × p). **Avis** : favorable (crédit accordé) à partir de 50, défavorable en dessous, « à vérifier par un conseiller » si un garde-fou anti-fraude se déclenche (quel que soit le score).
- **Tranches** : très favorable (80 et plus), favorable (60 à 79), à étudier (40 à 59), défavorable (moins de 40).
- **Fiabilité** : élevée ; provisoire (moins de 90 jours ou moins de 40 transactions) ; faible ou pas de score (moins de 30 jours).
- **Leviers** : pour chaque indicateur que le commerçant peut améliorer dans le bon sens, le modèle recalcule le score avec la valeur médiane des commerces favorables ; on affiche les points gagnés (2 au moins, 4 leviers au plus), avec un conseil concret. **Atouts** : points perdus si l'indicateur tombait au niveau médian des commerces défavorables. **Vigilance** : écarts notables qui pèsent encore peu.
- **Simulation** : le commerçant fait varier son taux de rejet, ses jours d'activité et l'évolution de ses encaissements ; le serveur recalcule les indicateurs et le modèle donne le nouveau score.
- **Historique** : score à la fin de chacun des 6 derniers mois (point creux s'il était provisoire).
- **Financement indicatif** (avis favorable seulement) : multiple de l'encaissé mensuel des 3 derniers mois, croissant avec le score, remboursé par 10 % des encaissements électroniques (durée indicative en mois). La banque fixe le montant, la durée et le coût.

## 10. Intégration dans le site

| Où | Ce qu'on y fait |
|---|---|
| Espace commerçant → **Score crédit** (badge « Nouveau ») | Sans abonnement : l'offre (bénéfices, prix, essai gratuit, comment le score est calculé, métriques du modèle). Avec : le bouton **« Calculer ma probabilité d'obtenir un crédit »** (voir 10.1), puis la probabilité et `credit_accorde = 1/0`, **pourquoi ce résultat**, **nos conseils**, **les données utilisées**, **comment `credit_accorde` est obtenu**, simulateur, financement indicatif, **demande de financement** et suivi des réponses, évolution mensuelle et **historique des calculs**, limites. Bouton **« Résumé »** : le résultat raconté en quelques phrases, dans la langue de l'interface, à lire ou à écouter. |
| **Mon commerce → Abonnement** | Statut (essai, actif, résilié), prix, fin d'essai, prochain prélèvement, échéances payées ; essai, souscription (confirmation), résiliation (accès conservé jusqu'à la fin de la période). |
| **Dossier de crédit** (`/impression/credit`) | Document à imprimer ou enregistrer en PDF pour la banque : identité, score, avis, chiffres, indicateurs, évolution, leviers et atouts, cadre réservé à la banque. |
| Espace banque → **Crédit** | Commerçants notés, score moyen, avis, à vérifier ou provisoires, abonnés et revenu mensuel récurrent ; répartition des scores et score moyen par catégorie ; **demandes de financement** (accorder, refuser avec motif obligatoire, e-mail au commerçant, journal d'audit) ; portefeuille filtrable et fiche détaillée ; **fiche du modèle**. |
| Accueil | Section **Offres** (gratuit, Merchant Pay Crédit, banques et SATIM), deux questions dans la FAQ, chapitre 7 de la vidéo. |

### 10.1 Le calcul à la demande

Rien n'est calculé tant que le commerçant ne le demande pas. Un clic sur **« Calculer ma probabilité d'obtenir un crédit »** appelle `POST /api/credit/calcul`, qui, en arrière-plan :

1. **collecte** les transactions de la fenêtre d'observation (les 5 derniers mois, ou depuis le premier paiement si l'historique est plus court) : nombre, statuts (acceptées, refusées, annulées, remboursées), canaux, jours avec ventes, encaissé accepté ;
2. **agrège** ces transactions en **les 20 indicateurs utilisés à l'entraînement** (section 7), exactement avec le même code (`features.py`) ;
3. les **normalise** par rapport aux 300 commerces de référence et à ceux de la même catégorie ;
4. applique le **modèle calibré** : probabilité que `credit_accorde` vaille 1, score = 100 × probabilité.

L'écran montre ces quatre étapes avec les vrais chiffres lus (« 2 055 transactions du 23/06 au 22/11 », « comparé à 300 commerces de référence, dont 62 en Restauration »), puis :

| Section | Contenu |
|---|---|
| Résultat | Probabilité (cadran), avis, `credit_accorde = 1` ou `0`, date du calcul, nombre de transactions et période ; « recalculer » quand de nouvelles transactions sont arrivées. |
| Pourquoi ce résultat ? | Une phrase d'explication, puis ce qui freine et ce qui soutient la probabilité, en points (explication contrefactuelle : le score si un indicateur rejoignait l'autre profil, les autres restant identiques). |
| Nos conseils | Adaptés au niveau : **sous 50 %**, un plan ordonné par gain (« en rejoignant le niveau des commerces favorables sur ces 3 points, votre probabilité passerait de 6 % à environ 41 % », chaque point avec sa valeur actuelle, l'objectif et un conseil concret) ; **entre 50 et 60 %**, consolider ; **au-delà**, ce qu'il faut préserver et surveiller ; plus les conseils liés à un résultat provisoire ou à vérifier, au financement et à la simulation. |
| Les données utilisées | Ce que le calcul a lu (période, transactions, statuts, canaux, encaissé, commerces de référence), puis les **20 indicateurs** regroupés en six thèmes : votre valeur, la médiane des commerces « crédit accordé » et celle des commerces « crédit refusé », votre position entre les deux, et le poids de l'indicateur dans le modèle. Les trois critères de l'étiquette K-Means sont signalés. Les contrôles (montants ronds, paiements de nuit) sont jugés au seuil d'alerte. |
| Comment `credit_accorde` est obtenu | Les trois étapes de l'étiquette (agrégation, normalisation et K-Means, attribution 0/1 et fusion) et l'apprentissage du modèle ; le **nuage des 300 commerces de référence** selon deux des trois critères (au choix), colorés par étiquette, les centres des deux groupes, et **« vous »** placé avec vos chiffres actuels (groupe sain ou fragile). Quand ce groupe diffère de la probabilité, l'écran explique pourquoi : le modèle regarde aussi la tendance, la régularité et l'évolution des rejets. |
| Historique | Évolution mensuelle de la probabilité et liste des derniers calculs. |

Chaque calcul est **enregistré** (table `credit_calculs` : date, score, probabilité, étiquette, avis, fiabilité, nombre de transactions et détail complet) : le dossier imprimable reprend le dernier calcul, et la vue globale des activités affiche la dernière probabilité de chaque commerce.

**API** (documentation interactive sur `/docs`) : `GET /api/offre` (public), `GET /api/credit` (offre, abonnement et, avec l'accès, le dernier calcul, la liste des calculs et le nombre de nouvelles transactions depuis), `POST /api/credit/calcul`, `GET /api/credit/segmentation` (nuage K-Means), `POST /api/credit/simulation`, `POST /api/credit/demandes`, `POST /api/credit/demandes/{id}/annuler`, `GET /api/abonnement`, `POST /api/abonnement/essai`, `POST /api/abonnement/souscrire`, `POST /api/abonnement/resilier`, `GET /api/admin/credit`, `GET /api/admin/credit/compteurs`, `GET /api/admin/credit/{merchant_id}`, `POST /api/admin/credit/demandes/{id}/decision`. Sans abonnement, `GET /api/credit` renvoie l'offre seule, et la simulation comme la demande de financement répondent 402 « abonnement requis ».

**Fichiers** : `backend/app/credit/` (`generate.py`, `features.py`, `label.py`, `train.py`, `service.py`, `demo.py`), `backend/app/subscriptions.py`, `backend/app/routers/credit.py`, `backend/scripts/credit_scoring.py`, `data/credit/`, `models/credit_model.pkl` et `credit_report.json`, tests `backend/tests/test_credit.py`, `test_v6.py` et `test_v7.py`.

L'abonnement est celui du **compte** : un commerçant qui gère plusieurs activités (voir la documentation technique) calcule la probabilité de chacune avec le même abonnement ; chaque activité a ses propres calculs, puisqu'elle a ses propres transactions.

**Commandes** (dossier `backend`) :

```bash
python scripts/credit_scoring.py               # tout : jeu augmenté, étiquette K-Means, 4 modèles, test, export .pkl
python scripts/credit_scoring.py --existant    # même chose sur le CSV existant
python -m app.credit joindre                   # transactions + credit_accorde (jointure par merchant_id)
python -m app.credit rapport                   # performances du modèle exporté
```

**Comptes de démonstration du module** (mot de passe `demo1234`) : `mer7305@merchantpay.test` Optique Lumière (score très favorable, financement indicatif), `mer7302@merchantpay.test` Bazar Les Arcades (déclin, défavorable : leviers et simulateur), `mer7301@merchantpay.test` Électroménager Bab Ezzouar (auto-transactions : « à vérifier »), `mer7303@merchantpay.test` Épicerie du Port (48 jours d'historique : provisoire), `mer7304@merchantpay.test` Agence Sahara Voyages (rejets). `mer2535@merchantpay.test` (Restaurant Le Djurdjura) n'a pas d'abonnement : on y voit l'offre et l'essai gratuit.

## 11. Modèle économique

- **Merchant Pay** (suivi des encaissements, alertes, simulateur, assistant) : **gratuit** pour le commerçant. C'est le canal d'acquisition.
- **Merchant Pay Crédit** : **2 900 DA HT par mois**, après **30 jours d'essai gratuit**, sans engagement. C'est environ 0,1 % de l'encaissé mensuel médian des commerces au score favorable du jeu (2,8 millions de DA). Prix et durée d'essai réglables sans toucher au code : `MP_CREDIT_PRIX_DA`, `MP_CREDIT_ESSAI_JOURS`.
- **Banques et SATIM** : offre sur devis (portefeuille noté, demandes, fiche du modèle, garde-fous), par exemple par commerçant noté ou par dossier transmis.
- Pendant l'essai, une souscription démarre le premier prélèvement à la fin de l'essai ; une résiliation garde l'accès jusqu'à la fin de la période payée. Les indicateurs d'abonnement (essais, actifs, revenu mensuel récurrent, échéances encaissées) sont suivis dans l'espace banque.
- Dans la démonstration, **les paiements de l'abonnement sont simulés** : aucune donnée de carte n'est demandée ni stockée. En production, le prélèvement passerait par la plateforme de paiement en ligne CIB / Edahabia.

## 12. Feuille de route

1. **Remplacer l'étiquette K-Means par des remboursements réels** dès que les premiers financements accordés via Merchant Pay sont remboursés (ou non) : réentraînement supervisé, même chaîne, même fiche du modèle.
2. **Mieux voir le cash** : déclaration du chiffre d'affaires en espèces, relevés bancaires (avec consentement), pour compléter les paiements électroniques.
3. **Suivi de la dérive** : distribution des scores et des indicateurs chaque mois, alerte si elle s'écarte de la population de référence, réentraînement programmé.
4. **Audit d'équité** régulier par catégorie et par wilaya ; recours du commerçant auprès d'un conseiller.
5. Validation du modèle par les équipes risques des banques et cadre réglementaire avec la Banque d'Algérie avant toute utilisation dans une décision de crédit réelle.
