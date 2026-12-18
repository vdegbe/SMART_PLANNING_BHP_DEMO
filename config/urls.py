from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views

urlpatterns = [
    path('admin/', admin.site.urls),

    path(
        'connexion/',
        auth_views.LoginView.as_view(
            template_name='registration/login.html'
        ),
        name='login'
    ),

    path(
        'deconnexion/',
        auth_views.LogoutView.as_view(),
        name='logout'
    ),

    path('', include('dashboard.urls')),
    path('import-twimm/', include('twimm_import.urls')),
]
