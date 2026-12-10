
from django.urls import path
from . import views

app_name = 'appointments'

urlpatterns = [
    path('', views.lich_hen_list_view, name='list'),

    path('create/', views.lich_hen_create_view, name='create'),

    path(
        '<int:pk>/',
        views.lich_hen_detail_view,
        name='detail'
    ),

    path(
        '<int:pk>/manage/',
        views.lich_hen_manage_view,
        name='manage'
    ),

    path(
        '<int:pk>/cancel/',
        views.lich_hen_cancel_view,
        name='cancel'
    ),
]
