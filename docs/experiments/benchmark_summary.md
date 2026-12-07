# Résultats expérimentaux — Tests de performance et de charge

Date d'exécution : `2026-12-07T17:28:51.173736+00:00`

## 1. Charge HTTP synchrone (API Gateway `:8000` → 5 microservices Docker)

| Requêtes | Concurrence | Durée totale (s) | Débit (req/s) | Moyenne (ms) | Médiane P50 (ms) | P95 (ms) | Max (ms) | Erreurs |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 50 | 5 | 0.912 | **54.85** | 75.2 | 68.89 | 138.95 | 141.93 | 0 (0.0%) |
| 100 | 10 | 2.063 | **48.47** | 202.16 | 170.33 | 328.88 | 340.35 | 0 (0.0%) |
| 200 | 20 | 4.495 | **44.49** | 436.63 | 366.51 | 849.75 | 991.88 | 0 (0.0%) |
| 400 | 40 | 6.484 | **61.69** | 587.73 | 558.76 | 864.8 | 1608.99 | 0 (0.0%) |

## 2. Charge MQTT asynchrone de bout en bout (`Mosquitto → Ingestion → Analysis → Alert`)

| Messages publiés | Temps d'émission MQTT (s) | Débit d'émission (msg/s) | Temps bout-en-bout complet (s) | Mesures ingérées | Analyses produites | Alertes créées (×3) |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 0.007 | **1507.84** | 3.417 | 10/10 | 10/10 | 30/30 |
| 25 | 0.056 | **442.54** | 8.866 | 25/25 | 25/25 | 75/75 |
| 50 | 0.066 | **760.6** | 16.998 | 50/50 | 50/50 | 150/150 |

## 3. Interprétation technique

- **Plan synchrone (API Gateway)** : le reverse proxy asynchrone `httpx.AsyncClient` absorbe des rafales concurrentes jusqu'à 40 clients simultanés sans perte (`0 %` d'erreur).
- **Plan asynchrone (MQTT + Outbox)** : la publication MQTT QoS 1 est quasi instantanée, tandis que le temps complet bout-en-bout intègre l'intervalle d'interrogation des threads Outbox (`2 s` dans Ingestion puis `2 s` dans Analysis) qui garantit la cohérence transactionnelle entre SQLite et le broker.

![Graphiques de performance](performance_charts.svg)