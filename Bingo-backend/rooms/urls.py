from django.urls import path
from . import views

app_name = 'rooms'

urlpatterns = [
    path('create/', views.CreateRoomView.as_view(), name='create-room'),
    path('join/', views.JoinRoomView.as_view(), name='join-room'),
    path('<str:room_code>/', views.RoomDetailView.as_view(), name='room-detail'),
    path('<str:room_code>/leave/', views.LeaveRoomView.as_view(), name='leave-room'),
    path('<str:room_code>/start/', views.StartGameView.as_view(), name='start-game'),
    path('<str:room_code>/play-again/', views.PlayAgainView.as_view(), name='play-again'),
]
