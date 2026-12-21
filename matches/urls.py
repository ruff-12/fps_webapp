from django.urls import path
from . import views
from . import tournament_views

urlpatterns = [
    path('', views.home, name='home'),
    path('random-doubles/', views.draw_doubles, name='draw_doubles'),
    path(
        'round-robin-tournament/',
        tournament_views.round_robin_tournament,
        name='round_robin',
    ),
]