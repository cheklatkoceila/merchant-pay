# Merchant Pay : documentation technique

**Encaissez. Comprenez. Décidez.** Version 7.0.

## 1. Architecture

```
Navigateur : React 19 + Vite + Recharts
   pages publiques : accueil (vidéo de fond, démonstration commentée, étapes,
                     offres, FAQ, contact et carte, réseau SATIM),
                     connexion commerçant, connexion administrateur (page à part),
                     demande d'ouverture (e-mail ou Google), code e-mail, suivi,
                     mot de passe oublié
   espace commerçant : tableau de bord, indicateurs de gestion, transactions
                       (relevé imprimable), encaissements, alertes, simulateur,
                       rapport mensuel, score crédit (calcul à la demande,
                       dossier imprimable), vue globale des activités,
                       mon commerce (activités, abonnement, caisses,
                       notifications, mot de passe), assistant écrit et vocal,
                       résumé en un clic, boîte à idées
   espace administrateur : vue du réseau (carte par wilaya), demandes,
                           commerçants, messages, crédit, journal d'audit
        │  HTTP / JSON (jeton JWT signé avec un rôle, en-têtes X-Lang : fr, en ou ar,
        │               et X-Activite : l'activité affichée)
        ▼
API FastAPI (Python)
   routers : auth, commerçant, caisses, transactions, encaissements, tableau de
             bord (indicateurs, santé, rapport), alertes, simulation, assistant,
             messages (contact, boîte à idées), crédit et abonnement,
             activités (vue globale), résumé, admin
   calculs : pandas + NumPy ; score de crédit scikit-learn (credit/, modèle .pkl) ;
             textes traduits par i18n.py ; e-mails par mailer.py ;
             alertes par e-mail en arrière-plan (notifications.py)
        │  SQL                                 │  fichiers
        ▼                                      ▼
SQLite : merchants, transactions,        backend/uploads/commerce :
         caisses, email_codes,           registres de commerce, hors base,
         password_resets, messages,      servis seulement à l'administrateur
         alert_notifications, admins,
         admin_audit, subscriptions,
         subscription_payments,
         credit_requests, credit_calculs,
         activity_plans
```

- **Backend** : FastAPI, pandas, NumPy, SQLite. Les indicateurs sont recalculés à chaque requête à partir des transactions : ils ne sont jamais stockés, donc toujours cohérents avec les données.
- **Frontend** : React 19, React Router 7, Recharts 3, Leaflet (carte du réseau), icônes Lucide, polices Manrope, Readex Pro (arabe) et IBM Plex Mono embarquées. Fonctionnent sans Internet : tout, sauf Google, l'envoi réel des e-mails, les fonds de carte, Google Maps et la dictée vocale. Barre latérale sur ordinateur ; sur téléphone, barre d'onglets et menu « Plus ». L'espace administrateur et le relevé imprimable sont chargés à la demande.
- **Date de référence** : « aujourd'hui » est la dernière transaction de la base (22/11/2026 23:56 avec le jeu fourni), pour une démo reproductible quel que soit le jour (`MP_AS_OF` pour la fixer).
- **Identité visuelle** : vert émeraude (`#0f7b5f`), vert profond (`#0b3d2e`) et or (`#e0a100`) ; logo en étoile à huit branches inspirée du zellige, traversée d'une courbe montante en M et d'une pièce d'or ; slogan « Encaissez. Comprenez. Décidez. » (« حصِّل. افهم. قرِّر. », « Collect. Understand. Decide. »).

## 2. Base de données

```
merchants      merchant_id (PK), business_name, category, city, address, phone,
               email (unique), owner_name, password_hash, google_sub, monthly_goal,
               seuils d'alerte, charges_mensuelles, notif_email, alert_email, langue,
               consent_at, consent_version, email_verified,
               approval_status (pending | approved | rejected | suspended),
               rejection_reason, commerce_document, commerce_document_name,
               reviewed_at, reviewed_by, last_login_at,
               owner_id (compte titulaire d'une activité supplémentaire, NULL sinon),
               notif_last_at, notif_last_to, notif_last_result, notif_last_count
transactions   transaction_id (PK, TXN-######## ), merchant_id (FK → merchants),
               transaction_date, amount, payment_channel, transaction_status,
               merchant_category, source (officiel | enrichi | simulé),
               caisse_id (FK → caisses)
caisses        caisse_id (PK : MER-xxxx-C1, C2… ou MER-xxxx-WEB), merchant_id,
               nom, type (comptoir | en_ligne), rang, actif, created_at
email_codes    merchant_id (PK, FK → merchants), code_hash, expires_at, sent_at,
               attempts
password_resets  merchant_id (PK), code_hash, expires_at, sent_at, attempts
messages       id (PK), kind (contact | suggestion), merchant_id, name, email,
               categorie, body, status (nouveau | lu | traite), created_at,
               handled_at, handled_by
alert_notifications  (merchant_id, alert_id) : alertes déjà envoyées par e-mail
admins         admin_id (PK), email (unique), password_hash, full_name,
               created_at, last_login_at
admin_audit    id (PK), admin_id (FK → admins), merchant_id (FK → merchants,
               SET NULL si supprimé), action, detail, created_at
subscriptions  merchant_id (PK), plan, status (essai | actif | resilie | expire),
               price_da, started_at, trial_ends_at, current_period_end,
               canceled_at, trial_used, updated_at
subscription_payments  id (PK), merchant_id, amount_da, period_start, period_end,
               method (simulation), created_at, plan (credit | activite), activity_id
activity_plans activity_id (PK, FK → merchants), owner_id (FK → merchants),
               status (actif | resilie | expire), price_da, started_at,
               current_period_end, canceled_at, updated_at
credit_calculs id (PK), merchant_id, created_at, score, probabilite, credit_accorde,
               statut, avis, fiabilite, transactions, details (JSON : résultat et
               données lues)
credit_requests  id (PK), merchant_id, amount_da, duration_months, purpose,
               score, model_decision, reliability,
               status (en_attente | accordee | refusee | annulee), admin_note,
               created_at, decided_at, decided_by
```

