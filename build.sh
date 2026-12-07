#!/bin/sh
# Ricrea da zero il database di prova (db.sqlite3) su Linux: cancella quello
# vecchio, crea le tabelle con le migrazioni di app/migrations, carica i dati
# di prova di scripts/popolamento.py e crea l'amministratore.
# Tutti i dati di db.sqlite3 vanno persi.
#
#     sh build.sh

set -e                  # se un comando fallisce, lo script si ferma
cd "$(dirname "$0")"    # funziona anche se lo lanci da un'altra cartella

echo "Cancello il vecchio database..."
rm -f db.sqlite3

echo "Creo le tabelle..."
python3 manage.py migrate

echo
echo "Carico i dati di prova di scripts/popolamento.py..."
python3 manage.py shell -c "exec(open('scripts/popolamento.py', encoding='utf-8').read())"

echo
echo "Crea l'amministratore del sito:"
python3 manage.py createsuperuser

echo
echo "Fatto. Avvia il sito con:  python3 manage.py runserver"
