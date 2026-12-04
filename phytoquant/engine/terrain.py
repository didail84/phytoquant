"""Mode terrain : petit serveur web local pour remplir un rapport d'intervention depuis un téléphone (même Wi-Fi).

Pages en HTML simple compatibles avec les vieux navigateurs (pas de JavaScript moderne).
"""
from __future__ import annotations

import base64
import datetime as dt
import html
import json
import random
import socket
import threading
import urllib.parse
from email.parser import BytesParser
from email.policy import default as politique
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, List, Optional

E = html.escape
TAILLE_MAX = 80 * 1024 * 1024

CONTROLES = ["Regards et répartiteur propres", "Alimentation et alternance des lits correctes", "Pas de stagnation en surface",
             "État des roseaux / végétation satisfaisant", "Pas d'odeur anormale", "Sortie claire, sans dépôt",
             "Ventilations et cheminées en place", "Clôture / grille de protection en état"]
TYPES = ["Entretien", "Faucardage", "Curage", "Vidange", "Contrôle", "Dépannage", "Mise en service", "Autre"]

CSS = """body{font-family:-apple-system,Helvetica,Arial,sans-serif;margin:0;background:#EEF2EF;color:#18231F;font-size:17px}
h1{background:#2E6A57;color:#fff;margin:0;padding:14px 16px;font-size:20px}
.c{padding:12px 16px}.b{background:#fff;border:1px solid #D3DCD7;border-radius:8px;padding:12px;margin-bottom:12px}
a.i{display:block;background:#fff;border:1px solid #D3DCD7;border-radius:8px;padding:12px;margin-bottom:8px;color:#18231F;text-decoration:none}
a.i small{color:#5B6B64;display:block}label{display:block;margin:10px 0 4px;font-weight:600}
input[type=text],input[type=number],input[type=date],select,textarea{width:100%;box-sizing:border-box;font-size:17px;padding:8px;border:1px solid #B9C5BF;border-radius:6px}
.ck{font-weight:400;margin:8px 0}.ck input{width:22px;height:22px;vertical-align:middle;margin-right:8px}
button{background:#2E6A57;color:#fff;border:0;border-radius:8px;font-size:18px;padding:14px;width:100%;margin-top:14px}
canvas{background:#fff;border:1px dashed #5B6B64;border-radius:6px;width:100%;height:180px;touch-action:none}
.e{background:#FBEBD2;color:#9A5B00;padding:8px;border-radius:6px}.ok{background:#E1F1E6;color:#2E7D4F;padding:12px;border-radius:8px}"""

JS_SIGNATURE = """<script>
(function(){var c=document.getElementById('sig');if(!c)return;var x=c.getContext('2d');var d=false;
function taille(){var r=c.getBoundingClientRect();c.width=r.width;c.height=r.height;x.lineWidth=2.5;x.lineCap='round';x.strokeStyle='#18231F';}
taille();function pos(e){var r=c.getBoundingClientRect();var t=e.touches?e.touches[0]:e;return{x:t.clientX-r.left,y:t.clientY-r.top};}
function deb(e){d=true;var p=pos(e);x.beginPath();x.moveTo(p.x,p.y);if(e.preventDefault)e.preventDefault();}
function bou(e){if(!d)return;var p=pos(e);x.lineTo(p.x,p.y);x.stroke();if(e.preventDefault)e.preventDefault();}
function fin(){d=false;document.getElementById('signature').value=c.toDataURL('image/png');}
c.addEventListener('mousedown',deb);c.addEventListener('mousemove',bou);document.addEventListener('mouseup',fin);
c.addEventListener('touchstart',deb);c.addEventListener('touchmove',bou);c.addEventListener('touchend',fin);
document.getElementById('effacer').onclick=function(){x.clearRect(0,0,c.width,c.height);document.getElementById('signature').value='';return false;};
})();</script>"""


def ip_locale() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


