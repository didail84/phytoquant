# PhytoQuant — version 3.1.0

Nouveau en 3.1.0 : menu Fichier › « Envoyer le chiffrage vers Roseau Gestion » (quantités, prix d’achat et heures repris par l’import des métrés de Roseau Gestion) ; client et chantier partagés avec les autres logiciels (base commune) ; erreurs imprévues notées et signalables sur GitHub en un clic.

Logiciel de quantitatif, chiffrage et dossiers pour l'assainissement, sur Mac et Windows 11 :

- **Filières** : filtres plantés agréés Aquatiris (FV + FH, FV seul) et InphytO Phytostation, fosse toutes eaux + épandage, filtres à sable drainé et non drainé, tertre d'infiltration, micro-station, et **collectif** à filtres plantés 2 étages (plus de 20 EH).
- **Plan de positionnement** : fond de plan PDF ou image, calage de l'échelle, ouvrages déplaçables à la souris, arbres, limites de propriété, captages, point de rejet, mesures.
- **Distances réglementaires** vérifiées en direct (5 m de l'habitation, 3 m des limites et des arbres, 35 m d'un captage).
- **Altimétrie et profil en long** : pentes, écoulement gravitaire ou poste de relevage avec HMT, tranchées de réseaux.
- **Chiffrage** : bibliothèque de prix, temps de main-d'œuvre, locations d'engins, frais généraux, marge, TVA.
- **Conditionnements** : barres, big-bags, couronnes, calepinage des rouleaux EPDM et géotextile.
- **Documents** : devis PDF à l'en-tête de l'entreprise, dossier SPANC, bons de commande par fournisseur, rapport de chantier, export Excel complet, planning.
- **Comparatif** des filières possibles pour un même projet, du moins cher au plus cher.
- **Parc des installations** : fiches, interventions, contrats d'entretien, échéances (entretien, faucardage, curage, vidange), import et export Excel.

**Nouveautés de la version 3**
- **Réalisé** : heures et achats réels par lot, import du fichier de pointage (CSV / Excel), dépassements et résultat estimé.
- **Ouvrages composés** (mur de gabions, tranchée EP, clôture, engazonnement…) : une ligne de devis, détail des fournitures au quantitatif.
- **Transport des granulats** : fournisseurs et offres, moins cher rendu chantier, nombre de rotations ; **prix lissés** (moyenne de l'historique + hausse prévue).
- **Étude de sol** : test de Porchet (niveau constant ou variable), perméabilité moyenne, filières possibles.
- **Fond de plan IGN** (photo aérienne ou plan) + **cadastre automatique** à partir de l'adresse ; import / export **DXF** ; **lecture du plan par l'IA Gemini** (estimation à vérifier).
- **Vue 3D** du projet (aussi dans les PDF).
- **Mode terrain** : rapport d'intervention sur téléphone (photos, cases, signature) par le Wi-Fi, rangé en PDF dans le parc.
- **Entretien** : tournée optimisée sur carte, courriel de rappel, analyses DBO5 / DCO / MES avec seuils et export pour AquaSol.
- **Marchés publics** : BPU / DQE / DPGF Excel et mémoire technique Word (IA ou texte type).
- **Export Everwin** (CSV ou Excel) du devis.
- **Filières** : création de filières personnalisées et import de la liste officielle des agréments.
- Thème sombre, sauvegarde complète en un fichier, copies automatiques quotidiennes, recherche de mise à jour au démarrage, page Claude de consultation.

---

## 1. Avant d'installer (une seule fois par ordinateur)

Il faut **Python 3.10 à 3.13 (3.12 conseillé)** : https://www.python.org/downloads/

- **Windows** : pendant l'installation de Python, cochez **« Add python.exe to PATH »**.
- **Mac** : installez le paquet `.pkg` proposé sur le site.

## 2. Installer ou mettre à jour

Dézippez `PhytoQuant-installation.zip` là où vous voulez garder le logiciel (par exemple dans Documents). Pour une mise à jour depuis la version 1 ou 2, remplacez simplement l'ancien dossier par le nouveau : vos projets `.phyto` restent lisibles.

### Windows 11
1. Ouvrez le dossier `PhytoQuant`, double-cliquez sur **`Installer_Windows.bat`**.
2. Si Windows affiche « Windows a protégé votre ordinateur » : **Informations complémentaires** › **Exécuter quand même**.
3. Un raccourci **PhytoQuant** est créé sur le Bureau.

### Mac
1. Clic droit sur le dossier `PhytoQuant` › **Nouveau terminal au dossier**.
2. Tapez `bash Installer_Mac.command` puis Entrée.
3. PhytoQuant apparaît dans le dossier *Applications* de votre compte.

Ne déplacez plus le dossier après l'installation (sinon relancez l'installateur).

## 3. Prise en main

La colonne de gauche donne accès à **Projet**, **Parc des installations**, **Prix et ouvrages**, **Filières** et **Réglages**.