- Index : transactions par commerçant et date, par commerçant et statut ; commerçants par statut ; journal par date et par commerçant.
- **Migrations** : `PRAGMA user_version` (version 7 : colonne `owner_id` et état du dernier envoi d'alertes, tables `activity_plans` et `credit_calculs`, colonnes `plan` et `activity_id` des paiements ; version 6 : tables de l'abonnement et des demandes de financement, colonne `alert_email`, cinq commerçants de démonstration du score de crédit). Une base de la version 6 passe en version 7 au démarrage, abonnements, adresse d'alerte et transactions conservés (testé sur une base créée par la version 6). Au démarrage, une base plus ancienne reçoit les colonnes et tables manquantes (`PRAGMA table_info` puis `ALTER TABLE`) ; les comptes existants restent `approved` pour ne bloquer personne. Version 5 : les anciens identifiants `TXN-E…` (jeu enrichi) et `TXN-S…` (transactions simulées) prennent le format officiel `TXN-` + 8 chiffres, dans l'ordre du fichier, ce qui redonne exactement les identifiants du jeu de données actuel ; chaque transaction est rattachée à une caisse (testé sur une copie de base).
- **Identifiants de transaction** : un seul format, celui du fichier officiel. Les 150 transactions officielles gardent `TXN-20260001` à `TXN-20260150` ; le jeu enrichi continue la suite (`TXN-20260151` à `TXN-20319820`) ; toute nouvelle transaction (simulation, historique de démonstration) reçoit le numéro suivant, attribué sous verrou pour éviter tout doublon.
- **Administrateur initial** : créé depuis `MP_ADMIN_EMAIL` / `MP_ADMIN_PASSWORD` s'il n'existe pas ; sinon, si la table est vide, un administrateur de démonstration (`admin@merchantpay.test`) est créé et le terminal le signale.
- Les comptes du jeu de données sont datés de la veille de leur première transaction.

## 3. Comptes, sécurité et données personnelles

### 3.1 Ouverture d'un compte commerçant

```
1. Demande : formulaire + registre de commerce    pending, e-mail non confirmé
2. Code reçu par e-mail                           pending, e-mail confirmé
3. Examen par l'administrateur                    approved, ou rejected avec motif
4. E-mail au commerçant, puis connexion
```