class ServeurTerrain:
    def __init__(self, port: int, dossier: Path, installations: Callable[[], List[dict]],
                 recu: Callable[[int, dict, str], None]):
        self.port = port
        self.dossier = Path(dossier)
        self.installations = installations
        self.recu = recu
        self.code = f"{random.randint(0, 9999):04d}"
        self.httpd: Optional[ThreadingHTTPServer] = None
        self.thread: Optional[threading.Thread] = None

    @property
    def adresse(self) -> str:
        return f"http://{ip_locale()}:{self.port}/?code={self.code}"

    def demarrer(self):
        serveur = self

        class Gestion(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _page(self, titre, corps, code=200):
                txt = (f"<!doctype html><html lang='fr'><head><meta charset='utf-8'><meta name='viewport' "
                       f"content='width=device-width,initial-scale=1'><title>{E(titre)}</title><style>{CSS}</style></head>"
                       f"<body><h1>{E(titre)}</h1><div class='c'>{corps}</div></body></html>").encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(txt)))
                self.end_headers()
                self.wfile.write(txt)

            def _autorise(self, qs) -> bool:
                return qs.get("code", [""])[0] == serveur.code

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                qs = urllib.parse.parse_qs(u.query)
                if not self._autorise(qs):
                    return self._page("PhytoQuant", "<p class='e'>Code d'accès manquant : scannez le QR code affiché dans PhytoQuant.</p>", 403)
                code = serveur.code
                if u.path in ("/", ""):
                    lst = serveur.installations()
                    corps = "<p>Choisissez l'installation :</p>"
                    for i in lst:
                        corps += (f"<a class='i' href='/i/{i['id']}?code={code}'><b>{E(i['client'] or '?')}</b>"
                                  f"<small>{E(i.get('commune') or '')} · {E(i.get('filiere_nom') or '')}"
                                  f"{' · ' + E(i['echeance']) if i.get('echeance') else ''}</small></a>")
                    if not lst:
                        corps += "<p class='e'>Aucune installation dans le parc.</p>"
                    return self._page("Interventions", corps)
                if u.path.startswith("/i/"):
                    try:
                        iid = int(u.path.split("/")[2])
                    except (ValueError, IndexError):
                        return self._page("Erreur", "<p class='e'>Installation inconnue.</p>", 404)
                    ins = next((i for i in serveur.installations() if i["id"] == iid), None)
                    if not ins:
                        return self._page("Erreur", "<p class='e'>Installation inconnue.</p>", 404)
                    return self._page(ins["client"] or "Intervention", formulaire(ins, code))
                return self._page("Erreur", "<p class='e'>Page inconnue.</p>", 404)

            def do_POST(self):
                u = urllib.parse.urlparse(self.path)
                qs = urllib.parse.parse_qs(u.query)
                if not self._autorise(qs):
                    return self._page("PhytoQuant", "<p class='e'>Code d'accès refusé.</p>", 403)
                try:
                    iid = int(u.path.split("/")[2])
                    n = int(self.headers.get("Content-Length", "0"))
                    if n > TAILLE_MAX:
                        return self._page("Erreur", "<p class='e'>Envoi trop lourd : réduisez le nombre de photos.</p>", 413)
                    corps = self.rfile.read(n)
                    donnees, fichiers = lire_formulaire(self.headers.get("Content-Type", ""), corps)
                    dossier = serveur.enregistrer(iid, donnees, fichiers)
                    serveur.recu(iid, donnees, str(dossier))
                except Exception as ex:  # le téléphone doit toujours recevoir une réponse lisible
                    return self._page("Erreur", f"<p class='e'>Le rapport n'a pas pu être enregistré ({E(str(ex))}).</p>", 500)
                return self._page("Rapport enregistré",
                                  f"<p class='ok'>Rapport enregistré dans PhytoQuant ({len(fichiers)} photo(s)).</p>"
                                  f"<a class='i' href='/?code={serveur.code}'>Autre intervention</a>")

        self.httpd = ThreadingHTTPServer(("0.0.0.0", self.port), Gestion)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def arreter(self):
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()
            self.httpd = None

    def enregistrer(self, iid: int, donnees: dict, fichiers: list) -> Path:
        horo = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        d = self.dossier / str(iid) / horo
        d.mkdir(parents=True, exist_ok=True)
        photos = []
        for i, (nom, data) in enumerate(fichiers, 1):
            ext = (Path(nom).suffix or ".jpg").lower()
            if ext not in (".jpg", ".jpeg", ".png", ".heic", ".gif", ".webp"):
                ext = ".jpg"
            f = d / f"photo_{i}{ext}"
            f.write_bytes(data)
            photos.append(f.name)
        sig = donnees.pop("signature", "")
        if sig.startswith("data:image/png;base64,"):
            (d / "signature.png").write_bytes(base64.b64decode(sig.split(",", 1)[1]))
            donnees["signature"] = "signature.png"
        donnees["photos"] = photos
        (d / "rapport.json").write_text(json.dumps(donnees, ensure_ascii=False, indent=1), encoding="utf-8")
        return d


