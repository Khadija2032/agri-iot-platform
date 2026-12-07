# Smart.agrinet — Agri IoT Platform (Architecture Microservices)

<p align="center">
  <img src="docs/assets/logo_smart_agrinet.png" alt="Logo Smart.agrinet" width="240" />
</p>

Plateforme de supervision agricole IoT basée sur une architecture microservices événementielle (**MQTT / Mosquitto**, **FastAPI**, **SQLite par service**, **API Gateway**, **Simulateur** et **Dashboard Web**).

## Équipe & Module

- **Module :** Systèmes Répartis et Distribués — Master d'Excellence (IL, ADIA & IISE), Université Ibn Zohr, Faculté des Sciences d'Agadir
- **Catégorie & Sujet :** Catégorie A — Projet 3 : Plateforme de supervision de données IoT (Domaine agricole)
- **Membres :**
  - **Khadija BOUSKOUR** (`Khadija2032`) — Architecture distribuée, contrats JSON Schema, microservices (`device`, `ingestion`, `analysis`, `alert`, `monitoring`, `api_gateway`), Dashboard web, Docker Compose, scripts d'expérimentation & documentation
  - *[Ajouter les coéquipiers et leurs rôles le cas échéant]*

## Livrables documentaires & Résultats

- **Rapport technique (≤ 20 pages) :** [`docs/rapport.pdf`](docs/rapport.pdf) (source HTML : [`docs/rapport_source.html`](docs/rapport_source.html))
- **Présentation de soutenance (11 slides) :** [`docs/presentation.pdf`](docs/presentation.pdf) (source HTML : [`docs/presentation_source.html`](docs/presentation_source.html))
- **Résultats expérimentaux (charge & panne) :** [`docs/experiments/benchmark_summary.md`](docs/experiments/benchmark_summary.md), [`docs/experiments/panne_report.md`](docs/experiments/panne_report.md), [`docs/experiments/performance_charts.svg`](docs/experiments/performance_charts.svg)

## Structure du projet

```text
agri_iot_platform/
├── services/
│   ├── device_service/      # Registre des capteurs (REST :8001)
│   ├── ingestion_service/   # Réception MQTT & Outbox (REST :8002)
│   ├── analysis_service/    # Détection d'anomalies & Outbox (REST :8003)
│   ├── alert_service/       # Gestion des alertes & acquittement (REST :8004)
│   ├── monitoring_service/  # Disponibilité & historique MQTT (REST :8005)
│   └── api_gateway/         # Point d'entrée unique REST (REST :8000)
├── contracts/               # Contrats JSON Schema v1.0 (events/ & schemas/)
├── simulator/               # Simulateur de capteurs IoT (MQTT + Gateway)
├── dashboard/               # Interface web de supervision (:8080)
├── scripts/                 # Scripts PowerShell de démarrage, arrêt & test
├── tests/                   # Tests unitaires et d'intégration
├── docs/architecture/       # Documentation technique des phases et contrats
├── mqtt/                    # Configuration du broker Mosquitto (:1883)
├── data/                    # Bases SQLite isolées de chaque service
└── _archive/                # Ancien monolithe, sauvegardes DB et archives de phases
```

## Démarrage avec Docker (recommandé — toute la plateforme en conteneurs)

> **Important :** si les services tournaient déjà en local (`.venv`), arrêtez-les d'abord avec `.\scripts\stop_platform.ps1` pour libérer les ports `8000..8005` et `8080`.

```powershell
# 1. Construire les 8 conteneurs et démarrer toute la pile
docker compose up -d --build

# 2. Vérifier l'état des conteneurs
docker compose ps

# 3. Lancer la simulation IoT (dans votre .venv local vers Docker :8000 et :1883)
.\.venv\Scripts\Activate.ps1
.\scripts\start_simulation.ps1

# 4. Vérifier toute la chaîne bout en bout
.\scripts\verifier_systeme.ps1

# 5. Arrêter les conteneurs
docker compose down
```

## Démarrage rapide local (sans Docker applicatif, PowerShell)

```powershell
# 1. Activer l'environnement virtuel
.\.venv\Scripts\Activate.ps1

# 2. Démarrer toute la plateforme (Mosquitto + 6 microservices + Dashboard)
.\scripts\start_platform.ps1

# 3. Lancer un capteur simulé (dans un terminal dédié)
python -m simulator.device_simulator --device-id SIM_ZONE_01 --name "Serre Principale" --zone "Zone Nord" --scenario mixed --interval 3

# 4. Vérifier toute la chaîne bout en bout
.\scripts\verifier_systeme.ps1

# 5. Arrêter les services
.\scripts\stop_platform.ps1
```

## Accès

- **Dashboard Web :** `http://127.0.0.1:8080`
- **API Gateway :** `http://127.0.0.1:8000/docs`
- **Services directs :** `8001` (Device), `8002` (Ingestion), `8003` (Analysis), `8004` (Alert), `8005` (Monitoring)
- **Broker MQTT :** `127.0.0.1:1883`

## Tests automatisés et expérimentations

```powershell
# Suite complète des 45 tests unitaires et d'intégration
.\.venv\Scripts\python.exe -m pytest -v

# Vérification bout en bout sur les 8 conteneurs Docker
.\scripts\verifier_systeme.ps1

# Scénario de tolérance aux pannes (arrêt/reprise de alert-service + idempotence)
.\scripts\test_panne.ps1

# Benchmark de montée en charge HTTP (API Gateway) + pipeline MQTT
.\.venv\Scripts\python.exe .\scripts\benchmark_performance.py

# Nettoyage des données de test (ajouter -All pour tout réinitialiser)
.\scripts\clean_test_data.ps1
```