- **Formulaire** (multipart) : nom complet, e-mail, téléphone algérien (`0`, `+213` ou `00213`, puis 8 ou 9 chiffres commençant par 2 à 7), établissement, activité, ville, mot de passe (8 caractères dont un chiffre) et confirmation, consentement, registre de commerce. Chaque règle renvoie un message traduit ; l'interface vérifie les mêmes règles avant l'envoi.
- **Registre de commerce** : PDF, JPG, PNG ou WEBP, 8 Mo au plus. Le type est contrôlé sur les premiers octets du fichier (pas seulement l'extension), le nom est remplacé par un identifiant aléatoire, le fichier est rangé hors de la base. Seul un administrateur peut le lire, par une requête authentifiée ; chaque consultation est inscrite au journal.
- **Code e-mail** : 6 chiffres, stocké sous forme d'empreinte HMAC-SHA256, valable 10 minutes, 5 essais, renvoi après 60 secondes (le nouveau code annule l'ancien). Sans SMTP, le code s'affiche dans le terminal du serveur.
- **Envoi SMTP** : SSL direct (port 465) ou STARTTLS (587), certificats racines de `certifi`. Au démarrage, le serveur vérifie l'identification en arrière-plan ; un refus est expliqué en clair (validation en deux étapes Gmail, mot de passe d'application, port bloqué). Si un envoi échoue, l'inscription continue : la page le signale et le code s'affiche dans le terminal.
- **Examen** : à la confirmation de l'adresse, les administrateurs reçoivent un avis. La validation ou le refus (motif obligatoire) prévient le commerçant par e-mail. Une demande refusée ou jamais confirmée peut être refaite avec la même adresse ; une adresse déjà confirmée (demande en cours d'examen ou compte ouvert) reçoit 409.
- **Pendant l'attente** : la connexion répond 403 `compte_pending` et l'interface affiche le suivi de la demande ; `compte_rejected` affiche le motif.
- **Inscription avec Google** : quand une adresse Google inconnue se connecte, le serveur renvoie, avec la réponse 409 `inscription_requise`, un **ticket signé** (JWT de rôle `google_signup`, valable 30 minutes) contenant l'adresse et l'identifiant Google vérifiés. Le formulaire est pré-rempli, l'adresse verrouillée, le mot de passe facultatif. À l'envoi, l'adresse du ticket fait foi (une autre adresse saisie est ignorée) : la demande part directement en validation, sans code e-mail. Ticket falsifié ou périmé : 401 (testé).
- **Mot de passe oublié** : `POST /auth/mot-de-passe-oublie` envoie un code à 6 chiffres (empreinte HMAC séparée de celle de l'inscription, 10 minutes, 5 essais, renvoi après 60 s), avec la même réponse que l'adresse existe ou non. `POST /auth/reinitialiser-mot-de-passe` vérifie le code puis enregistre le nouveau mot de passe ; un avis « mot de passe modifié » est envoyé. Depuis « Mon commerce », `POST /commercant/mot-de-passe` change le mot de passe (l'ancien est demandé, sauf pour un compte ouvert avec Google qui en définit un).
- **Adresses de démonstration** : rien n'est envoyé aux domaines réservés (`.test`, `.example`…) : le message s'affiche dans le terminal. Les comptes du jeu de données ne provoquent donc jamais d'e-mail « adresse introuvable ».
- **Création sur place** : l'administrateur peut ouvrir directement un compte (commerçant présent en agence, consentement recueilli), inscrit au journal.

### 3.2 Connexion et jetons

- Mots de passe hachés en PBKDF2-SHA256 (100 000 itérations, sel aléatoire). Jeton JWT HS256 valable 12 h, signé avec `MP_SECRET_KEY`, portant un **rôle** (`merchant` ou `admin`) : un jeton commerçant n'ouvre aucune route d'administration et inversement (testé).
- À chaque requête, le statut du compte est relu : un commerçant suspendu est déconnecté à sa requête suivante, avec le message « Ce compte n'est pas actif ».
- Isolation : chaque requête est filtrée sur le commerçant du jeton ; un commerçant ne peut pas lire les transactions d'un autre (testé).
- **Google** (Google Identity Services) : le serveur vérifie le jeton avec `google-auth` (signature, audience `MP_GOOGLE_CLIENT_ID`, e-mail vérifié). Un compte connu est relié à Google ; une adresse inconnue reçoit 409 `inscription_requise` avec le ticket décrit en 3.1 : le registre et la validation restent obligatoires. Sans identifiant client, 503 et le bouton explique comment l'activer.
- **Administration à part** : la connexion des commerçants (`/connexion`) ne montre que le profil « Commerçant » ; l'administration se connecte sur `/admin/connexion`, page non liée depuis l'espace public et non indexée, et chaque connexion est inscrite au journal d'audit. Une session administrateur expirée renvoie vers cette page.
- **Formulaires publics** : contact limité à 5 messages par heure et par adresse IP comme par adresse e-mail, champ piège invisible contre les robots ; boîte à idées limitée à 10 propositions par heure et par commerçant.

### 3.3 Données personnelles

- Consentement obligatoire au titre de la loi n° 18-07 du 10 juin 2018, modifiée et complétée par la loi n° 25-11 du 24 juillet 2025 ; date et version enregistrées (`consent_at`, `consent_version`). Notice (données, finalité, durée, droits, ANPDP) consultable depuis l'accueil, l'inscription et le profil.
- Minimisation : l'API ne renvoie jamais l'empreinte du mot de passe, l'identifiant Google ni le chemin du registre.
- Journal d'audit : registre consulté, demande validée ou refusée, compte suspendu, réactivé ou créé sur place, avec l'administrateur, la date et le motif.

## 4. Langues et thèmes

- Français (par défaut), anglais, arabe, choisis dans un menu à drapeaux (Algérie, France, Royaume-Uni ; coche sur la langue active, utilisable au clavier) et mémorisés. L'interface traduit ses textes (`src/i18n.jsx`, `src/i18n2.js` et `src/i18n3.js`, 994 clés par langue, vérifiées par un script : aucune clé manquante, mêmes variables dans les trois langues) ; l'API traduit ce qu'elle produit (alertes, diagnostic, calendrier, recommandations, synthèses, réponses de l'assistant, e-mails, libellés) selon `X-Lang`.
- En arabe, la page passe de droite à gauche ; la mise en page utilise des propriétés CSS logiques. Le sens d'écriture change dans la même image que les textes, puis `src/textDirection.js` fait recalculer le sens de tous les textes une fois les données rechargées (sans cela, Chrome gardait parfois l'ancien sens d'un texte resté identique, par exemple « (30 %) » affiché « )30(% » après un passage arabe → français). Les graphiques gardent le temps de gauche à droite. Mois au format algérien (جانفي، فيفري…), chiffres latins, montants en دج, virgule arabe « ، » entre les éléments d'une liste, adresses et e-mails isolés (`<bdi>`).
- Thèmes clair et sombre (par défaut, celui du système). Couleurs des graphiques validées (contraste et daltonisme), une couleur fixe par canal, rampes recalculées en sombre.

## 5. Données

### 5.1 Jeu officiel (conservé tel quel)

`data/payment_transactions_dataset_officiel.xlsx` : 150 transactions, 30 commerçants, du 01/05/2026 au 20/11/2026, 5 canaux, 4 statuts (102 acceptées, 19 rejetées, 16 annulées, 13 remboursées), montants de 504 à 135 245 DA (médiane 8 486 DA).

| Constat | Conséquence | Traitement |
|---|---|---|
| Environ 5 transactions par commerçant sur 6 mois | Tableaux de bord vides, alertes hebdomadaires impossibles | Enrichissement, autorisé par la section 6 du cahier |
| 29 commerçants sur 30 changent de catégorie d'une transaction à l'autre | Comparaison par activité impossible | Catégorie majoritaire par commerçant ; l'originale est conservée |
| `Refunded` est l'état final d'une vente acceptée puis remboursée | Risque de double comptage | Encaissé = somme des `Accepted` ; remboursements suivis à part |
| Transactions réparties sur 24 h, nuit comprise | Peu réaliste pour un commerce physique | Horaires d'ouverture par catégorie dans l'enrichissement |

### 5.2 Jeu enrichi

`data/merchant_pay_transactions.csv` (et `.xlsx`) : 59 820 transactions, dont les 150 officielles (`source = officiel`) et 59 670 générées (`source = enrichi`) ; les transactions ajoutées depuis l'application portent `source = simulé`. Script `backend/scripts/generate_dataset.py`, graine fixe : reproductible.

- Calibré sur le jeu officiel (`data/calibration.json`) : statut par canal lissé vers une référence (`p = (n × p_observé + 50 × p_référence) / (n + 50)`), montants log-normaux par catégorie.
- Hypothèses : volume par catégorie, horaires, week-end vendredi-samedi, saisonnalité, jours fériés 2026, progression du paiement électronique avec glissement vers le mobile et le sans contact.
- Scénarios placés : MER-2535 (octobre fort avec objectif atteint le 29/10, fermeture du 17 au 22/08, −27 % la dernière semaine, rejets à 23 %, journée anormalement faible le 17/11) ; MER-4657 (plus aucune transaction depuis le 16/11).
- **Caisses** (`data/merchant_pay_caisses.csv`, feuille « Caisses ») : une caisse de comptoir par commerce, deux pour les 30 % les plus actifs et pour MER-2535, et une caisse « vente en ligne » pour ceux qui encaissent en e-commerce. Le rattachement est déterministe (empreinte CRC32 de l'identifiant de transaction) et respecte des parts 60/40 ou 50/30/20. Scénario : depuis le 16/11, 85 % des refus de MER-2535 au comptoir passent par la caisse 2, que le diagnostic retrouve.

## 6. Indicateurs de gestion

La page « Indicateurs de gestion » présente 17 indicateurs en 4 chapitres. Chaque carte donne la valeur, la variation par rapport à la période précédente de même durée, la tendance semaine par semaine (semaines complètes, du dimanche au samedi), la définition, la formule et le sens souhaitable. Route : `GET /api/indicateurs`.

| Indicateur | Définition |
|---|---|
| Nombre de transactions | Toutes les transactions de la période, quel que soit le statut |
| Montant encaissé | Somme des transactions `Accepted` |
| Montant rejeté / annulé / remboursé | Somme des `Declined` / `Cancelled` / `Refunded` |
| Ventes autorisées | Encaissé + remboursé |
| Panier moyen | Montant encaissé ÷ nombre de transactions acceptées |
| Taux d'acceptation, de rejet, d'annulation | Acceptées, rejetées, annulées ÷ total |
| Taux de remboursement | Remboursées ÷ (acceptées + remboursées) |
| Encaissé moyen par jour | Montant encaissé ÷ nombre de jours de la période |
| Part du mobile et du sans contact, du e-commerce | Transactions du canal ÷ total |
| Canal principal | Canal qui compte le plus de transactions, et sa part |
| Progression, projection, probabilité d'atteindre l'objectif | Encaissé depuis le 1er du mois ÷ objectif ; voir la section 9 |
| Périodes de forte et de faible activité | Encaissé moyen par jour de semaine, 3 meilleurs et 3 plus faibles jours, créneau de 2 h le plus actif, carte jour × heure |
| Comparaison sectorielle | Position anonyme parmi les commerces de la même activité sur 90 jours |

## 7. Alertes et recommandations

Seuils réglables par le commerçant. Fenêtres glissantes à partir de la date de référence.

| Règle | Déclenchement (valeur par défaut) |
|---|---|
| Baisse significative | Encaissé des 7 derniers jours inférieur d'au moins 20 % aux 7 jours précédents ; canal le plus en baisse indiqué |
| Absence de transactions | Aucune transaction depuis 5 jours ; l'historique liste aussi les périodes passées sans transaction |
| Hausse des rejets | Taux de rejet des 7 derniers jours supérieur d'au moins 10 points à celui des 28 jours précédents (5 transactions minimum) ; canal qui rejette le plus indiqué |
| Objectif atteint | Encaissé du mois ≥ objectif, avec la date d'atteinte |
| Hausse d'activité (complémentaire) | Symétrique de la baisse |
| Objectif en danger (complémentaire) | Probabilité d'atteindre l'objectif < 50 % |
| Journée inhabituelle (complémentaire) | `z = (x − médiane) / (1,4826 × MAD)` sur le même jour de semaine (8 semaines) : z ≥ 3,5 et x ≥ 2 × médiane, ou z ≤ −3,5 et x < 30 % de la médiane |

| Trésorerie (complémentaire) | Le commerçant saisit ses charges fixes du mois : alerte si, d'après la projection de fin de mois, la probabilité de ne pas les couvrir atteint 40 % (critique à 70 %) |

**Identification d'une baisse ou d'une anomalie (point 4 du scénario).** Elle est visible à trois endroits : un bandeau en tête du tableau de bord reprend le signal le plus important en cours (baisse, hausse des rejets, inactivité, trésorerie, objectif en danger) avec son explication et un lien ; la courbe des encaissements marque d'un point rouge (ou vert) chaque journée inhabituelle de la période, avec la valeur d'un jour habituel dans l'infobulle ; la page Alertes détaille tout.

**Diagnostic des refus** (`rejection_diagnosis`). Sur les 7 derniers jours, cinq causes sont testées puis classées par écart : une caisse qui concentre les refus (au moins 50 % des refus et 15 points de plus que sa part des paiements), le paiement en ligne, un créneau de 2 heures, la fin de mois (jours 25 et suivants, sur 35 jours) et les gros montants (10 % les plus élevés). Chaque cause donne l'action à mener. Le **montant récupérable par mois** suppose que le taux de refus revienne à son niveau habituel : `refusé sur 7 jours ÷ 7 × 30 × (1 − taux habituel ÷ taux actuel)`. Pour MER-2535 : « caisse 2 : 60 % des refus pour 41 % des paiements », environ 520 865 DA par mois.

**Calendrier algérien** (`calendar_dz.py`). Jours fériés et temps forts de 2026 et 2027 (dates des fêtes religieuses approximatives, signalées comme telles) : une baisse pendant une fête est expliquée dans l'alerte ; la page Alertes annonce les quatre prochains événements avec un conseil adapté à l'activité et, quand l'historique le permet, l'effet mesuré la dernière fois chez ce commerçant.

Les recommandations sont des règles déclenchées par les alertes en cours (caisse à vérifier avec le montant récupérable, meilleurs créneaux, rythme quotidien nécessaire, trésorerie, part du mobile et du sans contact, remboursements, panier) ; chacune affiche son « pourquoi ». Dans le rapport mensuel, les meilleurs créneaux et le panier sont lus sur le mois du rapport, pour que tout le document soit cohérent.

## 8. Valeur ajoutée

### 8.1 Santé du commerce (`health.py`, `GET /api/sante`)

Note sur 100, moyenne pondérée de cinq facteurs, chacun borné entre 0 et 100 :

| Facteur (poids) | Calcul |
|---|---|
| Dynamique (30) | `50 + 125 × g`, où g est la moyenne de la variation sur 7 jours et de la croissance sur 30 jours (réagir vite sans sur-réagir) |
| Qualité des paiements (25) | `100 − 500 × max(0, r − 4 %)`, où r est la moyenne des taux de rejet sur 7 et 30 jours |
| Régularité (20) | `(jours actifs sur 30 ÷ 30 − 0,4) ÷ 0,5 × 100`, plafonné à 20 après 5 jours sans vente |
| Objectif (15) | Encaissé du mois ÷ encaissé attendu à date (objectif × jours écoulés ÷ jours du mois) |
| Canaux (10) | Diversité des canaux : `(1 − HHI) ÷ (1 − 1/5)`, HHI étant la somme des carrés des parts |

Niveaux : excellente (75 et plus), bonne (60), à surveiller (45), fragile. Un conseil s'affiche pour chaque facteur sous 60. Exemple : MER-2535 obtient 58, « à surveiller », point prioritaire la dynamique des ventes.

### 8.2 Assistant (`assistant.py`, `POST /api/assistant`)

Assistant déterministe, sans modèle de langage ni service externe : chaque réponse est calculée sur les transactions du commerçant, jamais inventée.

1. **Normalisation** : minuscules, accents et voyelles arabes retirés, formes de l'alif unifiées.
2. **Intention** : 13 intentions (encaissé, baisse, rejets, meilleurs moments, canaux, objectif, prévision, panier, santé, conseils, simulation, alertes, salutation), reconnues par des mots-clés en français, anglais, arabe et darija latine (« chhal », « 3lach », « wach ndir »…), pondérés par leur longueur. Un pourcentage accompagné d'une condition (« et si… 15 % ») oriente vers la simulation.
3. **Période** : aujourd'hui, hier, semaine, mois, mois dernier, 30 jours, trimestre.
4. **Langue de réponse** : arabe si la question est en écriture arabe, sinon anglais ou français selon les mots, sinon la langue de l'interface (darija latine).
5. **Réponse** : chiffres, explication (par exemple, une baisse décomposée en nombre de ventes, panier et rejets), liens vers les pages concernées et questions suivantes suggérées.

### 8.3 Rapport mensuel (`GET /api/rapport?mois=AAAA-MM`)

Indicateurs du mois et variations par rapport au mois précédent, encaissé jour par jour, canaux, objectif et date d'atteinte, santé, pics d'activité, alertes du mois et recommandations. La page s'imprime proprement (feuille de style d'impression) ou s'enregistre en PDF.

### 8.4 Espace administrateur (`/api/admin/...`)

- **Vue du réseau** : commerçants actifs, demandes à examiner, encaissé et taux de rejet du réseau avec variations, encaissé jour par jour, santé (moyenne et répartition), **commerçants à accompagner** (baisse au-delà de leur seuil, inactivité, rejets en hausse, ou score sous 50), **adoption du paiement électronique** (part de chaque canal mois par mois, avec l'évolution du mobile et du sans contact), encaissé par activité et par ville. Le portefeuille est calculé en une seule lecture des 62 derniers jours.
- **Demandes** : liste des demandes confirmées et des adresses en attente de code ; fiche avec informations, registre affiché dans la page, historique, décision.
- **Commerçants** : recherche, filtres par statut, score, encaissé sur 30 jours, variation sur 7 jours, signaux ; fiche avec indicateurs, alertes, dernières transactions, suspension et réactivation.
- **Journal d'audit** : toutes les décisions, de la plus récente à la plus ancienne ; l'historique de chaque commerçant apparaît aussi dans sa fiche.

### 8.5 Caisses (`/api/caisses`)

Chaque transaction porte sa caisse. « Mon commerce » liste les caisses avec leurs chiffres des 30 derniers jours (encaissé, transactions, taux de refus, part de l'encaissé, dernière transaction) ; on peut en ajouter (12 au plus, une seule caisse en ligne), les renommer, les désactiver (la dernière caisse de comptoir active est protégée). Les transactions se filtrent par caisse, l'export CSV et le relevé imprimable l'indiquent, les encaissements ont un tableau par caisse, et la fiche administrateur d'un commerçant aussi.

### 8.6 Notifications

- **Dans l'application** : l'interface interroge chaque minute (et après chaque action de démonstration) `GET /commercant/notifications`, une version légère des alertes en cours. Une alerte jamais vue s'affiche en bandeau et dans la cloche.
- **Sur l'appareil** : si le commerçant l'autorise, la même alerte devient une notification du système (téléphone ou ordinateur), par le service worker `sw.js` ; un clic ouvre la page Alertes.
- **Par e-mail, tout de suite** (option dans « Mon commerce ») : à l'activation, les alertes en cours partent immédiatement ; ensuite, une vérification a lieu juste après chaque ajout de transactions simulées et toutes les `MP_NOTIF_MINUTES` minutes (2 par défaut). Chaque alerte n'est envoyée qu'une fois (`alert_notifications`), dans la langue choisie au moment du réglage, avec son niveau (critique, attention…), son explication et un bouton « Voir mes alertes » vers `MP_APP_URL/alertes` ; objet « Merchant Pay : titre de l'alerte (commerce) », ou le nombre d'alertes s'il y en a plusieurs. **Adresse de réception** au choix (`alert_email`, sinon l'adresse du compte) : une nouvelle adresse reçoit les alertes en cours. Les adresses de démonstration (`.test`) ne reçoivent rien et l'interface invite à saisir la sienne. Un bouton envoie un e-mail de test. Les réponses aux demandes de financement partent à la même adresse.

- **Ce qui s'est passé** : chaque envoi est noté sur le compte (date, adresse, résultat, nombre d'alertes) et « Mon commerce » l'affiche sous l'interrupteur : envoyé, resté dans le terminal (adresse de démonstration `.test` ou aucun serveur d'e-mails), ou échec. L'activation et le changement d'adresse envoient les alertes en cours **avant** de répondre, et l'écran dit le résultat (« 2 alertes envoyées à … » ou « aucune nouvelle alerte pour l'instant »). Si l'adresse de réception est celle qui envoie (`MP_SMTP_FROM`), l'écran prévient que Gmail range un message envoyé à soi-même dans « Messages envoyés », et propose un alias (`prenom+alertes@gmail.com`). Une adresse de démonstration est signalée en tête, avec un bouton qui place le curseur dans le champ d'adresse.

### 8.7 Assistant vocal

Dans l'assistant, la langue choisie (sous la conversation, celle de l'interface par défaut) fixe la dictée (reconnaissance vocale du navigateur : `fr-FR`, `ar-DZ` avec repli `ar-SA`, `en-US`), **la langue de la réponse** (`POST /assistant` avec `langue`) **et la voix**. La question dictée part toute seule à la fin de la phrase ; les réponses sont lues à voix haute par défaut (synthèse vocale, phrase par phrase, montants lus « dinars »), l'icône de haut-parleur coupe la lecture et chaque réponse a un bouton « Écouter ». Sans voix installée pour la langue, un message indique où l'ajouter (Mac, Windows). Les erreurs (micro refusé, pas de micro, pas de réseau, langue non prise en charge) sont expliquées ; sans prise en charge (Firefox), le micro est désactivé avec la raison. Les réponses, elles, restent calculées par Merchant Pay, sans service externe.

### 8.8 Contact, boîte à idées et messages

Le formulaire de contact de l'accueil (`POST /contact`) et la boîte à idées de l'espace commerçant (`POST /suggestions` : idée, problème ou autre) arrivent dans la page **Messages** de l'administrateur, avec un compteur des nouveaux messages ; chaque message peut être marqué lu, traité (inscrit au journal) ou remis en nouveau, et l'administrateur répond par e-mail. Le commerçant voit le suivi de ses propositions. L'accueil montre aussi le siège de SATIM (33, route de Ouled Fayet, Chéraga) sur une carte Google Maps.

### 8.9 Carte du réseau

La vue d'ensemble de l'administrateur place une bulle par wilaya (coordonnées des 58 chefs-lieux, `geo.py`, rapprochement de la ville saisie sans tenir compte des accents) : surface proportionnelle à l'encaissé de la période, rouge quand le taux de refus atteint 12 %, nombre de commerçants à surveiller dans l'infobulle. Fond de carte OpenStreetMap / CARTO, clair ou sombre selon le thème.

### 8.10 Relevé imprimable

`GET /transactions/impression` renvoie toutes les transactions filtrées (5 000 au plus) et leurs totaux, calculés sur l'ensemble. La page `/impression/transactions` les met en page (en-tête du commerce, filtres appliqués, totaux, tableau) et ouvre la fenêtre d'impression : « Enregistrer au format PDF » donne le fichier.

### 8.11 Accueil et vidéos

- **Vidéo de fond** : animation originale de 12 secondes en boucle (un paiement par carte sans contact puis par téléphone au TPE, ticket, notification « + 4 850 DA »), dessinée en SVG puis encodée en H.264 (`media/hero_ltr.mp4` et `hero_rtl.mp4`, 1,6 Mo chacune, servies par l'API sur `/media` avec la lecture par plages d'octets) ; la version arabe est composée en miroir. Un bouton met l'animation en pause ; si le système demande moins d'animations, seule l'image fixe s'affiche.
- **Vidéo de démonstration** (`demo.mp4`, 136 s) : les six étapes du scénario du cahier des charges, puis la probabilité de crédit (chapitre 7 : essai gratuit, bouton « Calculer ma probabilité », étapes du calcul, 93 % et `credit_accorde = 1`, données utilisées, nuage K-Means, financement, demande à décider côté banque) et plusieurs activités (chapitre 8 : ajout d'une activité, son tableau de bord, vue globale, résumé). Sur l'accueil, elle démarre seule (sans son) dès qu'elle est visible et se met en pause hors de l'écran ; les chapitres restent cliquables et le chapitre en cours affiche sa progression. Sous-titres en français, anglais et arabe (pistes WebVTT choisies selon la langue). Une copie avec sous-titres français incrustés est livrée à part.
- **Tutoriel commenté** : le bouton « Activer la voix » (geste de l'utilisateur, désactivé par défaut) reprend le chapitre en cours et lit chaque sous-titre à voix haute dans la langue choisie, au moment où il apparaît (synthèse vocale de l'appareil) ; si une phrase dépasse son sous-titre, la vidéo attend la fin de la phrase puis repart. Pause, changement de chapitre ou sortie de l'écran coupent la voix ; « Couper la voix » l'arrête.
- **Offres** : suivi des encaissements gratuit, Merchant Pay Crédit (prix lu sur `GET /offre`, réglable), banques et SATIM sur devis, avec la mise en avant du score de crédit ; deux questions sur le score et son prix dans la FAQ.
- **Réseau SATIM** : en bas de l'accueil, les membres du réseau de paiement électronique interbancaire (18 établissements, noms écrits en texte, sans reproduire de logo) défilent en continu (pause au survol ou par bouton, grille fixe si le système demande moins d'animations), avec les chiffres publiés par SATIM (18 banques, 4 044 598 cartes CIB, 1 379 DAB, 51 863 TPE, 516 sites marchands agréés), dans la langue choisie (`src/data/network.js`).
- **En-tête et pied de page** : logo et slogan agrandis, menu des sections avec la section en cours soulignée, menu repliable sur tablette et téléphone ; pied de page avec les coordonnées de SATIM (adresse, téléphones, fax, site, e-mails, LinkedIn, YouTube, Facebook), l'accès aux espaces, la notice de protection des données et le choix de la langue. « Comment ça marche » (quatre étapes) et des questions fréquentes complètent la page.

### 8.12 Merchant Pay Crédit (module complémentaire)

Score de confiance sur 100 calculé sur 5 mois de paiements électroniques (20 indicateurs relatifs à la catégorie et corrigés de la saison), forêt aléatoire calibrée choisie parmi quatre modèles, étiquette d'entraînement obtenue par K-Means sans historique de remboursement, garde-fous (démarrage à froid, auto-transactions, saisonnalité), explications en points, simulation, financement indicatif, demande de financement et décision de la banque, abonnement mensuel avec essai gratuit. Tout est détaillé dans [`CREDIT_SCORING.md`](CREDIT_SCORING.md) (et sa version PDF).

Depuis la version 7, rien n'est calculé sans le commerçant : le bouton « Calculer ma probabilité d'obtenir un crédit » (`POST /credit/calcul`) lit en arrière-plan les transactions de la fenêtre d'observation, calcule les 20 indicateurs de l'entraînement, applique le modèle et enregistre le résultat (`credit_calculs`). L'écran montre les quatre étapes avec les chiffres lus, la probabilité et `credit_accorde`, pourquoi, des conseils adaptés au niveau (plan chiffré sous 50 %), les données utilisées (20 indicateurs face aux médianes des commerces « crédit accordé » et « refusé », position, poids) et la construction de l'étiquette (nuage K-Means des 300 commerces de référence, `GET /credit/segmentation`, et la place du commerçant). Détails : section 10.1 de `CREDIT_SCORING.md`.

### 8.13 Plusieurs activités (`activities.py`, `/api/activites`)

Un commerçant peut gérer d'autres commerces depuis le même compte. Une activité est une ligne de `merchants` avec `owner_id` = le compte titulaire : elle a ses transactions, ses caisses, ses seuils, ses alertes, son tableau de bord et son score. Elle n'a ni e-mail ni mot de passe (`password_hash = '!'`, connexion refusée) : la session reste celle du titulaire.

- **Activité affichée** : l'interface envoie l'en-tête `X-Activite` (mémorisé dans le navigateur, effacé à la connexion et à la déconnexion). `deps.current_merchant` vérifie que l'activité appartient au compte, qu'elle est validée et que sa formule est en cours ; sinon l'en-tête est ignoré et le commerce principal est servi. Toutes les routes existantes (tableau de bord, transactions, encaissements, alertes, simulateur, rapport, crédit…) travaillent ainsi sur l'activité choisie, sans changement.
- **Réglages du compte** : adresse e-mail, nom du titulaire, alertes par e-mail, langue, mot de passe et abonnement Crédit sont ceux du titulaire (`deps.account_of`), quelle que soit l'activité affichée ; `PUT /commercant/moi` répartit les champs entre le compte et le commerce affiché. Les alertes de chaque activité partent à l'adresse du titulaire, avec le nom du commerce dans l'objet.
- **Formule** : `MP_ACTIVITE_PRIX_DA` par mois et par activité (1 900 par défaut ; 0 pour la gratuité), au plus `MP_ACTIVITES_MAX` activités ouvertes (5). Échéances mensuelles simulées (`subscription_payments.plan = 'activite'`). Résiliation : ouverte jusqu'à la fin de la période payée, puis expirée (données conservées, lecture impossible) ; réactivation avec une nouvelle échéance.
- **Démonstration** : à la création, option « 5 mois de transactions de démonstration » (même générateur que l'historique de démonstration, calé sur la catégorie).
- **Vue globale** (`GET /activites/synthese`) : pour la période choisie, chaque activité ouverte (encaissé, part, évolution par rapport à la période précédente, transactions, rejets, alertes en cours, dernière probabilité de crédit) et le total du compte ; encaissé des six derniers mois par activité.
- **Banque** : les activités apparaissent dans la liste des commerçants avec leur titulaire, et la page Crédit compte les activités ouvertes et leur revenu mensuel.

### 8.14 Résumé en un clic (`summary.py`, `GET /api/resume`)

Bouton « Résumé » sur le tableau de bord (`contexte=tableau`, période choisie), la vue globale (`contexte=global`) et le score crédit (rédigé par l'interface à partir du dernier calcul, avec les libellés de la page). Le texte est rédigé dans la langue de l'interface (`X-Lang` : français, anglais, arabe avec ses pluriels) à partir des mêmes calculs que la page : encaissé et évolution, refus, meilleur jour et créneau, canal principal, objectif du mois, alertes en cours, puis trois actions recommandées. Il se lit, s'écoute (voix du navigateur dans la langue choisie) ou se copie ; l'application mobile pourra l'utiliser telle quelle.

### 8.15 Autres outils

Projection de fin de mois (section 9), simulateur avec fourchette réaliste, projection sur 12 mois et mode inverse (section 10), transactions simulées en direct (10 ventes ou 10 paiements rejetés, retirables en un clic) pour montrer les indicateurs et les alertes réagir, export CSV.

## 9. Projection de fin de mois

1. Rythme récent : encaissé moyen par jour sur les 14 derniers jours.
2. Profil hebdomadaire : poids de chaque jour de semaine sur les 8 dernières semaines.
3. Projection : encaissé à date + Σ (rythme récent × poids du jour) sur les jours restants.
4. Incertitude : 2 000 simulations ; chaque jour restant est tiré parmi les jours passés du même jour de semaine, ramenés au rythme récent. Fourchette du 10e au 90e centile.

## 10. Simulateur

Activité de référence : 30 derniers jours, dernier mois complet ou moyenne des 3 derniers mois.

```
transactions simulées     = transactions × (1 + évolution des transactions)
taux d'acceptation simulé = taux d'acceptation + (taux de rejet − taux visé)   (option)
encaissé simulé           = transactions simulées × taux d'acceptation simulé
                            × panier moyen × (1 + évolution du panier)
```

Sans changement du panier ni des rejets, +15 % de transactions donne exactement +15 % d'encaissement (testé). Fourchette : 2 000 mois tirés des journées réelles. Mode inverse : évolution nécessaire pour atteindre un montant cible.

**Évolution sur 12 mois** : à partir du mois prochain, encaissé mensuel au rythme actuel et avec le scénario. Avec une mise en place progressive sur `n` mois (0, 3 ou 6), le mois `i` (de 1 à 12) reçoit `actuel + (simulé − actuel) × min(1, i ÷ n)`. Le gain cumulé est la somme des écarts mensuels (testé : montée régulière puis palier, total cohérent).

## 11. API

Routes préfixées par `/api` ; documentation interactive sur `/docs`. `X-Lang` (`fr`, `en`, `ar`) choisit la langue des textes ; `X-Activite` choisit l'activité affichée (section 8.13).

| Méthode | Route | Rôle |
|---|---|---|
| POST | `/auth/inscription` | Demande d'ouverture (multipart, registre de commerce) |
| POST | `/auth/verifier-email`, `/auth/renvoyer-code` | Confirmation de l'adresse, nouvel envoi du code |
| POST | `/auth/connexion`, `/auth/google`, `/auth/admin/connexion` | Connexion commerçant (e-mail ou Google), connexion administrateur |
| GET | `/meta` | Langues, statuts, canaux, catégories ; mode d'envoi des e-mails ; identifiant Google |
| POST | `/auth/mot-de-passe-oublie`, `/auth/reinitialiser-mot-de-passe` | Code de réinitialisation, nouveau mot de passe |
| GET, PUT | `/commercant/moi` | Fiche du commerçant, objectif, seuils, charges, alertes par e-mail |
| POST | `/commercant/mot-de-passe`, `/commercant/notifications/test` | Changer de mot de passe, e-mail d'alertes de test |
| GET | `/commercant/notifications` | Alertes en cours (version légère, interrogée chaque minute) |
| GET, POST, PUT | `/caisses`, `/caisses/{id}` | Caisses avec leurs chiffres, ajout, renommage, activation |
| GET | `/transactions`, `/transactions/{id}`, `/transactions/export`, `/transactions/impression` | Liste filtrée (dont par caisse) et paginée, détail, export CSV, relevé imprimable |
| GET | `/encaissements/synthese`, `/evolution`, `/comparaison` | Encaissements |
| GET | `/tableau-de-bord`, `/indicateurs`, `/benchmark`, `/prevision`, `/sante`, `/rapport` | Tableau de bord, indicateurs, santé, rapport mensuel |
| GET | `/alertes` | Alertes, diagnostic des refus, calendrier, recommandations |
| POST, GET | `/simulation/scenario`, `/simulation/objectif` | Simulateur, mode inverse |
| POST | `/simulation/injecter`, `/reinitialiser`, `/historique` | Transactions simulées |
| POST, GET | `/assistant`, `/assistant/suggestions` | Assistant |
| POST | `/contact` | Formulaire de contact public |
| POST, GET | `/suggestions` | Boîte à idées du commerçant et suivi |
| GET, POST | `/admin/messages`, `/admin/messages/{id}/statut` | Messages reçus, lu / traité |
| GET | `/admin/moi`, `/admin/vue-ensemble`, `/admin/journal` | Administrateur, vue du réseau, journal |
| GET, POST | `/admin/commercants`, `/admin/commercants/{id}` | Liste, fiche, création sur place |
| GET | `/admin/commercants/{id}/document` | Registre de commerce (consultation journalisée) |
| POST | `/admin/commercants/{id}/decision`, `/statut` | Validation ou refus, suspension ou réactivation |
| GET | `/offre` | Prix public de l'option crédit et durée de l'essai |
| GET | `/credit` | Abonnement, offre, fiche courte du modèle ; avec accès : le dernier calcul (score, avis, explications, données utilisées, plan, place K-Means, historique, financement), la liste des calculs, les nouvelles transactions depuis, les demandes |
| POST | `/credit/calcul` | « Calculer ma probabilité d'obtenir un crédit » : collecte, 20 indicateurs, modèle, enregistrement (402 sans abonnement) |
| GET | `/credit/segmentation` | Nuage K-Means des 300 commerces de référence (3 critères, étiquette), centres des groupes |
| GET, POST | `/activites` | Activités du compte, formule, échéances ; ajout d'une activité (option historique de démonstration) |
| POST | `/activites/{id}/resilier`, `/activites/{id}/reprendre` | Résiliation (fin de période), reprise |
| GET | `/activites/synthese` | Vue globale de toutes les activités sur la période |
| GET | `/resume?contexte=tableau|global` | Résumé rédigé dans la langue de l'interface |
| POST | `/credit/simulation` | Score recalculé avec un taux de rejet, des jours actifs ou une évolution des encaissements (402 sans abonnement) |
| POST | `/credit/demandes`, `/credit/demandes/{id}/annuler` | Demande de financement (montant, durée, objet), annulation |
| GET, POST | `/abonnement`, `/abonnement/essai`, `/souscrire`, `/resilier` | Abonnement Merchant Pay Crédit (prélèvements simulés) |
| GET | `/admin/credit`, `/admin/credit/compteurs`, `/admin/credit/{id}` | Portefeuille noté, synthèse, demandes, abonnements, fiche du modèle ; demandes en attente ; détail d'un commerçant |
| POST | `/admin/credit/demandes/{id}/decision` | Accord ou refus motivé, journalisé et envoyé par e-mail |

## 12. Tests et vérifications

- `cd backend && python -m pytest` : 82 tests de bout en bout sur une base isolée (aucun e-mail réel, aucune configuration personnelle lue).
- Version 7 : calcul à la demande (rien sans clic, 402 sans abonnement, données lues cohérentes avec la fenêtre, 20 indicateurs en six thèmes, trois critères K-Means, enregistrement et historique), plan chiffré pour un score faible, nuage K-Means (300 points, 50/50), activités (prix à accepter, échéance enregistrée, nom unique, données propres à l'activité, aucune connexion propre, activité d'un autre compte ignorée, réglages d'alerte partagés et objet nommant le commerce, abonnement Crédit commun, vue globale égale à la somme, résiliation et reprise, limite), résumés en trois langues sans « (s) », alertes envoyées dès l'activation avec l'état du dernier envoi, adresse de démonstration et même expéditeur signalés, revenu des activités côté banque, migration d'une base de la version 6. Navigateur : 48 parcours dont le calcul (étapes, probabilité, données, conseils, nuage), le résumé du crédit, l'ajout d'une activité, le changement d'activité, la vue globale et son résumé, la résiliation et la reprise, le résumé en arabe et les alertes ; axe-core sans aucune violation sur les nouveaux écrans (français clair, arabe sombre, anglais).
- Version 6 : jeu augmenté (7 colonnes, tri, identifiants, équilibre des profils), étiquette K-Means (150 / 150, une par commerçant, jointure), rapport et fichier du modèle, mêmes indicateurs à l'entraînement et en service, abonnement (essai, score, simulation, résiliation, souscription pendant l'essai sans prélèvement), garde-fous des commerçants de démonstration, demande de financement et décision de la banque (motif obligatoire pour un refus, pas de double décision), routes protégées, nouveau commerçant sans historique, alertes envoyées tout de suite à l'adresse choisie puis une seule fois, objet et bouton de l'e-mail, adresse invalide refusée, connexion de l'administration journalisée, prix public, fenêtre de calcul d'un commerçant récent. Navigateur : 26 parcours dont l'essai, la simulation, la demande, le dossier, l'abonnement, le refus motivé par la banque et sa réception par le commerçant ; commentaire vocal du tutoriel (ordre des phrases, attente de fin de phrase, arrêt) ; axe-core sans aucune violation sur toutes les pages, nouvelles comprises ; clés de traduction vérifiées dans les trois langues.
- Version 4 : identifiants uniformes et suite continue, caisses (chiffres, ajout, renommage, garde de la dernière caisse, limite de 12, isolation), relevé imprimable, mot de passe oublié (réponse identique pour une adresse inconnue, mauvais code, usage unique), changement de mot de passe, inscription Google par ticket (adresse imposée, sans mot de passe, ticket falsifié), diagnostic des refus (caisse 2 en trois langues), trésorerie, calendrier, bandeau et anomalies du tableau de bord, projection sur 12 mois, contact (champ piège, limite par heure), boîte à idées et messages, notifications (une seule fois par alerte, langue mémorisée), domaines réservés jamais écrits, carte du réseau, migration des anciens identifiants.
- Couverts depuis la version 1 : chaque indicateur est recalculé indépendamment avec pandas à partir du CSV et comparé à l'API. Sont aussi couverts : filtres, isolation entre commerçants, alertes du scénario, simulateur, transactions simulées, validation de chaque champ et du registre (type, taille, contenu), parcours complet demande → code → attente → validation → connexion, refus puis nouvelle demande, code e-mail (mauvais code, expiration, renvoi, limite d'essais, SMTP simulé, serveur qui refuse la connexion), Google (compte inconnu, compte relié), séparation des rôles, vue du réseau, décisions et journal, score de santé, assistant (intentions en trois langues et en darija), rapport mensuel, migration d'une ancienne base.
- Version 5 : audit d'accessibilité axe-core sans aucune violation sur les pages de connexion, d'inscription, de l'espace commerçant (français clair, arabe sombre) et de l'administration ; aller-retour de langue (français → arabe → français et l'inverse) comparé au pixel près avec un chargement direct, sur chaque page ; menus des langues toujours dans l'écran (téléphone, tablette, ordinateur, deux sens d'écriture) ; en-tête mesuré sans débordement de 360 à 1 536 px dans les trois langues ; lecture automatique de la démonstration vérifiée.
- Parcours vérifiés dans un navigateur automatisé : demande avec registre, mauvais puis bon code, connexion en attente, refus motivé, nouvelle demande, validation, génération de l'historique, suspension (session coupée) et réactivation, journal ; contact puis traitement par l'administrateur, mot de passe oublié avec le code reçu puis connexion, changement de mot de passe, caisse ajoutée, renommée et désactivée, e-mail de test, idée envoyée, alerte en direct après des rejets simulés, relevé imprimable ; toutes les pages en trois langues et deux thèmes, sur ordinateur et sur téléphone, sans erreur dans la console.

## 13. Limites et pistes

- Données fictives : volumes et saisonnalité sont des hypothèses à confronter à de vraies données SATIM.
- SQLite et le stockage local des registres suffisent pour la démo ; à l'échelle : PostgreSQL, stockage objet chiffré, cache des indicateurs.
- Google, l'envoi réel des e-mails, les fonds de carte, Google Maps et la dictée vocale nécessitent Internet ; Google n'accepte qu'une origine `localhost` ou HTTPS. La dictée fonctionne dans Chrome, Edge et Safari ; la lecture à voix haute dépend des voix installées sur l'appareil. Le téléphone n'est pas vérifié par SMS.
- Les notifications de l'appareil s'affichent tant que l'application est ouverte ; application fermée, c'est l'e-mail qui prévient (de vraies notifications push demanderaient HTTPS et un service d'envoi).
- Score de crédit : étiquette construite par K-Means faute de remboursements réels, population de référence synthétique, aucune visibilité sur les espèces ; voir les garde-fous et la feuille de route de `CREDIT_SCORING.md`.
- Pistes : application mobile (les routes, la langue, l'activité affichée et les résumés sont prêts à être réutilisés), vérification du registre auprès du CNRC, notifications push et SMS, rôles d'administrateur distincts (banque, SATIM), export des indicateurs du réseau, saisie des caisses depuis les terminaux réels.
