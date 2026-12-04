#!/bin/bash
# Lance PhytoQuant sur Mac (après Installer_Mac.command)
cd "$(dirname "$0")" || exit 1
if [ ! -x ".venv/bin/python" ]; then
  echo "PhytoQuant n'est pas encore installé : lancez d'abord Installer_Mac.command."
  read -r -p "Entrée pour fermer..."
  exit 1
fi
exec .venv/bin/python main.py "$@"
