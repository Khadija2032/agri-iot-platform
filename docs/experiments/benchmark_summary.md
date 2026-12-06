# Résultats expérimentaux — Tests de performance et de charge

Date d'exécution : `2026-12-06T18:40:17.578410+00:00`

## 1. Charge HTTP synchrone (API Gateway `:8000` → 5 microservices Docker)

| Requêtes | Concurrence | Durée totale (s) | Débit (req/s) | Moyenne (ms) | Médiane P50 (ms) | P95 (ms) | Max (ms) | Erreurs |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 50 | 5 | 1.017 | **49.16** | 86.6 | 78.7 | 159.65 | 212.53 | 0 (0.0%) |
| 100 | 10 | 1.573 | **63.59** | 149.42 | 154.26 | 213.92 | 273.36 | 0 (0.0%) |
| 200 | 20 | 3.089 | **64.74** | 298.2 | 308.52 | 429.95 | 578.66 | 0 (0.0%) |
| 400 | 40 | 6.468 | **61.84** | 617.02 | 548.85 | 1266.59 | 1590.02 | 0 (0.0%) |

## 2. Charge MQTT asynchrone de bout en bout (`Mosquitto → Ingestion → Analysis → Alert`)

| Messages publiés | Temps d'émission MQTT (s) | Débit d'émission (msg/s) | Temps bout-en-bout complet (s) | Mesures ingérées | Analyses produites | Alertes créées (×3) |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 0.004 | **2253.37** | 4.334 | 10/10 | 10/10 | 30/30 |
| 25 | 0.049 | **514.13** | 9.685 | 25/25 | 25/25 | 75/75 |
| 50 | 0.054 | **919.41** | 15.194 | 50/50 | 50/50 | 150/150 |

## 3. Interprétation technique

- **Plan synchrone (API Gateway)** : le reverse proxy asynchrone `httpx.AsyncClient` absorbe des rafales concurrentes jusqu'à 40 clients simultanés sans perte (`0 %` d'erreur).
- **Plan asynchrone (MQTT + Outbox)** : la publication MQTT QoS 1 est quasi instantanée, tandis que le temps complet bout-en-bout intègre l'intervalle d'interrogation des threads Outbox (`2 s` dans Ingestion puis `2 s` dans Analysis) qui garantit la cohérence transactionnelle entre SQLite et le broker.

![Graphiques de performance](performance_charts.svg)