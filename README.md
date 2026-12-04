# Merchant Pay

![Hackathon](https://img.shields.io/badge/FINOVIA%20ENSM%20%C3%97%20SATIM-1%C3%A8re%20place-gold)
![Python](https://img.shields.io/badge/Python-FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-Vite-61DAFB?logo=react&logoColor=black)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![Tests](https://img.shields.io/badge/tests-82%20passed-brightgreen)

> 🏆 **1ʳᵉ place** au hackathon **FINOVIA – ENSM**, partenaire **SATIM**.
> Cahier des charges : [`docs/hackathon/`](docs/hackathon/CAHIER_DES_CHARGES_Finovia.docx).

<p align="center">
  <a href="media/demo.mp4"><img src="media/demo_poster.jpg" width="85%" alt="Aperçu du tableau de bord Merchant Pay — cliquer pour la vidéo de démonstration"/></a>
</p>

**Stack :** FastAPI · SQLite · pandas / scikit-learn (score de crédit : forêt aléatoire + K-Means) · React 19 · Vite · Recharts · Leaflet · i18n arabe (RTL) / français / anglais · PWA.

**Sommaire :** [Fonctionnalités](#ce-que-couvre-lapplication) · [Démarrage rapide](#démarrage-rapide) · [Comptes de démonstration](#comptes-de-démonstration) · [Structure du dépôt](#structure-du-dépôt) · [Tests](#tests) · [Documentation](docs/)

**Encaissez. Comprenez. Décidez.**

Plateforme de suivi et de pilotage des encaissements électroniques des commerçants (TPE, CIB/Edahabia, paiement mobile, sans contact, virement).
Challenge FINOVIA – ENSM × SATIM : « Du paiement électronique au pilotage intelligent de l'activité commerciale ».

Merchant Pay ne traite aucun paiement réel : elle exploite des données de paiement fictives pour aider un commerçant à suivre ce qu'il encaisse, à comprendre ce qui change et à décider, et pour aider la banque ou SATIM à valider et accompagner son réseau de commerçants.

## Ce que couvre l'application

| Cahier des charges | Où le trouver |
|---|---|
| Module 1 : compte commerçant | Inscription (formulaire, registre de commerce, consentement loi 18-07, code e-mail) ou **« Continuer avec Google »** (adresse vérifiée, sans code), connexion, **mot de passe oublié**, page « Mon commerce » (informations, **caisses**, objectif et seuils, **charges fixes**, **notifications**, **mot de passe**), tableau de bord |
| Module 2 : transactions | Page « Transactions » : date, montant, canal, **caisse**, statut ; recherche, filtres (période, statut, canal, caisse) ; détail ; export CSV ; **relevé imprimable / PDF** ; identifiants au format officiel `TXN-` + 8 chiffres pour toutes les transactions |
| Module 3 : encaissements | Page « Encaissements » : accepté, rejeté, annulé, remboursé ; par jour, semaine ou mois ; **par caisse** ; comparaison de deux périodes ; synthèse |
| Module 4 : indicateurs de gestion | Page « Indicateurs de gestion » : 17 indicateurs en 4 chapitres, chacun avec valeur, variation, tendance, définition et formule ; pics d'activité (jours, heures, carte de chaleur) |
| Module 5 : alertes et recommandations | Page « Alertes » : les 4 règles demandées + 4 règles complémentaires (dont **trésorerie**) ; **diagnostic des refus** (caisse, en ligne, créneau, fin de mois, gros montants) avec le montant récupérable ; **calendrier des fêtes** ; recommandations justifiées ; alertes **dans l'appli, sur l'appareil et par e-mail** |
| Section 5 : simulateur | Page « Simulateur » : croissance, nouveau volume, encaissements estimés, comparaison avec l'activité actuelle, fourchette réaliste, « combien faut-il vendre ? », **évolution sur 12 mois avec mise en place progressive** |
| Scénario, point 4 | **Baisse d'activité identifiée** : bandeau en tête du tableau de bord, **journées inhabituelles marquées sur la courbe**, alerte détaillée |
| Module complémentaire (innovation) | **Merchant Pay Crédit** : page « Score crédit » avec le bouton **« Calculer ma probabilité d'obtenir un crédit »** (le calcul lit en arrière-plan les données utilisées à l'entraînement), la probabilité et `credit_accorde = 1/0`, **pourquoi**, **nos conseils** chiffrés, **les données utilisées** (20 indicateurs comparés aux commerces « crédit accordé » et « refusé »), **comment l'étiquette K-Means est obtenue** (nuage des 300 commerces de référence et « vous »), simulateur, demande de financement, dossier imprimable, historique des calculs ; abonnement mensuel avec essai gratuit, page « Crédit » de l'espace banque. Jeu augmenté, étiquette K-Means, modèles et garde-fous : [`docs/CREDIT_SCORING.md`](docs/CREDIT_SCORING.md) |
| Plusieurs activités | « Mon commerce » → **« Ajouter une activité »** : un commerçant gère d'autres commerces depuis le même compte. Chaque activité a sa **gestion propre** (tableau de bord, transactions, caisses, alertes, score) et la **vue globale** les additionne (total, part de chacune, évolution, alertes, encaissé mensuel par activité). Formule à 1 900 DA HT par mois et par activité, paiement simulé |
| Résumé en un clic | Bouton **« Résumé »** sur le tableau de bord, le score crédit et la vue globale : un texte court dans la langue choisie (arabe, français, anglais), à lire, **écouter** ou copier |

### Ce qui fait la différence

- **Score de crédit Merchant Pay** : les paiements électroniques deviennent un dossier de crédit. Un clic sur « Calculer ma probabilité d'obtenir un crédit » : le calcul lit les transactions des 5 derniers mois, calcule les 20 indicateurs de l'entraînement et affiche la probabilité (forêt aléatoire calibrée, 86,7 % de bonnes décisions et AUC 0,925 sur des commerçants jamais vus), les données utilisées, pourquoi, et un plan de conseils chiffré (« en corrigeant ces 3 points, vous passeriez de 6 % à 41 % »). La page montre aussi comment l'étiquette `credit_accorde` naît d'une segmentation K-Means. Simulateur, financement indicatif, demande transmise à la banque qui répond par e-mail. Garde-fous contre les auto-transactions, la saisonnalité et les historiques trop courts. Essai 30 jours, puis 2 900 DA HT par mois.
- **Plusieurs activités, une vue globale** : un commerçant qui tient une boutique et un café ajoute son deuxième commerce en un clic ; il passe de l'un à l'autre depuis la barre du haut, et la vue globale additionne tout.
- **Résumé en un clic**, dans la langue choisie, à écouter comme un compte rendu.
- **Assistant Merchant Pay, à l'écrit et à la voix** : le commerçant pose une question comme à un conseiller (« pourquoi mes ventes ont baissé ? », « لماذا انخفضت مبيعاتي؟ », « chhal dkhalt had simana ? »), au clavier ou au micro, et écoute la réponse, en français, en arabe ou en anglais. Les réponses sont calculées sur ses propres chiffres, sans service externe.
- **Plusieurs caisses** : chaque transaction est rattachée à son TPE ou à la vente en ligne ; le diagnostic retrouve la caisse qui pose problème (« caisse 2 : 60 % des refus pour 41 % des paiements, environ 520 865 DA récupérables par mois »).
- **Santé du commerce** : une note sur 100 avec un conseil pour chaque point faible. **Rapport mensuel** prêt à imprimer.
- **Espace administrateur** pour la banque ou SATIM : validation des demandes sur pièce, suspension, création sur place, **carte du réseau par wilaya**, commerçants à accompagner, adoption du paiement mobile et sans contact, **messages** (contact et boîte à idées), journal d'audit.
- **Page d'accueil** avec **animation vidéo de paiement au TPE** en fond, **vidéo de démonstration** des six étapes, de la probabilité de crédit et des activités multiples, qui démarre seule dès qu'elle est visible (chapitres cliquables avec la progression, sous-titres en trois langues, **commentaire à voix haute** à activer d'un clic), **offres** (gratuit, Merchant Pay Crédit, banques et SATIM), « Comment ça marche » en quatre étapes, **questions fréquentes**, **contact** et **carte Google Maps** du siège de SATIM à Chéraga, **membres du réseau de paiement électronique interbancaire** (les 18 établissements et les chiffres publiés par SATIM : 4 044 598 cartes CIB, 1 379 DAB, 51 863 TPE, 516 sites marchands agréés) et un pied de page avec les coordonnées de SATIM (adresse, téléphones, fax, e-mails, LinkedIn, YouTube, Facebook).
- **Boîte à idées** dans l'espace commerçant ; **trois langues** au choix dans un menu à drapeaux (arabe de droite à gauche), **mode clair et sombre**, **ordinateur et téléphone** (menu repliable sur l'accueil).

La documentation technique est dans [`docs/DOCUMENTATION_TECHNIQUE.md`](docs/DOCUMENTATION_TECHNIQUE.md) (version PDF à côté). La vidéo de démonstration est aussi livrée à part, avec sous-titres français incrustés.

## Démarrage rapide

Prérequis : Python 3.10+ et Node.js 18+ (pour compiler l'interface, qui n'est pas versionnée).

```bash
git clone <url-du-depot> merchant-pay && cd merchant-pay

# 1. Interface (une seule fois)
cd frontend && npm ci && npm run build && cd ..

# 2. Backend (sert aussi l'interface compilée)
cd backend
python3 -m venv .venv
source .venv/bin/activate            # Windows : .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

Ouvrez **http://localhost:8000** (avec `localhost`, pas `127.0.0.1`, pour que Google fonctionne). La base SQLite est créée et chargée automatiquement au premier lancement (quelques secondes). Le modèle de crédit est chargé en arrière-plan ; si votre version de scikit-learn diffère de celle de l'entraînement, il est réentraîné tout seul (une dizaine de secondes).

Mode développement de l'interface : voir [Développement de l'interface](#développement-de-linterface).

Documentation interactive de l'API : http://localhost:8000/docs

## Tests

```bash
cd backend && source .venv/bin/activate && pytest
```

## Structure du dépôt

```
merchant-pay/
├── backend/            # API FastAPI : routers, analytics, alertes, simulateur, prévisions, assistant
│   ├── app/credit/     # score de crédit : génération, étiquettes K-Means, entraînement, service
│   ├── scripts/        # génération du jeu de données, scoring
│   └── tests/          # 82 tests pytest
├── frontend/           # React + Vite (tableau de bord, transactions, simulateur, crédit, admin, accueil)
├── data/               # jeux de données synthétiques (transactions, commerçants, jeu de crédit)
├── models/             # modèle de crédit entraîné et son rapport
├── docs/               # documentation technique, scoring crédit, cahier des charges du hackathon
└── media/              # vidéos de démonstration, sous-titres, affiches
```

> Toutes les données sont **synthétiques** : aucune transaction réelle n'est traitée.

## Vos réglages : un fichier hors du projet

Les réglages personnels (Gmail, Google, administrateur) se rangent dans `~/.merchant-pay/config.env`, **en dehors du dossier du projet** : ils ne partent jamais dans un zip et ne sont plus à recoller à chaque lancement. Une ligne `CLE=valeur` par réglage ; une variable `export` tapée dans le terminal reste prioritaire.

```bash
mkdir -p ~/.merchant-pay
cat > ~/.merchant-pay/config.env <<'EOF'
MP_SMTP_USER=votre.adresse@gmail.com
MP_SMTP_PASSWORD=abcdefghijklmnop
MP_SMTP_PORT=465
MP_GOOGLE_CLIENT_ID=
EOF
chmod 600 ~/.merchant-pay/config.env
```

Remplacez les valeurs, enregistrez, relancez le serveur. Au démarrage, le terminal indique ce qui est actif (e-mails, Google).

## Comptes de démonstration

| Profil | E-mail | Mot de passe | Pourquoi l'utiliser |
|---|---|---|---|
| Commerçant | `mer2535@merchantpay.test` (Restaurant Le Djurdjura) | `demo1234` | Scénario complet : baisse de 27 % sur 7 jours, rejets passés de 8 % à 23 % (surtout sur la caisse 2), journée anormale le 17/11, objectif d'octobre atteint, objectif de novembre en danger, santé 58/100 |
| Commerçant | `mer4657@merchantpay.test` (Atelier Lalla Fatma) | `demo1234` | Alerte « aucune transaction depuis 7 jours » |
| Administrateur | `admin@merchantpay.test` | `admin1234` | Page dédiée **http://localhost:8000/admin/connexion** : elle n'est liée nulle part côté public, et la connexion des commerçants ne montre que « Commerçant » |
| Score crédit | `mer7305@merchantpay.test` Optique Lumière, `mer7302@…` Bazar Les Arcades, `mer7301@…` Électroménager Bab Ezzouar, `mer7303@…` Épicerie du Port, `mer7304@…` Agence Sahara Voyages | `demo1234` | Score très favorable avec financement ; déclin (leviers, simulateur) ; auto-transactions (« à vérifier ») ; 48 jours d'historique (provisoire) ; rejets. Démarrez l'essai gratuit sur « Score crédit ». Avec `mer2535`, on découvre l'offre |

Les 30 commerçants du jeu de données utilisent `demo1234` et une adresse `mer<numéro>@merchantpay.test`. Ces adresses de démonstration ne reçoivent jamais d'e-mail : leurs codes et avis s'affichent dans le terminal.
L'administrateur de démonstration n'est créé que si aucun autre administrateur n'existe. Hors démonstration, ajoutez dans `config.env` : `MP_ADMIN_EMAIL=vous@banque.dz`, `MP_ADMIN_PASSWORD=un-mot-de-passe-long`, `MP_SECRET_KEY=une-cle-aleatoire-longue`. Avec une vraie adresse d'administrateur, les avis (nouvelle demande, nouveau message) lui arrivent par e-mail.

## Ouverture d'un compte commerçant

1. **Demande** : nom complet, e-mail, téléphone, établissement, activité, ville, registre de commerce (PDF, JPG, PNG ou WEBP, 8 Mo au plus), mot de passe et consentement au titre de la **loi n° 18-07 du 10 juin 2018, modifiée et complétée par la loi n° 25-11 du 24 juillet 2025**.
2. **Code e-mail** : un code à 6 chiffres, valable 10 minutes, 5 essais, renvoi possible après 60 secondes. **Avec Google, cette étape disparaît** : l'adresse est déjà vérifiée par Google, et le mot de passe devient facultatif.
3. **Validation** : l'administrateur consulte le registre, valide ou refuse avec un motif. Le commerçant est prévenu par e-mail. Une demande refusée peut être refaite avec la même adresse.
4. **Pilotage** : à la première connexion, l'espace est vide ; « Générer un historique de démonstration » crée 4 mois de transactions fictives.

**Mot de passe oublié** : lien sur l'écran de connexion ; un code arrive par e-mail, puis on choisit le nouveau mot de passe. Depuis « Mon commerce », on peut aussi le changer (ou en définir un pour un compte ouvert avec Google).

### Recevoir les e-mails pour de vrai (Gmail)

Sans réglage, les codes et les avis s'affichent dans le terminal du serveur. Pour les envoyer depuis un compte Gmail :

1. **Activez la validation en deux étapes** du compte : https://myaccount.google.com/signinoptions/twosv. Sans elle, Gmail refuse la connexion.
2. Créez un **mot de passe d'application** (nom : Merchant Pay) : https://myaccount.google.com/apppasswords. Google affiche 16 lettres.
3. Mettez l'adresse et les 16 lettres dans `~/.merchant-pay/config.env` (voir plus haut), avec `MP_SMTP_PORT=465`, puis relancez le serveur.

Au démarrage, le serveur teste la connexion et affiche « connexion au serveur d'e-mails réussie », ou la cause d'un refus en clair. Ne mettez jamais ce mot de passe dans un fichier du projet ; supprimez-le après le challenge sur https://myaccount.google.com/apppasswords. Autre fournisseur : `MP_SMTP_HOST`, `MP_SMTP_PORT` (587 avec STARTTLS ou 465 en SSL), `MP_SMTP_FROM`.

### Activer « Continuer avec Google »

1. Ouvrez https://console.cloud.google.com/ et créez un projet (par exemple « Merchant Pay »).
2. **Google Auth Platform → Branding** (écran de consentement) : nom de l'application, e-mail d'assistance, e-mail du développeur, puis enregistrez. Dans **Audience**, laissez « Externe » et ajoutez vos adresses Gmail dans **Test users** (ou publiez l'application : les seules informations demandées, nom et e-mail, ne nécessitent pas de vérification).
3. **Clients → Create client → Web application**. Dans **Authorized JavaScript origins**, ajoutez `http://localhost:8000` et `http://localhost` (et `http://localhost:5173` pour le développement). Créez, puis copiez l'**ID client** (`xxxx.apps.googleusercontent.com`).
4. Dans `~/.merchant-pay/config.env` : `MP_GOOGLE_CLIENT_ID=xxxx.apps.googleusercontent.com`, puis relancez le serveur. Le terminal affiche « connexion Google activée ». Une nouvelle origine peut mettre quelques minutes à être prise en compte par Google.

Le jeton Google est vérifié côté serveur. Une adresse Google inconnue ouvre le formulaire de demande pré-rempli (adresse verrouillée, aucun code à saisir) : le registre de commerce et la validation restent obligatoires. Un compte existant avec la même adresse est relié à Google.

## Notifications

- **Dans l'application** : une nouvelle alerte s'affiche dans la minute (et aussitôt après « Simuler des transactions »), dans la cloche et en bandeau.
- **Sur l'appareil** : « Mon commerce » → Notifications → « Activer » ; la même alerte s'affiche comme une notification du téléphone ou de l'ordinateur tant que Merchant Pay est ouvert.
- **Par e-mail, tout de suite** : « Alertes par e-mail » envoie chaque nouvelle alerte une seule fois, dans la langue choisie, avec un bouton « Voir mes alertes » ; le commerçant la reçoit sur son téléphone même application fermée. Les alertes en cours partent **dès l'activation**, puis dès qu'une alerte apparaît (aussitôt après « Simuler des transactions », et par une vérification toutes les 2 minutes, `MP_NOTIF_MINUTES`). **Adresse de réception** au choix (par défaut celle du compte) : les comptes de démonstration ont une adresse `.test` qui ne reçoit rien, indiquez la vôtre pour recevoir les alertes sur votre téléphone. « Envoyer un e-mail de test » vérifie la réception. Sous l'interrupteur, **« Dernier envoi »** dit ce qui s'est passé (envoyé à qui, ou resté dans le terminal parce que l'adresse est une adresse de démonstration ou qu'aucun serveur d'e-mails n'est configuré). Si les alertes partent de votre Gmail vers la même adresse Gmail, Gmail les range souvent dans « Messages envoyés » sans notification : l'écran le signale et propose un alias (`prenom+alertes@gmail.com`).

## Plusieurs activités

« Mon commerce » → « Mes activités » → **« Ajouter une activité »** (ou le menu sous le nom du commerce, en haut) : nom, catégorie, ville, objectif, et, pour la démonstration, 5 mois de transactions générées. L'activité s'affiche aussitôt : toutes les pages (tableau de bord, transactions, encaissements, alertes, simulateur, score crédit, rapport) montrent alors ce commerce seul. Le même menu ramène au commerce principal ou ouvre la **vue globale**. L'adresse e-mail, les alertes, le mot de passe et l'abonnement Crédit restent ceux du compte, communs à toutes les activités ; les e-mails d'alerte nomment le commerce concerné. Prix : `MP_ACTIVITE_PRIX_DA` (1900 par défaut, 0 pour la gratuité), jusqu'à `MP_ACTIVITES_MAX` activités (5). Résiliation à tout moment : l'activité reste ouverte jusqu'à la fin du mois payé, puis ses données sont conservées en lecture seule et elle peut être réactivée.

## Voix de l'assistant

Ouvrez l'assistant : la langue choisie (عربي, FR, EN ; celle de l'interface par défaut) fixe à la fois la dictée, **la langue de la réponse et la voix**. Touchez le micro et parlez, ou écrivez : la réponse est lue à voix haute (l'icône de haut-parleur de l'en-tête coupe la lecture ; chaque réponse a aussi un bouton « Écouter »). Fonctionne dans Chrome, Edge et Safari (la dictée utilise Internet) ; le navigateur demande l'accès au micro la première fois. Pour une voix arabe sur Mac : Réglages Système → Accessibilité → Contenu énoncé → Voix du système → Gérer les voix… → Arabe.

## Scénario de démonstration (vidéo de 136 s sur l'accueil)

Sur l'accueil, la vidéo démarre seule, sans son et sous-titrée dans la langue choisie, dès qu'elle apparaît à l'écran ; un clic sur une étape y mène directement. **« Activer la voix »** la transforme en tutoriel commenté : chaque sous-titre est lu à voix haute dans la langue choisie (voix de l'ordinateur), la vidéo attend la fin de chaque phrase ; « Couper la voix » l'arrête. Si « Réduire les animations » est activé sur le Mac (Réglages Système → Accessibilité → Affichage), les vidéos restent à l'arrêt : un clic sur lecture les lance.

