# Rapport expérimental — Scénario de panne et tolérance aux fautes

Date : `2026-12-08T14:08:21.7897079Z`

## Synthèse des résultats

| Phase du scénario | Résultat observé | Statut |
|---|---|---|
| Coupure d'un microservice (`agri_alert_service`) | API Gateway renvoie `HTTP 502` sans bloquer | ✅ OK |
| Continuité des autres services pendant la panne | Ingestion=3/3, Analysis=3/3, Monitoring=online | ✅ OK |
| Temps de reprise de `alert-service` | 2.52 s | ✅ OK |
| Récupération des alertes manquées (session MQTT persistante) | 9 / 9 alertes créées après redémarrage | ✅ OK |
| Test d'idempotence (double livraison même `event_id`) | 10 / 10 alertes (zéro doublon) | ✅ OK |

## Journal détaillé d'exécution

```text
[14:08:06] === ETAPE 1 : Etat nominal initial ===
[14:08:06] Alert Service (via Gateway) : status=ok
[14:08:06] Equipement de test cree : CHECK_PANNE_20261208140806
[14:08:06] === ETAPE 2 : Injection de panne (arret de agri_alert_service) ===
[14:08:08] Conteneur agri_alert_service arrete.
[14:08:08] === ETAPE 3 : Verification du comportement en mode degrade ===
[14:08:08] Appel GET /api/v1/alerts pendant la panne -> HTTP 502 | 
[14:08:14] 3 mesures critiques publiees sur MQTT pendant la panne.
[14:08:15] Continuite pendant la panne : Ingestion=3/3 | Analysis=3/3 | Monitoring=online
[14:08:15] === ETAPE 4 : Reprise du service et rattrapage MQTT ===
[14:08:17] Alert Service redemarre et sain en 2.52 s (healthy=True).
[14:08:17] Alertes recuperees automatiquement apres reprise : 9 / 9
[14:08:21] Apres 2 livraisons du meme event_id : total alertes = 10 (attendu 10 = 9 + 1 sans doublon)
```
