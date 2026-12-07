"""
Gli indirizzi del sito: ogni path porta a una vista di app/views.py.
Template e viste usano i name ({% url 'profilo' %}, redirect("profilo")):
cosi' un indirizzo si cambia solo qui
"""
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from app import views


urlpatterns = [

    path('admin/', admin.site.urls),
    path('', views.homepage, name='home'),
    path('contactUs', views.contatti, name='contatti'),
    path('profile/', views.profilo, name='profilo'),
    path('new_project/', views.nuovo_progetto, name='nuovo_progetto'),
    path('progetto/n/<int:id_progetto>/', views.dettagli_progetto, name='dettagli_progetto'),
    path('diario/<int:diario_id>/', views.diario_studente, name='diario_studente'),
    # sistema login / logout
    path('login/', views.SafeLoginView.as_view(template_name='login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
    # sistema recupero password
    path('password_reset/', auth_views.PasswordResetView.as_view(), name='password_reset'),
    path('password_reset/done/', auth_views.PasswordResetDoneView.as_view(), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(), name='password_reset_complete'),

]

# pagina mostrata per gli indirizzi che non esistono e per ogni Http404
# delle viste (con DEBUG attivo Django mostra la sua pagina di debug)
handler404 = "app.views.pagina_non_trovata"