1. **Connexion à l'espace commerçant** : « Se connecter » avec `mer2535@merchantpay.test` / `demo1234`. Montrer l'arabe et le mode sombre.
2. **Consultation des transactions** : filtrer « Rejetées », la colonne Caisse, ouvrir le détail ; « Imprimer / PDF ».
3. **Encaissements sur une période** : 30 jours, tableau « Par caisse » (la caisse 2 et la vente en ligne refusent plus), comparaison « 7 derniers jours / 7 jours précédents ».
4. **Baisse d'activité ou anomalie** : bandeau « Baisse significative » (−27 %), point rouge du 17/11 sur la courbe ; demander à l'assistant, au micro, « Pourquoi mes ventes ont baissé ? ».
5. **Alertes générées** : alertes en cours, diagnostic (caisse 2, environ 520 865 DA récupérables par mois), calendrier des fêtes ; « Simuler des transactions » → « Ajouter 10 paiements rejetés » met à jour les chiffres en direct.
6. **Simulation** : +15 % de transactions, l'encaissement mensuel passe de 3,50 M DA à 4,02 M DA et dépasse l'objectif de 3,85 M DA ; mise en place en 3 mois et évolution sur 12 mois.
7. **Bonus, probabilité de crédit** : « Score crédit » → « Essayer gratuitement 30 jours » → **« Calculer ma probabilité d'obtenir un crédit »** : les quatre étapes défilent (2 055 transactions lues, 20 indicateurs, 300 commerces de référence, modèle), puis 93 %, `credit_accorde = 1`, pourquoi, nos conseils, les données utilisées et le nuage K-Means avec « vous » ; financement indicatif jusqu'à 5 010 000 DA, « Envoyer ma demande » ; côté banque (`/admin/connexion`, page « Crédit »), la demande à décider et la fiche du modèle. Pour un score faible et un plan de conseils chiffré : `mer7302@merchantpay.test` (6 % → environ 41 %).
8. **Bonus, plusieurs activités** : « Mon commerce » → « Ajouter une activité » (Supérette Tala, Alimentation, 5 mois de démonstration, prix accepté) : son tableau de bord s'affiche ; le menu en haut ramène au restaurant ; « Vue globale » additionne les deux ; « Résumé » le raconte en français, en arabe ou en anglais.

