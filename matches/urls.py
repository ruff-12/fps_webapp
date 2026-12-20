from django.urls import path
from . import views

urlpatterns = [
    path('', views.draw_doubles, name='draw_doubles'),
]