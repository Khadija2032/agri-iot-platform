# Contrats de communication — Agri IoT Platform

Version des contrats : **1.0**.

## Enveloppe commune des événements

Chaque message MQTT utilise les champs suivants :
- `event_id` : UUID unique, utilisé pour la déduplication.
- `event_type` : nom stable de l'événement.
- `schema_version` : version du contrat (`1.0`).
- `occurred_at` : date UTC ISO-8601.
- `producer` : nom du service producteur.
- `correlation_id` : UUID facultatif pour suivre un traitement de bout en bout.
- `payload` : données métier décrites par le schéma correspondant.

## Topics MQTT

| Topic | Producteur | Consommateur | Contrat |
|---|---|---|---|
| `agri/v1/measurements/created` | Ingestion Service | Analysis Service | `measurement.created.v1.schema.json` |
| `agri/v1/measurements/analyzed` | Analysis Service | Gateway/observabilité | `measurement.analyzed.v1.schema.json` |
| `agri/v1/anomalies/detected` | Analysis Service | Alert Service | `anomaly.detected.v1.schema.json` |
| `agri/v1/alerts/created` | Alert Service | Gateway/observabilité | `alert.created.v1.schema.json` |
| `agri/v1/devices/status/changed` | Monitoring Service | Gateway/observabilité | `device.status.changed.v1.schema.json` |

## Rôle des schémas

- `schemas/measurement.schema.json` : message brut reçu d'un équipement.
- `schemas/analyzed_measurement.schema.json` : résultat de l'analyse.
- `schemas/alert.schema.json` : représentation d'une alerte.
- `schemas/device_status.schema.json` : état d'un équipement.
- `events/*.schema.json` : enveloppe complète publiée sur MQTT.

## Seuils métier hérités de la première version

- Température > 40 °C : anomalie ; température >= 45 °C : sévérité CRITICAL.
- Humidité du sol < 20 % : anomalie ; humidité < 10 % : sévérité CRITICAL.
- Humidité de l'air > 95 % : anomalie WARNING.

Ces seuils sont provisoires et devront être configurables. Pour une mesure normale : `is_anomaly=false`, `reasons=[]`, `severity=INFO`.

## Fiabilité et règles importantes

1. QoS 1 peut livrer plusieurs fois un même message. Chaque consommateur doit dédupliquer avec `event_id` dans sa propre base.
2. Lors d'une republication du même événement, conserver le même `event_id`.
3. Les dates doivent être ISO-8601 avec fuseau explicite, de préférence UTC (`Z`).
4. Un service ne doit jamais ouvrir la base SQLite d'un autre service.
5. Les contrats ne suffisent pas à garantir la livraison entre l'écriture en base et la publication MQTT. Une table **outbox transactionnelle** sera ajoutée dans la phase de fiabilité.
6. L'API Gateway ne devient pas propriétaire des données métier : elle route les requêtes vers les services propriétaires.
