@echo off
rem Ricrea da zero il database di prova (db.sqlite3) su Windows: cancella quello
rem vecchio, crea le tabelle con le migrazioni di app\migrations, carica i dati
rem di prova di scripts\popolamento.py e crea l'amministratore.
rem Tutti i dati di db.sqlite3 vanno persi.

rem si sposta nella cartella dello script: funziona anche con il doppio clic
cd /d "%~dp0"

echo Cancello il vecchio database...
if exist db.sqlite3 del db.sqlite3
rem del non segnala sempre gli errori: controllo che il file sia sparito
rem (resta se il sito e' acceso e lo sta usando)
if exist db.sqlite3 goto errore

echo Creo le tabelle...
python manage.py migrate || goto errore

echo.
echo Carico i dati di prova di scripts\popolamento.py...
python manage.py shell -c "exec(open('scripts/popolamento.py', encoding='utf-8').read())" || goto errore

echo.
echo Crea l'amministratore del sito:
python manage.py createsuperuser || goto errore

echo.
echo Fatto. Avvia il sito con:  python manage.py runserver
pause
exit /b 0

:errore
echo.
echo Operazione interrotta: leggi l'errore qui sopra.
pause
exit /b 1
