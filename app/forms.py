from django import forms
from .models import Progetto, PaginaDiario


class NewProgetto(forms.ModelForm):
    # almeno un'ora di lavoro e almeno un posto per uno studente
    tempo_stimato = forms.IntegerField(
        min_value=1, label="Tempo stimato in ore:"
    )
    n_posti_disp = forms.IntegerField(
        min_value=1, label="Posti disponibili:"
    )

    class Meta:
        model = Progetto
        fields = [
            "titolo",
            "descrizione",
            "requisiti",
            "tempo_stimato",
            "n_posti_disp"
        ]


class NewPagina(forms.ModelForm):
    class Meta:
        model = PaginaDiario

        fields = [
            "contenuto",
        ]
        labels = {
            "contenuto": "Spiega che cosa ha fatto oggi questo studente",
        }
