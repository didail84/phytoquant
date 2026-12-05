"""Socle Python : lot d'échange vers Roseau Gestion, base commune, plantages."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("PHYTOQUANT_DATA", tempfile.mkdtemp())
os.environ["DIDAIL_DOSSIER"] = tempfile.mkdtemp()

from phytoquant.engine.calcul import Parametres, calculer  # noqa: E402
from phytoquant.engine.chiffrage import chiffrer  # noqa: E402
from phytoquant.engine import reglages as REG, socle  # noqa: E402

R = REG.charger_reglages(); A = REG.charger_prix(); O = REG.charger_ouvrages(); F = REG.charger_fournisseurs()


def _chiffrage():
    p = Parametres(client="Commune de Saignon", commune="Saignon", reference="STEP-24", eh=24)
    r = calculer(p, R)
    return r, chiffrer(r, A, R, O, F)


def test_lot_reprend_toutes_les_lignes_et_les_montants():
    r, ch = _chiffrage()
    doc = socle.lot_depuis_chiffrage(ch, r)
    assert doc["format"] == "didail-lot" and doc["source"] == "PhytoQuant"
    lignes = [l for lot in doc["lots"] for l in lot["lignes"] if lot["titre"] != "Location de matériel"]
    attendues = [l for l in ch.lignes if float(l.quantite or 0) > 0 or l.designation]
    assert len(lignes) == len(attendues)
    # le total des fournitures (quantité × prix d'achat) se retrouve dans le lot, au centime près
    tot_lot = sum(l["qte"] * l["achat"] for l in lignes)
    tot_pq = sum(float(l.quantite or 0) * float(l.prix_achat or 0) for l in ch.lignes)
    assert abs(tot_lot - tot_pq) <= max(0.05, tot_pq * 1e-4)
    assert doc["titre"] == "STEP-24 Commune de Saignon Saignon"


def test_lot_lisible_par_roseau_gestion():
    """Le fichier produit est lu par l'import des métrés de Roseau Gestion (si son code est à côté)."""
    roseau = Path(os.environ.get("ROSEAU_DIR", Path(__file__).resolve().parents[2] / "gestion-affaires"))
    if not (roseau / "app" / "js" / "views-plus.js").exists():
        return  # Roseau Gestion absent de cet ordinateur : test sauté
    r, ch = _chiffrage()
    f = Path(tempfile.mkdtemp()) / "lot.json"
    socle.export_lot(ch, r, str(f))
    js = r"""
const fs=require('fs'),vm=require('vm');const c={console,Intl,Math,Date,JSON,Number,String,Object,Array,Set,Map,isFinite,parseFloat,TextEncoder};
c.window=c;c.document={querySelector:()=>null,querySelectorAll:()=>[]};vm.createContext(c);
for(const f of ['core.js','calc.js'])vm.runInContext(fs.readFileSync(process.argv[1]+'/app/js/'+f,'utf8'),c);
const src=fs.readFileSync(process.argv[1]+'/app/js/views-plus.js','utf8');const i=src.indexOf('function analyserMetres');let j=src.indexOf('\n}\n',i)+2;
vm.runInContext(src.slice(i,j),c);vm.runInContext('DB.d=DB.completer(DB.vide())',c);
const res=vm.runInContext('analyserMetres('+JSON.stringify(fs.readFileSync(process.argv[2],'utf8'))+',"lot.json")',c);
console.log(JSON.stringify({source:res.source,n:res.lignes.length,achat:res.lignes.reduce((s,l)=>s+l.qte*l.achat,0)}));"""
    out = subprocess.run(["node", "-e", js, str(roseau), str(f)], capture_output=True, text=True, check=True).stdout
    lu = json.loads(out)
    doc = json.loads(f.read_text(encoding="utf-8"))
    n = sum(len(l["lignes"]) for l in doc["lots"])
    assert lu["source"] == "PhytoQuant" and lu["n"] == n
    assert abs(lu["achat"] - sum(l["qte"] * l["achat"] for lot in doc["lots"] for l in lot["lignes"])) < 0.05


def test_base_commune_sans_doublon():
    r, _ = _chiffrage()
    socle.partager_projet(r.p)
    socle.partager_projet(r.p)
    b = socle.lire_base()
    assert [c["nom"] for c in b["client"]] == ["Commune de Saignon"]
    assert len(b["chantier"]) == 1 and b["chantier"][0]["client"] == "Commune de Saignon"
    # un nom écrit autrement (accents, majuscules) n'est pas recréé
    socle.enregistrer("client", {"nom": "commune de SAIGNON", "tel": "04 90 00 00 00"})
    b = socle.lire_base()
    assert len(b["client"]) == 1 and b["client"][0]["tel"] == "04 90 00 00 00"


def test_plantage_note_et_regroupe():
    d = Path(tempfile.mkdtemp())
    for _ in range(2):
        try:
            raise ValueError("pente négative")
        except ValueError as ex:
            e = socle.noter_plantage(d, ex, "3.1.0", "test")
    liste = json.loads((d / "plantages.json").read_text(encoding="utf-8"))
    assert len(liste) == 1 and liste[0]["fois"] == 2
    assert socle.lien_github(e).startswith("https://github.com/didail84/phytoquant/issues/new?title=%5BPlantage%5D")


def test_carrefour_inscription_envoi_activite():
    """Socle 3.0 : registre des logiciels, envoi dans la boîte de Roseau Gestion, activité."""
    r = socle.inscrire("3.2.0")
    assert r["logiciels"]["PhytoQuant"]["version"] == "3.2.0" and r["logiciels"]["PhytoQuant"]["socle"] == "3.0.0"
    lot = {"format": "didail-lot", "source": "PhytoQuant", "titre": "Saignon", "chantier": "Saignon",
           "lots": [{"titre": "Filtre", "lignes": [{"designation": "Gravier 2/6", "unite": "t", "qte": 12.5, "achat": 28}]}]}
    f = socle.deposer("Roseau Gestion", lot)
    assert f.parent.name == "Roseau_Gestion" and f.parent.parent.name == "Boite"
    c = json.loads(f.read_text(encoding="utf-8"))
    assert c["de"] == "PhytoQuant" and c["pour"] == "Roseau Gestion" and c["lots"][0]["lignes"][0]["qte"] == 12.5
    act = json.loads((socle.dossier_didail() / "activite.json").read_text(encoding="utf-8"))["activite"]
    assert act[0]["titre"].startswith("Envoyé vers Roseau Gestion") and act[0]["chantier"] == "Saignon"
