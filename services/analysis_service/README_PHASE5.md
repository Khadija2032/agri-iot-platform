# Phase 5 — Analysis Service

## Objectif
Le service consomme les événements `measurement.created` depuis MQTT, applique les règles d'anomalies, enregistre les analyses dans sa propre base SQLite et publie les événements via une Outbox transactionnelle.

## Fichiers ajoutés
- `services/analysis_service/app/` : API, base de données, modèles, règles, traitement et MQTT.
- `tests/unit/test_analysis_service.py` : tests unitaires.
- `docs/architecture/PHASE5_ANALYSIS_SERVICE.md` : description de l'architecture.

## Prérequis
- Environnement virtuel du projet activé.
- Dépendances déjà installées pour les phases précédentes : FastAPI, SQLAlchemy, Paho MQTT, pytest et httpx.
- Mosquitto actif sur `127.0.0.1:1883`.

## Installation
Extraire le ZIP à la racine du projet en conservant l'arborescence. Ne pas supprimer les anciens fichiers.

## Tests
À la racine du projet :
```powershell
python -m pytest tests/unit/test_analysis_service.py -v
```

## Démarrage
Dans un terminal :
```powershell
python -m uvicorn services.analysis_service.app.main:app --reload --host 127.0.0.1 --port 8003
```

Ouvrir :
- `http://127.0.0.1:8003/health`
- `http://127.0.0.1:8003/docs`

## Vérification fonctionnelle
L'Ingestion Service doit être démarré sur le port 8002 et Mosquitto doit être actif.
Dans un autre terminal, publier une mesure normale :
```powershell
python simulator/publish_mqtt_sample.py --device-id SIM_ZONE_01 --temperature 25 --air-humidity 60 --soil-moisture 45
```
Puis publier une mesure anormale :
```powershell
python simulator/publish_mqtt_sample.py --device-id SIM_ZONE_02 --temperature 46 --air-humidity 97 --soil-moisture 8
```
Consulter ensuite :
```powershell
Invoke-RestMethod "http://127.0.0.1:8003/api/v1/analyses"
```
Les analyses sont persistées dans `data/analysis_service/analysis.db`.

## Points d'attention
- Le service déduplique les événements entrants avec `event_id`.
- L'Outbox publie les événements avec QoS 1 (livraison au moins une fois, pas exactement une fois).
- Les consommateurs aval devront également dédupliquer par `event_id`.
- Le service ne modifie pas `agri_iot.db` ni les bases des autres services.
- Le service écoute `agri/v1/measurements/created`. Le nom du schéma inclut `.v1`, mais `event_type` dans l'enveloppe est `measurement.created` et `schema_version` vaut `1.0`.
- Le format attendu est défini par `contracts/events/measurement.created.v1.schema.json`, avec `measurement_id` et `device_id` dans `payload`.
- Le service publie `measurement.analyzed` sur `agri/v1/measurements/analyzed` et, en cas d'anomalie, `anomaly.detected.v1` sur `agri/v1/anomalies/detected`.
