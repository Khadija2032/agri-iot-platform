# Rapport expérimental — Scénario de panne et tolérance aux fautes

Date : `2026-12-06T18:45:13.5853584Z`

## Synthèse des résultats

| Phase du scénario | Résultat observé | Statut |
|---|---|---|
| Coupure d'un microservice (`agri_alert_service`) | API Gateway renvoie `HTTP 502` sans bloquer | ✅ OK |
| Continuité des autres services pendant la panne | Ingestion=3/3, Analysis=3/3, Monitoring=online | ✅ OK |
| Temps de reprise de `alert-service` | 1.94 s | ✅ OK |
| Récupération des alertes manquées (session MQTT persistante) | 9 / 9 alertes créées après redémarrage | ✅ OK |
| Test d'idempotence (double livraison même `event_id`) | 10 / 10 alertes (zéro doublon) | ✅ OK |

## Journal détaillé d'exécution

```text
[18:44:58] === ETAPE 1 : Etat nominal initial ===
[18:44:58] Alert Service (via Gateway) : status=ok
[18:44:58] Equipement de test cree : CHECK_PANNE_20261206184458
[18:44:58] === ETAPE 2 : Injection de panne (arret de agri_alert_service) ===
[18:45:00] Conteneur agri_alert_service arrete.
[18:45:00] === ETAPE 3 : Verification du comportement en mode degrade ===
[18:45:00] Appel GET /api/v1/alerts pendant la panne -> HTTP 502 | 
[18:45:06] 3 mesures critiques publiees sur MQTT pendant la panne.
[18:45:06] Continuite pendant la panne : Ingestion=3/3 | Analysis=3/3 | Monitoring=online
[18:45:06] === ETAPE 4 : Reprise du service et rattrapage MQTT ===
[18:45:08] Alert Service redemarre et sain en 1.94 s (healthy=True).
[18:45:09] Alertes recuperees automatiquement apres reprise : 9 / 9
[18:45:13] Apres 2 livraisons du meme event_id : total alertes = 10 (attendu 10 = 9 + 1 sans doublon)
```
