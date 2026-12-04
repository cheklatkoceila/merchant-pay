"""Merchant Pay Crédit : score de crédit calculé sur les paiements électroniques d'un commerçant.

Sans historique de remboursement de prêts, l'étiquette « crédit accordé » est créée objectivement par K-Means
(indicateurs de santé sur la fenêtre de performance), puis un modèle supervisé apprend à la prévoir à partir du
comportement passé (fenêtre d'observation). Modules :

- features.py : indicateurs par commerçant, communs à l'entraînement et à l'application ;
- generate.py : jeu de transactions synthétique (7 colonnes du cahier des charges) ;
- label.py    : étiquette credit_accorde par K-Means, 50 % / 50 % des commerçants ;
- train.py    : comparaison de modèles, calibration, évaluation, export du modèle (.pkl) ;
- service.py  : score d'un commerçant dans l'application (explications, garde-fous, simulation).

Reconstruire tout (jeu de données, étiquettes, modèle) depuis le dossier backend : python -m app.credit build
"""
