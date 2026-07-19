from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from . import views

app_name = 'accounts'

urlpatterns = [
    # JWT endpoints (matching with and without trailing slash for frontend compatibility)
    path('register/', views.RegisterView.as_view(), name='register'),
    path('register', views.RegisterView.as_view()),
    path('login/', views.LoginView.as_view(), name='login'),
    path('login', views.LoginView.as_view()),
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('me/', views.CurrentPlayerView.as_view(), name='current-player'),
]
