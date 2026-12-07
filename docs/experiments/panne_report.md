# Rapport expérimental — Scénario de panne et tolérance aux fautes

Date : `2026-12-07T19:34:22.1940108Z`

## Synthèse des résultats

| Phase du scénario | Résultat observé | Statut |
|---|---|---|
| Coupure d'un microservice (`agri_alert_service`) | API Gateway renvoie `HTTP 502` sans bloquer | ✅ OK |
| Continuité des autres services pendant la panne | Ingestion=3/3, Analysis=3/3, Monitoring=online | ✅ OK |
| Temps de reprise de `alert-service` | 3.2 s | ✅ OK |
| Récupération des alertes manquées (session MQTT persistante) | 9 / 9 alertes créées après redémarrage | ✅ OK |
| Test d'idempotence (double livraison même `event_id`) | 10 / 10 alertes (zéro doublon) | ✅ OK |

## Journal détaillé d'exécution

```text
[19:34:04] === ETAPE 1 : Etat nominal initial ===
[19:34:04] Alert Service (via Gateway) : status=ok
[19:34:05] Equipement de test cree : CHECK_PANNE_20261207193404
[19:34:05] === ETAPE 2 : Injection de panne (arret de agri_alert_service) ===
[19:34:07] Conteneur agri_alert_service arrete.
[19:34:07] === ETAPE 3 : Verification du comportement en mode degrade ===
[19:34:08] Appel GET /api/v1/alerts pendant la panne -> HTTP 502 | 
[19:34:13] 3 mesures critiques publiees sur MQTT pendant la panne.
[19:34:15] Continuite pendant la panne : Ingestion=3/3 | Analysis=3/3 | Monitoring=online
[19:34:15] === ETAPE 4 : Reprise du service et rattrapage MQTT ===
[19:34:18] Alert Service redemarre et sain en 3.2 s (healthy=True).
[19:34:18] Alertes recuperees automatiquement apres reprise : 9 / 9
[19:34:22] Apres 2 livraisons du meme event_id : total alertes = 10 (attendu 10 = 9 + 1 sans doublon)
```
