import time

from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import Http404, HttpRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.decorators import method_decorator
from django_ratelimit.decorators import ratelimit

from .forms import NewPagina, NewProgetto
from .models import (
    Diario, PaginaDiario, Progetto, Proff, Studente, SupervisoreAzienda
)


def ruolo_di(user):
    """
    il ruolo dell'utente e il suo profilo: ("tutor", SupervisoreAzienda),
    ("studente", Studente), ("professore", Proff) oppure (None, None)
    per chi non ha un profilo, come l'admin
    """
    if hasattr(user, "SupervisoreAzienda"):
        return "tutor", user.SupervisoreAzienda
    if hasattr(user, "studente"):
        return "studente", user.studente
    if hasattr(user, "proff"):
        return "professore", user.proff
    return None, None


def homepage(request: HttpRequest):
    return render(request, "index.html")


def contatti(request: HttpRequest):
    return render(request, "contactUs.html")


class SafeLoginView(auth_views.LoginView):
    '''
    *   Ok, questa classe la uso per evitare casi di bruteforce.
    *   Una macchina puo' fare max 5 tentativi al minuto:
    *   contano solo le POST (i tentativi veri), aprire la
    *   pagina di login non consuma tentativi.
    *   Se l’IP supera la soglia, il decoratore blocca
    *   la richiesta prima ancora che arrivi alla vista e il
    *   middleware risponde con la vista troppi_tentativi
    *   (RATELIMIT_VIEW in settings.py): HTTP 429 (Too Many Requests).
    '''
    @method_decorator(
        ratelimit(key='ip', rate='5/m', method='POST', block=True)
    )
    def dispatch(self, *args, **kwargs):
        return super().dispatch(*args, **kwargs)


def troppi_tentativi(request: HttpRequest, exception=None):
    # django-ratelimit la chiama quando un indirizzo supera i tentativi
    # di login permessi (RATELIMIT_VIEW in settings.py)
    return render(request, "error_assignement_p.html", {
        "causa_errore": "Troppi tentativi di accesso: riprova tra un minuto."
    }, status=429)


def pagina_non_trovata(request: HttpRequest, exception=None):
    # Django la usa per tutte le pagine che non esistono (handler404 in
    # urls.py): per questo risponde con il codice 404 e non con 200
    return render(request, "error404.html", status=404)


@login_required
def profilo(request: HttpRequest):
    ruolo, persona = ruolo_di(request.user)
    if ruolo == "tutor":
        return profilo_tutor(request, persona)
    if ruolo == "studente":
        return profilo_studente(request, persona)
    if ruolo == "professore":
        return profilo_professore(request, persona)
    return redirect("login")


def profilo_tutor(request: HttpRequest, tutor: SupervisoreAzienda):
    return render(request, "profilo.html", {
        "type_profilo": "azienda",
        "supervisore":  tutor,
        "azienda":      tutor.filiale.azienda,
        "progetti":     tutor.progetti.all(),
    })


def profilo_studente(request: HttpRequest, studente: Studente):
    if request.method == "POST":
        # lo studente ha confermato l'abbandono del progetto.
        # Dopo la POST rimando alla pagina con una GET
        studente.abbandona()
        return redirect("profilo")

    # lo studente non ha un diario finche' non gli viene assegnato
    # un professore: in quel caso non ci sono pagine da mostrare
    diario = studente.diari.first()
    info = {
        "type_profilo": "studente",
        "pagine":       diario.pagine.all() if diario else [],
    }

    if studente.progetto is None:
        info["elenco_progetti"] = studente.progetti_disponibili()
    else:
        info["progetto_in_carica"] = studente.progetto
        info["supervisore"] = studente.progetto.supervisore

    return render(request, "profilo.html", info)


def profilo_professore(request: HttpRequest, professore: Proff):
    return render(request, "profilo.html", {
        "type_profilo": "proff",
        # solo i diari dei suoi studenti, con il numero di pagine
        "diari": professore.diari.select_related(
            "studente__user", "studente__progetto"
        ).annotate(n_pagine=Count("pagine")),
    })


