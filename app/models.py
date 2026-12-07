import time
from datetime import datetime

from django.db import models, transaction
from django.db.models import F
from django.contrib.auth.models import AbstractUser
# Create your models here.


class BaseDataUser(AbstractUser):
    RUOLI = [
        ('STUD', 'Studente'),
        ('PROF', 'Professore'),
        ('SUPV', 'Supervisore'),
    ]
    ruolo = models.CharField(max_length=4, choices=RUOLI)
    codFiscale = models.CharField(max_length=16)
    DataNascita = models.CharField(max_length=32)

    def __str__(self):
        return f"{self.username} ({self.get_ruolo_display()})"


class Azienda(models.Model):
    piva = models.CharField(max_length=16)
    nome = models.CharField(max_length=64)
    descrizione = models.TextField()

    def __str__(self):
        return f"{self.nome}"

    class Meta:
        verbose_name = "Azienda"
        verbose_name_plural = "Aziende"


class Filiale(models.Model):
    azienda = models.ForeignKey(
        Azienda,
        on_delete=models.CASCADE,
        related_name="filiali"
    )
    via = models.CharField(max_length=64)
    n_civico = models.CharField(max_length=8)
    comune = models.CharField(max_length=32)
    citta = models.CharField(max_length=32)

    def __str__(self):
        return f"{self.via} {self.n_civico}"

    class Meta:
        verbose_name = "Filiale"
        verbose_name_plural = "Filiali"


class SupervisoreAzienda(models.Model):
    user = models.OneToOneField(
        BaseDataUser,
        on_delete=models.CASCADE,
        related_name="SupervisoreAzienda"
    )
    filiale = models.ForeignKey(
        Filiale,
        on_delete=models.CASCADE,
        related_name="gestire"
    )

    def __str__(self):
        # nome e cognome stanno nell'utente collegato: se l'account
        # e' stato creato senza, mostro lo username
        return self.user.get_full_name() or self.user.username

    class Meta:
        verbose_name = "SupervisoreAzienda"
        verbose_name_plural = "SupervisoreAzienda"


class Progetto(models.Model):
    supervisore = models.ForeignKey(
        SupervisoreAzienda,
        on_delete=models.CASCADE,
        related_name="progetti",
    )
    titolo = models.CharField(max_length=255)
    descrizione = models.TextField()
    requisiti = models.TextField(blank=True, null=True)
    tempo_stimato = models.IntegerField()
    is_completato = models.BooleanField(default=False)
    timestamp_creazione = models.FloatField(null=True, blank=True)
    n_posti_disp = models.IntegerField()

    def __str__(self):
        return self.titolo

    @property
    def data_creazione(self):
        """None per i progetti creati dal pannello admin senza data"""
        if self.timestamp_creazione is None:
            return None
        return datetime.fromtimestamp(self.timestamp_creazione)

    def libera_studenti(self):
        """chi lavora al progetto resta senza progetto"""
        Studente.objects.filter(progetto=self).update(
            progetto=None, timestamp_presa_incarico_p=None
        )

    def concludi(self):
        """
        il tutor dichiara finito il progetto: sparisce dall'elenco che vedono
        gli studenti e chi ci lavorava puo' sceglierne un altro.
        Diari e pagine restano
        """
        with transaction.atomic():
            self.is_completato = True
            self.save(update_fields=["is_completato"])
            self.libera_studenti()

    def elimina(self):
        """
        il tutor cancella il progetto: chi ci lavorava resta senza progetto
        ma non perde il profilo, il diario e le pagine
        """
        with transaction.atomic():
            self.libera_studenti()
            self.delete()

    class Meta:
        verbose_name = "Progetto"
        verbose_name_plural = "Progetti"


