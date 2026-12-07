# PCTO: progetti scuola-lavoro con tutor, studenti e professori


Sito Django per gestire il PCTO (Percorsi per le Competenze Trasversali e per l'Orientamento),
le ore che gli studenti delle superiori passano in azienda: le aziende pubblicano progetti,
gli studenti li scelgono, il tutor aziendale scrive il diario dello studente e il professore lo legge.

Progetto personale nato nel 2025,
ripreso a dicembre 2026 con controlli sui permessi, test e riordino del codice.

<table>
  <tr>
    <td><img src="docs/home.png" alt="La home page"></td>
    <td><img src="docs/studente_elenco.png" alt="L'elenco dei progetti che vede uno studente"></td>
  </tr>
  <tr>
    <td align="center">La home</td>
    <td align="center">Lo studente sceglie un progetto</td>
  </tr>
  <tr>
    <td><img src="docs/diario_tutor.png" alt="Il tutor scrive una pagina del diario di uno studente"></td>
    <td><img src="docs/professore.png" alt="Il professore vede i diari dei suoi studenti"></td>
  </tr>
  <tr>
    <td align="center">Il tutor scrive nel diario</td>
    <td align="center">Il professore segue i suoi studenti</td>
  </tr>
</table>

## Cosa fa ogni ruolo

- **Tutor aziendale**: pubblica i progetti (descrizione, requisiti, ore stimate, posti), vede chi ci lavora, scrive le pagine del diario dei suoi studenti, dichiara un progetto concluso o lo elimina.
- **Studente**: sceglie un progetto fra quelli con posti liberi, legge il suo diario, può lasciare il progetto, ma poi non può riprenderlo.
- **Professore**: legge i diari degli studenti che segue, senza poterci scrivere.
- **Amministratore**: dal pannello di Django crea gli account e assegna i diari ai professori. Non può cancellare un professore che ha dei diari: prima vanno assegnati a un altro.

Ognuno vede solo quello che gli spetta: chi prova ad aprire il progetto o il diario di un altro riceve un 404.
Il login accetta al massimo 5 tentativi al minuto per indirizzo IP.

## Provarlo in locale

Serve Python 3.12 (Django 5.0 funziona da Python 3.10 a 3.12).

Su Windows:

```
git clone https://github.com/naga272/pcto.git
cd pcto
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
build.bat
```

Su Linux e macOS:

```
git clone https://github.com/naga272/pcto.git
cd pcto
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
sh build.sh
```

Lo script di build cancella `db.sqlite3`, crea le tabelle, carica i dati di `scripts/popolamento.py`
e alla fine ti fa creare l'account dell'amministratore. Poi avvia il sito:

```
python manage.py runserver
```

e apri http://127.0.0.1:8000/.

Per provarlo non serve il file `.env`: se manca, `settings.py` usa i valori di `.env-example`.
Senza le credenziali di un server di posta, le email per recuperare la password vengono stampate
nel terminale di `runserver`. Per metterlo online crea un `.env` con una `SECRET_KEY` tua, `DEBUG="False"`
e il tuo dominio in `ALLOWED_HOSTS`.

### Account di prova

| Ruolo | Username |
|---|---|
| Tutor | `supv_mario`, `supv_luca`, `supv_paolo` |
| Professore | `prof_giulia`, `prof_lorenzo` |
| Studente | `studente1`, `studente2`, `studente3` |

Hanno tutti la stessa password, quella scritta in `scripts/popolamento.py`.

## Test

```
python manage.py test
```

I 22 test controllano i permessi di ogni ruolo, i posti dei progetti, l'abbandono, la conclusione
e l'eliminazione di un progetto, le protezioni del pannello admin, il limite dei tentativi di login
e le pagine pubbliche.



## author

naga272