Pour aller plus loin : rapport mensuel, boîte à idées, puis l'espace administrateur (carte du réseau, messages, validation d'une demande). « Simuler des transactions » → « Retirer les transactions simulées » remet la démo à zéro.

## Module complémentaire : Merchant Pay Crédit

Tout est expliqué dans [`docs/CREDIT_SCORING.md`](docs/CREDIT_SCORING.md) (justification pour SATIM, les banques et les commerçants, limites et garde-fous, jeu augmenté, étiquette K-Means, modèles, intégration, modèle économique). Pour tout reconstruire, depuis `backend` :

```bash
python scripts/credit_scoring.py              # jeu augmenté (7 colonnes), étiquette K-Means 50/50, 4 modèles, test, export .pkl
python -m app.credit joindre                  # transactions avec credit_accorde (une étiquette par merchant_id)
```

Résultats : `data/credit/transactions_credit.csv` (435 625 transactions, 300 commerçants), `etiquettes_credit.csv`, `profils_credit.csv`, `models/credit_model.pkl` et `models/credit_report.json`. Le prix se règle avec `MP_CREDIT_PRIX_DA` (2900 par défaut) et l'essai avec `MP_CREDIT_ESSAI_JOURS` (30). Dans la démonstration, les prélèvements de l'abonnement sont simulés : aucune carte n'est demandée.

