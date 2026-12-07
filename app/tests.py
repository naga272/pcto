"""
Test dei ruoli e delle regole del sito.
Si lanciano dalla cartella del progetto con:  python manage.py test

Django crea un database di prova a parte: db.sqlite3 non viene toccato.
"""
from unittest import mock

from django.core.cache import cache
from django.test import TestCase

from .models import (
    Azienda, BaseDataUser, Diario, Filiale, PaginaDiario,
    Progetto, Proff, Studente, SupervisoreAzienda
)

PASSWORD = "test123"


def crea_utente(username, ruolo, nome):
    return BaseDataUser.objects.create_user(
        username=username, password=PASSWORD,
        first_name=nome, last_name="Prova",
        ruolo=ruolo, codFiscale="XXXXXX00X00X000X",
        DataNascita="2000-01-01"
    )


class RuoliTest(TestCase):
    """
    Due tutor di aziende diverse (Mario e Luca),
    due professori (Giulia e Lorenzo)
    e tre studenti:
        Anna  lavora al progetto di Mario e la segue Giulia
        Bruno lavora al progetto di Luca, che non ha posti liberi,
              e lo segue Lorenzo
        Carla e' stata creata dall'admin: niente progetto e niente diario
    """

    @classmethod
    def setUpTestData(cls):
        def crea_tutor(username, nome, nome_azienda):
            azienda = Azienda.objects.create(
                piva="01234567890", nome=nome_azienda,
                descrizione=f"Descrizione di {nome_azienda}"
            )
            filiale = Filiale.objects.create(
                azienda=azienda, via="Via Roma", n_civico="1",
                comune="Verona", citta="Verona"
            )
            return SupervisoreAzienda.objects.create(
                user=crea_utente(username, "SUPV", nome), filiale=filiale
            )

        def crea_studente(username, nome, progetto, professore):
            studente = Studente.objects.create(
                user=crea_utente(username, "STUD", nome), progetto=progetto,
                matricola="S001", anno_scolastico=4,
                sezione="A", tot_ore_pcto=0
            )
            if professore:
                Diario.objects.create(studente=studente, professore=professore)
            return studente

        cls.mario = crea_tutor("mario", "Mario", "Officine Mario")
        cls.luca = crea_tutor("luca", "Luca", "Logistica Luca")
        cls.giulia = Proff.objects.create(
            user=crea_utente("giulia", "PROF", "Giulia")
        )
        cls.lorenzo = Proff.objects.create(
            user=crea_utente("lorenzo", "PROF", "Lorenzo")
        )

        cls.progetto_mario = Progetto.objects.create(
            supervisore=cls.mario, titolo="Gestionale interno",
            descrizione="Un gestionale per il magazzino",
            tempo_stimato=40, n_posti_disp=2, timestamp_creazione=0
        )
        cls.progetto_luca = Progetto.objects.create(
            supervisore=cls.luca, titolo="Percorsi dei camion",
            descrizione="Ottimizzare le consegne",
            tempo_stimato=40, n_posti_disp=0, timestamp_creazione=0
        )

        cls.anna = crea_studente(
            "anna", "Anna",
            cls.progetto_mario, cls.giulia
        )
        cls.bruno = crea_studente(
            "bruno", "Bruno", cls.progetto_luca, cls.lorenzo
        )
        cls.carla = crea_studente(
            "carla", "Carla", None, None
        )
        cls.diario_anna = cls.anna.diari.get()
        cls.diario_bruno = cls.bruno.diari.get()

    def entra(self, username):
        self.assertTrue(
            self.client.login(username=username, password=PASSWORD)
        )

    # --- tutor ---

    def test_tutor_scrive_nel_diario_dei_suoi_studenti(self):
        self.entra("mario")
        self.assertEqual(
            self.client.get(
                f"/diario/{self.diario_anna.id}/"
            ).status_code,
            200
        )
        self.client.post(
            f"/diario/{self.diario_anna.id}/",
            {"contenuto": "Oggi ha sistemato il login"}
        )
        self.assertTrue(
            PaginaDiario.objects.filter(
                diario=self.diario_anna,
                supervisore=self.mario
            ).exists()
        )

    def test_tutor_non_apre_i_diari_degli_altri(self):
        self.entra("luca")
        self.assertEqual(
            self.client.get(
                f"/diario/{self.diario_anna.id}/"
            ).status_code, 404
        )
        self.client.post(
            f"/diario/{self.diario_anna.id}/",
            {"contenuto": "Pagina falsa"}
        )
        self.assertFalse(
            PaginaDiario.objects.filter(
                contenuto="Pagina falsa"
            ).exists()
        )

    def test_tutor_pubblica_un_progetto(self):
        self.entra("mario")
        risposta = self.client.post("/new_project/", {
            "titolo": "Sito vetrina", "descrizione": "Il sito dell'officina",
            "requisiti": "HTML, CSS", "tempo_stimato": 30, "n_posti_disp": 3
        })
        self.assertRedirects(
            risposta,
            "/profile/",
            fetch_redirect_response=False
        )
        progetto = Progetto.objects.get(titolo="Sito vetrina")
        self.assertEqual(
            (progetto.supervisore, progetto.n_posti_disp),
            (self.mario, 3)
        )
        self.assertIsNotNone(progetto.timestamp_creazione)
        self.assertEqual(
            self.client.get(
                f"/progetto/n/{progetto.id}/"
            ).status_code, 200
        )

    def test_form_del_progetto_incompleto(self):
        self.entra("mario")
        risposta = self.client.post(
            "/new_project/", {"titolo": "Senza descrizione"}
        )
        self.assertEqual(risposta.status_code, 200)
        self.assertFalse(
            Progetto.objects.filter(titolo="Senza descrizione").exists()
        )

    def test_tutor_non_apre_i_progetti_degli_altri(self):
        self.entra("mario")
        self.assertEqual(
            self.client.get(
                f"/progetto/n/{self.progetto_luca.id}/"
            ).status_code, 404
        )

    def test_profilo_del_tutor(self):
        self.entra("mario")
        self.assertContains(
            self.client.get("/profile/"),
            "Descrizione di Officine Mario"
        )

    # --- professore ---

    def test_professore_vede_solo_i_suoi_studenti(self):
        self.entra("giulia")
        profilo = self.client.get("/profile/")
        self.assertContains(profilo, "Anna")
        self.assertNotContains(profilo, "Bruno")

    def test_professore_legge_ma_non_scrive(self):
        self.entra("giulia")
        diario = self.client.get(f"/diario/{self.diario_anna.id}/")
        self.assertEqual(diario.status_code, 200)
        self.assertNotContains(diario, "<textarea")
        self.assertEqual(
            self.client.get(
                f"/diario/{self.diario_bruno.id}/"
            ).status_code,
            404
        )
        self.client.post(
            f"/diario/{self.diario_anna.id}/",
            {"contenuto": "Scritta dal professore"}
        )
        self.assertFalse(
            PaginaDiario.objects.filter(
                contenuto="Scritta dal professore"
            ).exists()
        )

    def test_studente_prende_un_progetto(self):
        self.entra("carla")
        risposta = self.client.post(f"/progetto/n/{self.progetto_mario.id}/")
        self.assertRedirects(
            risposta,
            "/profile/",
            fetch_redirect_response=False
        )
        self.carla.refresh_from_db()
        self.progetto_mario.refresh_from_db()
        self.assertEqual(
            (self.carla.progetto, self.progetto_mario.n_posti_disp),
            (self.progetto_mario, 1)
        )

    def test_studente_senza_diario(self):
        self.entra("carla")
        self.assertContains(
            self.client.get("/profile/"),
            "Un gestionale per il magazzino"
        )
        self.assertEqual(
            self.client.get(
                f"/progetto/n/{self.progetto_mario.id}/"
            ).status_code, 200
        )

    def test_studente_con_progetto_non_vede_gli_altri(self):
        self.entra("anna")
        self.assertEqual(
            self.client.get(
                f"/progetto/n/{self.progetto_luca.id}/"
            ).status_code, 404
        )

    def test_progetto_senza_posti(self):
        self.entra("carla")
        risposta = self.client.post(f"/progetto/n/{self.progetto_luca.id}/")
        self.assertContains(risposta, "limite di studenti")
        self.carla.refresh_from_db()
        self.assertIsNone(self.carla.progetto)

    def test_abbandono_e_doppio_clic(self):
        self.entra("anna")
        self.assertRedirects(
            self.client.post("/profile/"),
            "/profile/",
            fetch_redirect_response=False
        )
        self.assertRedirects(
            self.client.post("/profile/"),
            "/profile/",
            fetch_redirect_response=False
        )
        self.anna.refresh_from_db()
        self.progetto_mario.refresh_from_db()
        self.assertIsNone(self.anna.progetto)
        self.assertEqual(self.progetto_mario.n_posti_disp, 3)

    def test_progetto_abbandonato_non_si_riprende(self):
        self.entra("anna")
        self.client.post("/profile/")
        risposta = self.client.post(f"/progetto/n/{self.progetto_mario.id}/")
        self.assertContains(risposta, "abbandonato")
        self.anna.refresh_from_db()
        self.assertIsNone(self.anna.progetto)

    # --- progetto concluso o eliminato ---

    def test_tutor_conclude_il_progetto(self):
        self.entra("mario")
        indirizzo = f"/progetto/n/{self.progetto_mario.id}/"
        self.assertRedirects(
            self.client.post(indirizzo, {"azione": "concludi"}),
            indirizzo,
            fetch_redirect_response=False
        )
        self.progetto_mario.refresh_from_db()
        self.anna.refresh_from_db()
        self.assertTrue(self.progetto_mario.is_completato)
        # Anna l'ha finito: ora puo' sceglierne un altro
        self.assertIsNone(self.anna.progetto)
        # e nessuno puo' piu' prenderlo
        self.entra("carla")
        self.assertContains(self.client.post(indirizzo), "concluso")
        self.carla.refresh_from_db()
        self.assertIsNone(self.carla.progetto)

    def test_tutor_elimina_il_progetto(self):
        PaginaDiario.objects.create(
            diario=self.diario_anna, supervisore=self.mario,
            contenuto="Prima settimana"
        )
        indirizzo = f"/progetto/n/{self.progetto_mario.id}/"
        # un altro tutor non puo' eliminarlo
        self.entra("luca")
        self.assertEqual(
            self.client.post(indirizzo, {"azione": "elimina"}).status_code,
            404
        )
        self.assertTrue(
            Progetto.objects.filter(id=self.progetto_mario.id).exists()
        )
        self.entra("mario")
        self.assertRedirects(
            self.client.post(indirizzo, {"azione": "elimina"}),
            "/profile/",
            fetch_redirect_response=False
        )
        self.assertFalse(
            Progetto.objects.filter(id=self.progetto_mario.id).exists()
        )
        # Anna resta, senza progetto, con il suo diario e le sue pagine
        self.anna.refresh_from_db()
        self.assertIsNone(self.anna.progetto)
        self.assertTrue(
            PaginaDiario.objects.filter(
                diario=self.diario_anna, contenuto="Prima settimana"
            ).exists()
        )

    def test_cancellare_un_progetto_non_cancella_gli_studenti(self):
        # come quando l'admin cancella il progetto dal pannello
        self.progetto_mario.delete()
        self.anna.refresh_from_db()
        self.assertIsNone(self.anna.progetto)
        self.assertTrue(
            Diario.objects.filter(id=self.diario_anna.id).exists()
        )

    def test_admin_non_cancella_diari_e_pagine(self):
        PaginaDiario.objects.create(
            diario=self.diario_anna, supervisore=self.mario,
            contenuto="Prima settimana"
        )
        BaseDataUser.objects.create_superuser(
            "admin", "admin@example.com", "adminpass123"
        )
        self.assertTrue(
            self.client.login(username="admin", password="adminpass123")
        )
        # l'admin conferma la cancellazione della professoressa di Anna,
        # del tutor che ha firmato la pagina, dei loro account e
        # dell'azienda del tutor: ogni volta Django si rifiuta e
        # mostra quali diari e pagine lo impediscono
        da_cancellare = [
            ("proff", self.giulia.id),
            ("basedatauser", self.giulia.user.id),
            ("supervisoreazienda", self.mario.id),
            ("basedatauser", self.mario.user.id),
            ("azienda", self.mario.filiale.azienda.id),
        ]
        for modello, id_oggetto in da_cancellare:
            self.assertContains(
                self.client.post(
                    f"/admin/app/{modello}/{id_oggetto}/delete/",
                    {"post": "yes"}
                ),
                "protected related objects",
                msg_prefix=modello
            )
        self.assertTrue(
            Diario.objects.filter(id=self.diario_anna.id).exists()
        )
        self.assertTrue(
            PaginaDiario.objects.filter(contenuto="Prima settimana").exists()
        )

    # --- indirizzi sbagliati e pannello admin ---

    def test_indirizzi_che_non_esistono(self):
        self.entra("carla")
        self.assertEqual(self.client.get("/progetto/n/9999/").status_code, 404)
        self.entra("mario")
        self.assertEqual(self.client.get("/diario/9999/").status_code, 404)

    def test_elenchi_del_pannello_admin(self):
        BaseDataUser.objects.create_superuser(
            "admin",
            "admin@example.com",
            "adminpass123"
        )
        self.assertTrue(
            self.client.login(
                username="admin",
                password="adminpass123"
            )
        )

        for modello in ("supervisoreazienda", "proff", "studente", "progetto"):
            self.assertEqual(
                self.client.get(
                    f"/admin/app/{modello}/"
                ).status_code, 200, modello
            )


