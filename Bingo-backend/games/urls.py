from django.urls import path
from . import views

app_name = 'games'

urlpatterns = [
    path('guest/start/', views.StartGuestGameView.as_view(), name='guest-start'),
    path('<uuid:game_id>/state/', views.GameStateView.as_view(), name='game-state'),
    path('<uuid:game_id>/select-number/', views.SelectNumberView.as_view(), name='select-number'),
    path('<uuid:game_id>/history/', views.GameHistoryView.as_view(), name='game-history'),
]
