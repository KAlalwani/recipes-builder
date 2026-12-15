# from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('signup/', views.signup),
    path('dashboard/', views.dashboard),
    path('stock/', views.stock, name='stock'),
]
