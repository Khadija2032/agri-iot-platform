# Rapport expérimental — Scénario de panne et tolérance aux fautes

Date : `2026-12-07T17:28:06.7445073Z`

## Synthèse des résultats

| Phase du scénario | Résultat observé | Statut |
|---|---|---|
| Coupure d'un microservice (`agri_alert_service`) | API Gateway renvoie `HTTP 502` sans bloquer | ✅ OK |
| Continuité des autres services pendant la panne | Ingestion=1/3, Analysis=1/3, Monitoring=online | ❌ |
| Temps de reprise de `alert-service` | 4.49 s | ✅ OK |
| Récupération des alertes manquées (session MQTT persistante) | 9 / 9 alertes créées après redémarrage | ✅ OK |
| Test d'idempotence (double livraison même `event_id`) | 10 / 10 alertes (zéro doublon) | ✅ OK |

## Journal détaillé d'exécution

```text
[17:27:18] === ETAPE 1 : Etat nominal initial ===
[17:27:18] Alert Service (via Gateway) : status=ok
[17:27:18] Equipement de test cree : CHECK_PANNE_20261207172718
[17:27:18] === ETAPE 2 : Injection de panne (arret de agri_alert_service) ===
[17:27:21] Conteneur agri_alert_service arrete.
[17:27:21] === ETAPE 3 : Verification du comportement en mode degrade ===
[17:27:27] Appel GET /api/v1/alerts pendant la panne -> HTTP 502 | 
[17:27:32] 3 mesures critiques publiees sur MQTT pendant la panne.
[17:27:57] Continuite pendant la panne : Ingestion=1/3 | Analysis=1/3 | Monitoring=online
[17:27:57] === ETAPE 4 : Reprise du service et rattrapage MQTT ===
[17:28:02] Alert Service redemarre et sain en 4.49 s (healthy=True).
[17:28:02] Alertes recuperees automatiquement apres reprise : 9 / 9
[17:28:06] Apres 2 livraisons du meme event_id : total alertes = 10 (attendu 10 = 9 + 1 sans doublon)
```