class PaginePubblicheTest(TestCase):

    def test_si_aprono_senza_login(self):
        # i link di queste pagine sono scritti con {% url %}: un name
        # che non esiste in urls.py le farebbe rispondere con un 500
        for indirizzo in (
            "/", "/contactUs", "/login/", "/password_reset/",
            "/password_reset/done/", "/reset/MQ/link-scaduto/", "/reset/done/"
        ):
            with self.subTest(indirizzo=indirizzo):
                self.assertEqual(self.client.get(indirizzo).status_code, 200)


class LimiteLoginTest(TestCase):

    def setUp(self):
        cache.clear()

    # django-ratelimit conta i tentativi in finestre di un minuto: se il
    # test capitasse a cavallo di due finestre il conteggio ripartirebbe
    # da zero e il sesto tentativo passerebbe. Con la finestra bloccata
    # il risultato non dipende dall'orologio
    @mock.patch("django_ratelimit.core._get_window", return_value=0)
    def test_sesto_tentativo_in_un_minuto(self, _finestra):
        for _ in range(3):
            self.assertEqual(self.client.get("/login/").status_code, 200)
        dati = {"username": "nessuno", "password": "sbagliata"}
        for _ in range(5):
            self.assertEqual(
                self.client.post(
                    "/login/", dati
                ).status_code,
                200
            )
        self.assertEqual(self.client.post("/login/", dati).status_code, 429)
