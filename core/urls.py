from django.urls import path
from . import views

app_name = 'core'
urlpatterns = [
    path('', views.home, name='home'),
    path('ads/', views.advertisements, name='advertisements'),
    path('ads/create/', views.advertisement_create, name='advertisement_create'),
    path('ads/<int:pk>/edit/', views.advertisement_edit, name='advertisement_edit'),
    path('ads/<int:pk>/delete/', views.advertisement_delete, name='advertisement_delete'),
    path('ads/<int:pk>/', views.advertisement_detail, name='advertisement_detail'),
    path('ads/<int:pk>/favorite/', views.update_favorite, name='update_favorite'),
    path('ads/<int:pk>/report/', views.advertisement_report, name='advertisement_report'),
    path('favorites/', views.favorites, name='favorites'),
    path('my-ads/', views.my_advertisements, name='my_advertisements'),
]
