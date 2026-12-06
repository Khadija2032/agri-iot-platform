
import random


def generate_measurement(scenario: str, sample_number: int) -> dict:
    """
    Génère une mesure environnementale selon le scénario choisi.
    """

    if scenario == "normal":
        return {
            "temperature": round(random.uniform(22, 30), 1),
            "air_humidity": round(random.uniform(45, 70), 1),
            "soil_moisture": round(random.uniform(40, 65), 1),
        }

    if scenario == "heat":
        return {
            "temperature": round(random.uniform(41, 44), 1),
            "air_humidity": round(random.uniform(30, 50), 1),
            "soil_moisture": round(random.uniform(30, 45), 1),
        }

    if scenario == "drought":
        return {
            "temperature": round(random.uniform(30, 37), 1),
            "air_humidity": round(random.uniform(25, 45), 1),
            "soil_moisture": round(random.uniform(8, 18), 1),
        }

    if scenario == "mixed":
        # Une anomalie est simulée toutes les 6 mesures.
        if sample_number % 6 == 0:
            return {
                "temperature": 42.1,
                "air_humidity": 48.0,
                "soil_moisture": 14.0,
            }

        return {
            "temperature": round(random.uniform(22, 30), 1),
            "air_humidity": round(random.uniform(45, 70), 1),
            "soil_moisture": round(random.uniform(40, 65), 1),
        }

    raise ValueError(f"Scénario inconnu : {scenario}")
