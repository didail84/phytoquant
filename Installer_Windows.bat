@echo off
setlocal
cd /d "%~dp0"
title Installation de PhytoQuant

echo.
echo ==============================================
echo    Installation de PhytoQuant (Windows)
echo ==============================================
echo.

set "PY="
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
  if not errorlevel 1 set "PY=py -3"
)
if not defined PY (
  where python >nul 2>nul
  if not errorlevel 1 (
    python -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
    if not errorlevel 1 set "PY=python"
  )
)
if not defined PY (
  echo Python 3.9 ou plus recent est introuvable.
  echo Installez-le depuis https://www.python.org/downloads/
  echo IMPORTANT : cochez "Add python.exe to PATH" pendant l'installation.
  echo Puis relancez ce fichier.
  pause
  exit /b 1
)
echo Python trouve : %PY%

echo.
echo 1/3  Creation de l'environnement...
%PY% -m venv .venv
if errorlevel 1 (
  echo Echec de creation de l'environnement.
  pause
  exit /b 1
)

echo 2/3  Installation des composants (quelques minutes la premiere fois)...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo Echec de l'installation des composants. Verifiez la connexion Internet.
  pause
  exit /b 1
)

echo 3/3  Creation du raccourci sur le Bureau...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d=[Environment]::GetFolderPath('Desktop'); $w=New-Object -ComObject WScript.Shell; $s=$w.CreateShortcut((Join-Path $d 'PhytoQuant.lnk')); $s.TargetPath='%~dp0.venv\Scripts\pythonw.exe'; $s.Arguments=[char]34+'%~dp0main.py'+[char]34; $s.WorkingDirectory='%~dp0'; $s.Description='PhytoQuant - quantitatif phyto-epuration'; $s.Save()"

echo.
echo Installation terminee.
echo Un raccourci PhytoQuant a ete cree sur le Bureau.
echo Vous pouvez aussi double-cliquer sur Lancer_PhytoQuant.bat.
echo Important : ne deplacez pas ce dossier PhytoQuant apres l'installation.
echo.
choice /c ON /m "Lancer PhytoQuant maintenant"
if errorlevel 2 goto fin
start "" ".venv\Scripts\pythonw.exe" "%~dp0main.py"
:fin
endlocal
