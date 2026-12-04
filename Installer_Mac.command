#!/bin/bash
# Installation de PhytoQuant sur Mac
# Double-cliquez sur ce fichier, ou dans le Terminal : bash Installer_Mac.command

cd "$(dirname "$0")" || exit 1
DIR="$(pwd)"

echo ""
echo "=============================================="
echo "   Installation de PhytoQuant (Mac)"
echo "=============================================="
echo ""

PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1; then
    if "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then
      PY="$(command -v "$c")"; break
    fi
  fi
done

if [ -z "$PY" ]; then
  echo "Python 3.9 ou plus récent est introuvable."
  echo "Installez-le depuis https://www.python.org/downloads/ puis relancez ce fichier."
  read -r -p "Appuyez sur Entrée pour fermer..."
  exit 1
fi
echo "Python trouvé : $PY ($("$PY" --version))"

echo ""
echo "1/3  Création de l'environnement..."
"$PY" -m venv .venv || { echo "Échec de création de l'environnement."; read -r -p "Entrée pour fermer..."; exit 1; }

echo "2/3  Installation des composants (quelques minutes la première fois)..."
.venv/bin/python -m pip install --upgrade pip >/dev/null
.venv/bin/python -m pip install -r requirements.txt || { echo "Échec de l'installation des composants. Vérifiez la connexion Internet."; read -r -p "Entrée pour fermer..."; exit 1; }

echo "3/3  Création de l'application dans Applications..."
APP="$HOME/Applications/PhytoQuant.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cat > "$APP/Contents/MacOS/PhytoQuant" <<EOF
#!/bin/bash
cd "$DIR"
exec "$DIR/.venv/bin/python" "$DIR/main.py" "\$@"
EOF
chmod +x "$APP/Contents/MacOS/PhytoQuant"
cat > "$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>PhytoQuant</string>
  <key>CFBundleDisplayName</key><string>PhytoQuant</string>
  <key>CFBundleIdentifier</key><string>fr.phytoquant.app</string>
  <key>CFBundleVersion</key><string>3.0.0</string>
  <key>CFBundleExecutable</key><string>PhytoQuant</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
EOF
chmod +x "$DIR/Lancer_PhytoQuant.command" 2>/dev/null

echo ""
echo "Installation terminée."
echo "PhytoQuant est dans le dossier Applications de votre compte (~/Applications)."
echo "Vous pouvez aussi double-cliquer sur Lancer_PhytoQuant.command."
echo "Important : ne déplacez pas ce dossier PhytoQuant après l'installation."
echo ""
read -r -p "Lancer PhytoQuant maintenant ? (o/n) " rep
if [ "$rep" = "o" ] || [ "$rep" = "O" ]; then
  open "$APP"
fi