@login_required
def nuovo_progetto(request: HttpRequest):
    ruolo, tutor = ruolo_di(request.user)
    if ruolo != "tutor":
        # solo i tutor delle aziende pubblicano progetti
        raise Http404

    if request.method == "POST":
        form = NewProgetto(request.POST)
        if form.is_valid():
            # il form contiene i campi scritti dal tutor:
            # supervisore e data di creazione li aggiungo io
            progetto = form.save(commit=False)
            progetto.supervisore = tutor
            progetto.timestamp_creazione = time.time()
            progetto.save()
            return redirect("profilo")
    else:
        form = NewProgetto()

    return render(request, "new_project.html", {"form": form})


@login_required
def dettagli_progetto(request: HttpRequest, id_progetto: int):
    progetto = get_object_or_404(Progetto, id=id_progetto)
    ruolo, persona = ruolo_di(request.user)
    if ruolo == "studente":
        return progetto_per_studente(request, progetto, persona)
    if ruolo == "tutor":
        return progetto_per_tutor(request, progetto, persona)
    raise Http404


def progetto_per_studente(request: HttpRequest,
                          progetto: Progetto, studente: Studente):
    if studente.progetto:
        # gli studenti che hanno in incarico un progetto non possono
        # vedere nessuno degli altri progetti
        raise Http404

    if request.method == "POST":
        causa_errore = studente.prendi(progetto)
        if causa_errore:
            return render(request, "error_assignement_p.html", {
                "causa_errore": causa_errore
            })
        return redirect("profilo")

    return render(request, "dettagli_progetto.html", {
        "type_account": "studente",
        "progetto":     progetto,
    })


def progetto_per_tutor(request: HttpRequest,
                       progetto: Progetto, tutor: SupervisoreAzienda):
    if progetto.supervisore != tutor:
        # solo il tutor che ha creato il progetto ne vede i dettagli
        raise Http404

    if request.method == "POST":
        # il tutor ha confermato uno dei due pulsanti della pagina:
        # il campo nascosto "azione" dice quale
        azione = request.POST.get("azione")

        if azione == "elimina":
            progetto.elimina()
            return redirect("profilo")

        if azione == "concludi":
            progetto.concludi()

        return redirect("dettagli_progetto", id_progetto=progetto.id)

    studenti = Studente.objects.filter(progetto=progetto)

    return render(request, "dettagli_progetto.html", {
        "type_account": "supervisore",
        "progetto":     progetto,
        # diario None se allo studente non e' ancora stato dato
        "students_and_diaries": [
            {"studente": studente, "diario": studente.diari.first()}
            for studente in studenti
        ],
    })


def diario_visibile(ruolo: str | None, persona, diario_id: int) -> Diario:
    """il diario, se l'utente puo' leggerlo: altrimenti 404"""
    if ruolo == "tutor":
        # il tutor vede solo i diari degli studenti
        # che stanno lavorando a un suo progetto
        return get_object_or_404(
            Diario, id=diario_id, studente__progetto__supervisore=persona
        )

    if ruolo == "professore":
        # il professore vede solo i diari dei suoi studenti
        return get_object_or_404(Diario, id=diario_id, professore=persona)
    raise Http404


@login_required
def diario_studente(request: HttpRequest, diario_id: int):
    ruolo, persona = ruolo_di(request.user)
    diario = diario_visibile(ruolo, persona, diario_id)
    # scrive solo il tutor: il professore legge e basta
    puo_scrivere = ruolo == "tutor"

    if request.method == "POST":
        if not puo_scrivere:
            raise PermissionDenied

        form = NewPagina(request.POST)
        if form.is_valid():
            PaginaDiario.objects.create(
                diario=diario,
                supervisore=persona,
                contenuto=form.cleaned_data["contenuto"],
            )
        return redirect("diario_studente", diario_id=diario.id)

    return render(request, "display_diario.html", {
        "studente":      diario.studente,
        "pagine":        diario.pagine.all(),
        "puo_scrivere":  puo_scrivere,
        "formNewPagina": NewPagina(),
    })