def formulaire(ins: dict, code: str) -> str:
    auj = dt.date.today().isoformat()
    types = "".join(f"<option{' selected' if t == ins.get('type_defaut') else ''}>{t}</option>" for t in TYPES)
    controles = list(ins.get("entretien") or []) + CONTROLES
    cks = "".join(f"<label class='ck'><input type='checkbox' name='controle' value='{E(c)}'>{E(c)}</label>" for c in controles)
    return f"""<form method='post' action='/i/{ins['id']}?code={code}' enctype='multipart/form-data'>
<div class='b'><b>{E(ins['client'] or '')}</b><br>{E(ins.get('adresse') or '')} {E(ins.get('commune') or '')}<br>
<small>{E(ins.get('filiere_nom') or '')} · {E(str(ins.get('eh') or ''))} EH</small></div>
<div class='b'><label>Date</label><input type='date' name='date' value='{auj}'>
<label>Type d'intervention</label><select name='type'>{types}</select>
<label>Intervenant</label><input type='text' name='intervenant'>
<label>Durée (heures)</label><input type='number' step='0.25' name='duree_h' value='1'></div>
<div class='b'><b>Contrôles réalisés</b>{cks}</div>
<div class='b'><label>Hauteur de dépôt sur le filtre (cm)</label><input type='number' step='0.5' name='depot_cm'>
<label>Observations</label><textarea name='observations' rows='4'></textarea>
<label>Travaux ou suite à prévoir</label><textarea name='suite' rows='3'></textarea></div>
<div class='b'><label>Photos</label><input type='file' name='photos' accept='image/*' multiple></div>
<div class='b'><label>Nom du client présent</label><input type='text' name='signataire'>
<label>Signature du client</label><canvas id='sig'></canvas><input type='hidden' name='signature' id='signature'>
<a href='#' id='effacer'>Effacer la signature</a></div>
<button type='submit'>Enregistrer le rapport</button></form>{JS_SIGNATURE}"""


def lire_formulaire(content_type: str, corps: bytes):
    msg = BytesParser(policy=politique).parsebytes(b"Content-Type: " + content_type.encode("latin-1") + b"\r\n\r\n" + corps)
    donnees, fichiers, controles = {}, [], []
    if not msg.is_multipart():
        for k, v in urllib.parse.parse_qsl(corps.decode("utf-8", "replace")):
            if k == "controle":
                controles.append(v)
            else:
                donnees[k] = v
    else:
        for part in msg.iter_parts():
            nom = part.get_param("name", header="content-disposition")
            fname = part.get_filename()
            data = part.get_payload(decode=True) or b""
            if fname:
                if data:
                    fichiers.append((fname, data))
            elif nom == "controle":
                controles.append(data.decode("utf-8", "replace"))
            elif nom:
                donnees[nom] = data.decode("utf-8", "replace")
    donnees["controles"] = controles
    return donnees, fichiers
