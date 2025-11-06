import pandas as pd
from sklearn.linear_model import LinearRegression
from .models import WeatherHistory

def predict_tomorrow_temp(city):
    qs = WeatherHistory.objects.filter(city=city).order_by("date")

    if qs.count() < 5:
        return None  # Not enough data yet

    df = pd.DataFrame(list(qs.values("date", "temp")))
    df["day_index"] = range(len(df))

    model = LinearRegression()
    model.fit(df[["day_index"]], df["temp"])

    next_day_index = df["day_index"].max() + 1
    predicted = model.predict([[next_day_index]])[0]

    return round(predicted, 1)
