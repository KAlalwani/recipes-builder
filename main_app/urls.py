# from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('signup/', views.signup),
    path('dashboard/', views.dashboard),
    path('plan-generated/', views.plan_generated, name='plan-generated'),
    path('stock/', views.stock, name='stock'),
    path('recipes/', views.recipes, name='recipes'),
    path('recipes/<int:recipe_id>/', views.recipe_detail, name='recipe-detail'),
    path('plans/', views.plans, name='plans'),
    path('plans/<int:plan_id>/', views.plan_detail, name='plan-detail'),
    path('profile/', views.profile, name='profile'),
    path('retailers/', views.retailers, name='retailers')
]
