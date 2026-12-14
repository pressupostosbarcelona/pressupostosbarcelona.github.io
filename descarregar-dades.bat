@echo off
rem Baixa els fitxers d'Open Data BCN, comprova que quadren i els puja a GitHub.
rem Doble clic quan GitHub avisi que hi ha dades noves.
cd /d "%~dp0"
git pull || goto error
python -m pip install --quiet --upgrade -r requirements.txt || goto error
python -m pipeline.descarregar || goto error
python -m pipeline.normalitzar || goto error
python -m pipeline.verificar || goto error
git add dades
git commit -m "Dades actualitzades" && git push
echo.
echo Fet. Les dades s'han pujat.
pause
exit /b 0
:error
echo.
echo Hi ha hagut un error. Copia el text de dalt i passa'l a Claude.
pause
exit /b 1
