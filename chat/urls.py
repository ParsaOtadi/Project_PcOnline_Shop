from django.urls import path
from . import views

app_name = 'chat'
urlpatterns = [
    path('unread-count/', views.unread_count, name='unread_count'),
    path('', views.inbox, name='inbox'),
    path('ad/<int:ad_id>/', views.room, name='start'),
    path('<int:pk>/', views.room, name='room'),
]
