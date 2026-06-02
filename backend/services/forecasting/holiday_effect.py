HOLIDAY_FACTORS = {
    "元旦": 0.75,
    "春节": 0.60,
    "清明节": 0.78,
    "劳动节": 0.72,
    "端午节": 0.78,
    "中秋节": 0.76,
    "国庆节": 0.70,
}

EXTREME_WEATHER_FACTORS = {
    "heatwave": 1.15,
    "cold_snap": 1.12,
    "storm": 0.95,
}


def get_holiday_factor(holiday_name: str | None, extreme_weather_type: str | None) -> float:
    factor = 1.0
    if holiday_name:
        for key, val in HOLIDAY_FACTORS.items():
            if key in holiday_name:
                factor = val
                break
        if factor == 1.0:
            factor = 0.80

    if extreme_weather_type:
        factor *= EXTREME_WEATHER_FACTORS.get(extreme_weather_type, 1.0)

    return factor
