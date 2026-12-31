from django.urls import path
from . import views

app_name = 'accounts'
urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.AccountLogoutView.as_view(next_page='core:home'), name='logout'),
]