Dans l'application, rien n'est calculé sans le commerçant : le bouton « Calculer ma probabilité d'obtenir un crédit » appelle `POST /api/credit/calcul`, qui lit les transactions de la fenêtre d'observation, calcule les 20 indicateurs, applique le modèle et enregistre le résultat (table `credit_calculs`, historique des calculs, dossier imprimable). `GET /api/credit/segmentation` renvoie le nuage K-Means des 300 commerces de référence.

## Développement de l'interface

Terminal 1 : `uvicorn app.main:app --reload` dans `backend`. Terminal 2 :

```bash
cd frontend
npm install
npm run dev
```

Ouvrez http://localhost:5173 (les appels `/api` sont redirigés vers le port 8000). `npm run build` régénère `frontend/dist`.

Pour montrer la version mobile sur un téléphone du même Wi-Fi : `uvicorn app.main:app --host 0.0.0.0 --port 8000`, puis `ipconfig getifaddr en0` donne l'adresse à ouvrir sur le téléphone (par ex. `http://192.168.1.20:8000`). Sur cette adresse, Google, la dictée et les notifications de l'appareil sont indisponibles (le navigateur les réserve à `localhost` et à HTTPS) ; tout le reste fonctionne.

## Structure

```
merchant-pay/
├── backend/                  API FastAPI + SQLite
│   ├── app/
│   │   ├── main.py           application, routes, service de l'interface compilée
│   │   ├── db.py             schéma, migrations (PRAGMA user_version), identifiants, jeu de données, administrateur initial
│   │   ├── security.py       mots de passe (PBKDF2), jetons signés (commerçant, administrateur, ticket Google)
│   │   ├── analytics.py      indicateurs, évolution, canaux, pics d'activité, comparaison sectorielle
│   │   ├── alerts.py         alertes, diagnostic des refus, trésorerie, recommandations
│   │   ├── calendar_dz.py    fêtes et temps forts algériens
│   │   ├── caisses.py        caisses : création, rattachement des transactions
│   │   ├── notifications.py  alertes par e-mail en arrière-plan
│   │   ├── health.py         score de santé du commerce et vue du réseau
│   │   ├── geo.py            coordonnées des 58 wilayas (carte du réseau)
│   │   ├── assistant.py      assistant : intentions, périodes, réponses en trois langues
│   │   ├── forecast.py       projection de fin de mois (Monte Carlo)
│   │   ├── simulation.py     simulateur, projection sur 12 mois, transactions simulées
│   │   ├── mailer.py         codes, avis et alertes par e-mail (SMTP)
│   │   ├── i18n.py           libellés et messages (fr, en, ar)
│   │   ├── credit/           score de crédit : jeu augmenté, indicateurs, étiquette K-Means, entraînement, service, démo
│   │   ├── subscriptions.py  abonnement Merchant Pay Crédit (essai, prélèvements simulés, résiliation)
│   │   ├── activities.py     activités multiples : création, formule mensuelle, résiliation, reprise
│   │   ├── summary.py        résumés en un clic (fr, en, ar)
│   │   └── routers/          auth, commerçant, caisses, transactions, encaissements, tableau de bord, alertes, simulation, assistant, messages, crédit, activités, résumé, admin
│   ├── scripts/              generate_dataset.py, credit_scoring.py (chaîne complète du score de crédit)
│   └── tests/                82 tests de bout en bout
├── frontend/                 React + Vite + Recharts + Leaflet
│   ├── src/pages/            accueil, connexion, inscription, mot de passe oublié, une page par module, rapport, relevé, admin/
│   ├── src/components/       mise en page, graphiques, assistant et voix, caisses, notifications, boîte à idées, carte, logo
│   ├── src/i18n.jsx, i18n2…5.js dictionnaire des trois langues
│   └── dist/                 interface compilée
├── media/                    vidéos de l'accueil et de la démonstration, sous-titres (servis sur /media)
├── data/                     jeu officiel (inchangé), jeu enrichi, caisses, calibration ; credit/ : jeu augmenté et étiquettes
├── models/                   modèle de score de crédit (.pkl) et son rapport
└── docs/                     documentation technique et score de crédit (Markdown et PDF)
```

