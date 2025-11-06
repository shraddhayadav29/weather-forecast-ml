from django.db import models

class WeatherHistory(models.Model):
    city = models.CharField(max_length=100)
    date = models.DateField()
    temp = models.FloatField()
    unique_together = ("city", "date")

    def __str__(self):
        return f"{self.city} - {self.date}"

