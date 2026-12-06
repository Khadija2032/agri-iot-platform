def analyze_measurement(measurement: dict) -> dict:
    """
    Applique les seuils déjà utilisés dans le backend historique.
    Une mesure peut contenir plusieurs anomalies simultanément.
    """
    anomalies = []

    temperature = measurement.get("temperature")
    humidity = measurement.get("air_humidity")
    soil_moisture = measurement.get("soil_moisture")

    if temperature is not None:
        if temperature >= 45:
            anomalies.append({
                "type": "HIGH_TEMPERATURE",
                "field": "temperature",
                "value": temperature,
                "severity": "CRITICAL",
                "message": "Température critique : valeur supérieure ou égale à 45 °C.",
            })
        elif temperature > 40:
            anomalies.append({
                "type": "HIGH_TEMPERATURE",
                "field": "temperature",
                "value": temperature,
                "severity": "WARNING",
                "message": "Température élevée : valeur supérieure à 40 °C.",
            })

    if soil_moisture is not None:
        if soil_moisture < 10:
            anomalies.append({
                "type": "LOW_SOIL_MOISTURE",
                "field": "soil_moisture",
                "value": soil_moisture,
                "severity": "CRITICAL",
                "message": "Humidité du sol critique : valeur inférieure à 10 %.",
            })
        elif soil_moisture < 20:
            anomalies.append({
                "type": "LOW_SOIL_MOISTURE",
                "field": "soil_moisture",
                "value": soil_moisture,
                "severity": "WARNING",
                "message": "Humidité du sol faible : valeur inférieure à 20 %.",
            })

    if humidity is not None and humidity > 95:
        anomalies.append({
            "type": "HIGH_AIR_HUMIDITY",
            "field": "air_humidity",
            "value": humidity,
            "severity": "WARNING",
            "message": "Humidité de l'air élevée : valeur supérieure à 95 %.",
        })

    severities = [item["severity"] for item in anomalies]
    overall_severity = (
        "CRITICAL" if "CRITICAL" in severities
        else "WARNING" if severities
        else None
    )

    return {
        "has_anomaly": bool(anomalies),
        "severity": overall_severity,
        "anomalies": anomalies,
    }
