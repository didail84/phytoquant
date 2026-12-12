# PhytoQuant — fiche projet

Suite **Chantier**. Dépôt : `didail84/phytoquant`.

## État au 4 décembre 2026

- Version : **3.1.0** (3.0.0 = version livrée par Didier, premier envoi).
- Ce que fait le logiciel : Quantitatif matériaux et matériel des phyto-épurations Aquatiris et InphytO (ex-BlueSET), gabions, zone d’épandage DTU, chiffrage, plans DXF, 3D.
- Technique : Python 3 + PySide6 (Qt), lancé par Lancer_PhytoQuant.command / .bat ; installation par Installer_Mac.command / Installer_Windows.bat ; tests dans tests/ (pytest).

## Reste à faire

- Socle Python, suite : recherche universelle, profils, Réglages communs (le socle JavaScript ne s’applique pas à une application Qt).
- Valeurs de référence recopiées à la main (fiches Aquatiris / InphytO, DTU 64.1) et chantiers réels dans le banc d’essai.

## Socle Python (`phytoquant/engine/socle.py`)

- **Envoyer le chiffrage vers Roseau Gestion** (menu Fichier) : fichier « didail-lot » avec quantités, prix d’achat et heures par unité, lu par Roseau Gestion › Devis › Importer des métrés (vérifié par `tests/test_socle.py`, qui lance le vrai code de Roseau Gestion quand il est à côté).
- **Base commune** : le client et le chantier du projet sont ajoutés à `Documents/Didail/base-commune.json`, partagé avec les autres logiciels (même format que le socle JavaScript, sans doublon).
- **Plantages** : toute erreur imprévue est notée dans `plantages.json` (dossier des données) et peut être signalée sur GitHub en un clic.
- PhytoQuant avait déjà ses sauvegardes automatiques et ses mises à jour : inchangées.

## Contrôle qualité

`python -m pytest -q tests` : 41 tests (calculs, chiffrage, DXF, socle, démarrage réel de la fenêtre sans écran). GitHub les lance à chaque modification et joint le kit `PhytoQuant-installation.zip` à chaque release.

## Historique

- 2026-12-05 — **3.2.0** : socle 3.0 (Carrefour) — envoi direct du chiffrage dans la boîte de Roseau Gestion, inscription dans le registre des logiciels, activité ; « Enregistrer le lot (fichier) » conservé.

- 2026-12-04 — **3.1.0** : socle Python (envoi vers Roseau Gestion, base commune, plantages), banc d’essai sur GitHub, kit joint aux releases.

- 2026-12-04 : première mise en ligne du code sur GitHub.

## Propriété (2026-12-11)
- Mention « © DIDIER BELTRAN — Toute reproduction et modification du logiciel est interdite. » en bas de la fenêtre (barre d'état) et dans « À propos » — socle 3.2.0 pour les logiciels JavaScript, étiquette permanente de la barre d'état pour les logiciels Python. Licence : tous droits réservés (fichier `LICENSE`, `"license": "UNLICENSED"`), validé par Didier le 11/12/2026.

- 2026-12-12 — **3.3.0** : menu « Partager » (module commun partage_qt.py : WhatsApp, mail .eml, impression, PDF de l’écran, numérisation, pièces jointes, contacts communs Documents/Didail/contacts.json).
