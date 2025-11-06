from django.urls import path
from . import views
from .views import current_weather, forecast_5day


urlpatterns = [
    path('weather/<str:city>/', current_weather, name='current_weather'),
    path('forecast/<str:city>/', forecast_5day, name='forecast_5day'),
    path("", views.weather_view, name="weather"),
]
    







