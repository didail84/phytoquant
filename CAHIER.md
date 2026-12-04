# PhytoQuant — fiche projet

Suite **Chantier**. Dépôt : `didail84/phytoquant`.

## État au 4 décembre 2026

- Version mise en ligne : **3.0.0**, telle que livrée par Didier (code du kit d’installation, sans modification).
- Ce que fait le logiciel : Quantitatif matériaux et matériel des phyto-épurations Aquatiris et InphytO (ex-BlueSET), gabions, zone d’épandage DTU, chiffrage, plans DXF, 3D.
- Technique : Python 3 + PySide6 (Qt), lancé par Lancer_PhytoQuant.command / .bat ; installation par Installer_Mac.command / Installer_Windows.bat ; tests dans tests/ (pytest).

## Reste à faire

- Le socle 2.0 est en JavaScript : pour PhytoQuant (Python), reprendre ses fonctions en Python (sauvegardes automatiques, historique, recherche, profils, contrôle qualité qualite.py comme TrailMaster Pro).
- Export des lots au format « didail-lot » vers Devis Global.
- Fabrication automatique des installateurs par GitHub Actions (aujourd’hui : kit d’installation).

## Historique

- 2026-12-04 : première mise en ligne du code sur GitHub.
