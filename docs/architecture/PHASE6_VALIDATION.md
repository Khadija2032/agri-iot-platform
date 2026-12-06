# Phase 6 — critères de validation

La Phase 6 est validée lorsque tous les points suivants sont vérifiés :

1. `GET /health` retourne `{"status":"ok","service":"alert-service"}`.
2. Une publication `anomaly.detected.v1` sur `agri/v1/anomalies/detected` crée les alertes attendues.
3. `GET /api/v1/alerts` retourne ces alertes.
4. Une deuxième livraison du même `event_id` ne crée aucune alerte supplémentaire.
5. Une même mesure et un même `alert_type` ne créent pas de doublon, même si l'événement est renvoyé avec un autre `event_id`.
6. Les alertes créées génèrent des entrées Outbox.
7. Quand MQTT est disponible, les entrées Outbox sont publiées sur `agri/v1/alerts/created` et leur `published_at` est renseigné.
8. `python -m pytest services/alert_service/tests -v` passe sans échec.

Ne passez pas à la Phase 7 avant d'avoir vérifié ces points.