class Studente(models.Model):
    user = models.OneToOneField(
        BaseDataUser,
        on_delete=models.CASCADE,
        related_name="studente"
    )

    progetto = models.ForeignKey(
        Progetto,
        on_delete=models.SET_NULL,
        related_name="partecipare",
        blank=True,
        null=True
    )

    timestamp_presa_incarico_p = models.FloatField(null=True, blank=True)

    matricola = models.CharField(max_length=5)
    anno_scolastico = models.IntegerField()
    sezione = models.CharField(max_length=2)
    tot_ore_pcto = models.IntegerField()

    def __str__(self):
        return f"{self.matricola}"

    def progetti_disponibili(self):
        """i progetti che lo studente puo' ancora prendere"""
        abbandonati = self.ha_partecipato.values_list("progetto_id", flat=True)
        return Progetto.objects.filter(
            is_completato=False, n_posti_disp__gt=0
        ).exclude(id__in=abbandonati)

    def prendi(self, progetto):
        """
        assegna il progetto allo studente.
        Restituisce il motivo per cui non e' possibile,
        None se e' andato tutto bene
        """
        if progetto.is_completato:
            return "Il progetto è già concluso."

        if self.ha_partecipato.filter(progetto=progetto).exists():
            return "Hai abbandonato questo progetto: non puoi riprenderlo."

        with transaction.atomic():
            # tolgo un posto solo se ce n'e' ancora almeno uno. Lo fa il
            # database in un'unica operazione: cosi' due studenti che
            # confermano insieme non possono prendersi entrambi l'ultimo posto
            posto_preso = Progetto.objects.filter(
                id=progetto.id, n_posti_disp__gt=0
            ).update(n_posti_disp=F("n_posti_disp") - 1)
            if not posto_preso:
                return (
                    "Ci dispiace, ma il progetto ha raggiunto "
                    "il limite di studenti assegnati!"
                )

            self.progetto = progetto
            self.timestamp_presa_incarico_p = time.time()
            self.save()
        return None

    def abbandona(self):
        """lo studente lascia il suo progetto e il posto torna libero"""
        progetto = self.progetto
        if progetto is None:
            # doppio clic su "Confermo": il progetto e' gia' stato lasciato
            return

        with transaction.atomic():
            StoricoProgettoStudente.objects.create(
                studente=self,
                progetto=progetto,
                timestamp_abbandono=time.time()
            )
            Progetto.objects.filter(id=progetto.id).update(
                n_posti_disp=F("n_posti_disp") + 1
            )
            self.progetto = None
            self.timestamp_presa_incarico_p = None
            self.save()

    class Meta:
        verbose_name = "Studente"
        verbose_name_plural = "Studenti"


class StoricoProgettoStudente(models.Model):
    studente = models.ForeignKey(
        Studente,
        on_delete=models.CASCADE,
        related_name="ha_partecipato",
        blank=True,
        null=True
    )
    progetto = models.ForeignKey(
        Progetto,
        on_delete=models.CASCADE,
        related_name="progetto",
        blank=True,
        null=True
    )

    timestamp_abbandono = models.FloatField()

    def __str__(self):
        return f"{self.studente} - {self.progetto}"

    class Meta:
        verbose_name = "StoricoProgettoStudente"
        verbose_name_plural = "StoricoProgettoStudente"


class Proff(models.Model):
    user = models.OneToOneField(
        BaseDataUser,
        on_delete=models.CASCADE,
        related_name="proff"
    )

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    class Meta:
        verbose_name = "Proff"
        verbose_name_plural = "Proff"


class Diario(models.Model):
    studente = models.ForeignKey(
        Studente,
        on_delete=models.CASCADE,
        related_name="diari"
    )
    professore = models.ForeignKey(
        Proff,
        on_delete=models.PROTECT,
        related_name="diari"
    )

    def __str__(self):
        return f"{self.studente.user.username}"

    class Meta:
        verbose_name = "Voce Diario"
        verbose_name_plural = "Voci Diario"


class PaginaDiario(models.Model):
    diario = models.ForeignKey(
        Diario,
        on_delete=models.CASCADE,
        related_name="pagine"
    )
    supervisore = models.ForeignKey(
        SupervisoreAzienda,
        on_delete=models.PROTECT,
        related_name="modifica"
    )

    contenuto = models.TextField()
    data = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Pagina del {self.data}"

    class Meta:
        verbose_name = "Pagina Diario"
        verbose_name_plural = "Pagine Diario"
        ordering = ["-data"]