**À faire une fois** :
1. **Réglages** : nom, adresse, SIRET, logo, taux horaire, effectif, frais généraux, marge, TVA, engins et prix de location. Cliquez sur *Enregistrer les réglages*.
2. **Réglages** (suite) : *Localiser l'entreprise* (départ des tournées et du transport), clé **Gemini** (lien *Obtenir une clé gratuite*, puis *Tester la clé*), coûts du camion, thème.
3. **Prix et ouvrages** › *Fournisseurs et offres* : *Localiser* chaque carrière / négoce et saisir leurs prix rendus départ.
4. **Prix** : remplacez les prix d'exemple par vos tarifs (ou *Exporter Excel*, modifiez, puis *Importer Excel*). Cliquez sur *Enregistrer*.

**Pour chaque chantier** (page Projet) :
1. Panneau de gauche : client, filière, EH, exutoire, puis les réglages utiles (les blocs s'adaptent à la filière).
2. Onglet **Plan de positionnement** :
   - *Importer un fond (PDF / image)* puis *Caler l'échelle* : cliquez deux points d'une cote connue et saisissez la distance réelle.
   - Glissez la maison et les ouvrages à leur place (touche **R** ou clic droit pour tourner).
   - Ajoutez arbres, captages, limites de propriété (double-clic pour finir) et le point de rejet.
   - Cochez **Mesurer les liaisons sur le plan** pour que les longueurs de tuyaux viennent du plan.
   - La liste à droite donne les liaisons et les distances réglementaires (✔ / ✖).
3. **Altimétrie** (panneau de gauche) : cochez *Vérifier l'écoulement avec les cotes* et saisissez les cotes du terrain. L'onglet **Profil en long** montre les pentes et les postes de relevage nécessaires.
4. Onglets **Quantitatif**, **Chiffrage**, **Planning**, **Comparatif** : tout se recalcule en direct.
5. Barre du haut : **Devis PDF**, **Dossier SPANC PDF**, **Bons de commande PDF**, **Rapport de chantier PDF**, **Exporter en Excel**.
6. Une fois le chantier réalisé : **Ajouter au parc des installations**.

Chaque ligne du quantitatif indique son origine : **Agrément**, **DTU 64.1**, **Calcul**, **À confirmer** ou **Info**.

## 4. Où sont mes données ?

Vos prix, réglages et le parc des installations sont dans le dossier :
- Mac : `~/Library/Application Support/PhytoQuant`
- Windows : `%APPDATA%\PhytoQuant`

Menu **Aide › Ouvrir le dossier de mes données**. Une copie automatique est faite chaque jour dans `sauvegardes` (10 gardées). Pour changer d'ordinateur ou consulter le parc dans la page Claude : **Réglages › Sauvegarde › Exporter…**. Les projets `.phyto` sont enregistrés où vous le choisissez ; le fond de plan y est inclus.

Les données techniques des filières (surfaces, couches, épaisseurs) sont dans `phytoquant/data/filieres.json`.

## 5. En cas de souci

| Message | Solution |
|---|---|
| « Python introuvable » | Installer Python (étape 1), en cochant *Add python.exe to PATH* sur Windows. |
| « Échec de l'installation des composants » | Vérifier la connexion Internet et relancer l'installateur. |
| Le raccourci ne fait rien après avoir déplacé le dossier | Relancer l'installateur depuis le nouvel emplacement. |
| Windows : le logiciel refuse de démarrer | Installer le *Microsoft Visual C++ Redistributable* (x64). |
| Fond IGN / cadastre / localisation impossibles | Ces services demandent Internet (réseau d'entreprise parfois filtré) : réessayer ailleurs ou importer un PDF. |
| Mode terrain : le téléphone n'ouvre pas la page | Téléphone et ordinateur sur le même Wi-Fi ; autoriser PhytoQuant dans le pare-feu (Windows le demande au premier lancement). |
| Gemini répond « clé refusée » | Recoller la clé dans Réglages, ou changer de modèle. |
| Un article est signalé « absent de la bibliothèque » | Ajouter ce code dans la page Prix. |

## Structure du dossier

```
PhytoQuant/
├── Installer_Mac.command / Lancer_PhytoQuant.command
├── Installer_Windows.bat / Lancer_PhytoQuant.bat
├── main.py, requirements.txt, version.json
├── phytoquant/
│   ├── data/          filieres.json, prix_defaut.json, reglages_defaut.json
│   ├── engine/        calcul, chiffrage, parc, export, porchet, transport, suivi, IGN, IA, DXF, marchés, terrain, sauvegarde
│   └── ui/            fenêtre, formulaire, plan, profil, chiffrage, parc, prix
└── tests/             python -m pytest
```

Les quantités et les prix sont indicatifs : vérifiez-les avec les guides de pose des fabricants, l'étude de sol et le SPANC. Les valeurs du module collectif sont à faire valider par le bureau d'études.
