# Phase 5 — Analysis Service

## Responsabilité
L'Analysis Service est un processus indépendant. Il ne lit pas directement `measurements.db` et ne modifie pas la base du Device Service ou celle du backend historique.

## Flux
1. L'Ingestion Service enregistre une mesure et publie `measurement.created.v1` sur `agri/v1/measurements/created`.
2. L'Analysis Service consomme cet événement MQTT avec QoS 1.
3. Il valide l'enveloppe, déduplique par `event_id`, applique les règles d'analyse et enregistre le résultat dans `data/analysis_service/analysis.db`.
4. Dans la même transaction SQLite, il ajoute l'événement `measurement.analyzed.v1` à l'Outbox.
5. Si une anomalie est détectée, il ajoute également `anomaly.detected.v1`.
6. Un worker publie les événements Outbox sur les topics prévus.

## Base de données
- `analysis_results` : résultats d'analyse.
- `processed_events` : identifiants des événements entrants déjà traités.
- `outbox_events` : événements à publier et état de publication.

## Règles appliquées
- Température >= 45 °C : CRITICAL.
- Température > 40 °C et < 45 °C : WARNING.
- Humidité du sol < 10 % : CRITICAL.
- Humidité du sol >= 10 % et < 20 % : WARNING.
- Humidité de l'air > 95 % : WARNING.

## API
- `GET /health`
- `GET /api/v1/analyses`
- `GET /api/v1/analyses/{measurement_id}`

## Garantie de livraison
MQTT QoS 1 fournit une livraison au moins une fois. La déduplication par `event_id` protège le traitement entrant contre les redélivrances. La publication Outbox peut aussi être répétée en cas de panne entre publication et mise à jour de l'état ; les consommateurs doivent dédupliquer les événements sortants.