## Commandes utiles

```bash
cd backend && python -m pytest                     # tests (aucun e-mail réel envoyé)
cd backend && python scripts/generate_dataset.py   # régénère data/ (résultat identique : graine fixe)
rm backend/merchant_pay.db                         # réinitialise la base (rechargée au prochain lancement)
```

Variables (terminal ou `config.env`) : `MP_SECRET_KEY` (clé des jetons), `MP_ADMIN_EMAIL`, `MP_ADMIN_PASSWORD`, `MP_ADMIN_NAME` (administrateur), `MP_SMTP_USER`, `MP_SMTP_PASSWORD`, `MP_SMTP_PORT` (e-mails), `MP_GOOGLE_CLIENT_ID` (Google), `MP_NOTIF_MINUTES` (vérification des alertes par e-mail, 2 par défaut, 0 pour l'arrêter), `MP_APP_URL` (adresse du site dans les e-mails), `MP_CREDIT_PRIX_DA`, `MP_CREDIT_ESSAI_JOURS` (offre crédit), `MP_MODELS_DIR`, `MP_CREDIT_DATA_DIR`, `MP_AS_OF` (date de référence, par ex. `2026-11-22 23:59`), `MP_DB_PATH`, `MP_UPLOAD_DIR`, `MP_DEMO_PASSWORD`, `MP_CONFIG_FILE` (autre emplacement du fichier de réglages).

## Sécurité

- Hors démonstration, changez `MP_SECRET_KEY` et créez votre propre administrateur ; le compte `admin@merchantpay.test` n'est créé que s'il n'existe aucun administrateur. L'administration se connecte sur sa propre page (`/admin/connexion`), non liée depuis l'espace public ; chaque connexion est inscrite au journal d'audit.
- Les prélèvements de l'abonnement Merchant Pay Crédit sont simulés : l'application ne demande ni ne stocke aucune donnée de carte.
- Les registres de commerce sont stockés dans `backend/uploads/` (hors de la base). Ce dossier contient des documents personnels : ne le publiez pas et ne l'ajoutez pas à un dépôt de code.
- Les mots de passe sont hachés (PBKDF2-SHA256), les codes e-mail et de réinitialisation aussi (HMAC) ; chaque jeton porte un rôle signé ; le ticket Google expire après 30 minutes ; le contact et la boîte à idées sont limités par heure, avec un champ piège contre les robots ; chaque consultation de registre et chaque décision est inscrite au journal d'audit.
