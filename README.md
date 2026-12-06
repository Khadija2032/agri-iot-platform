# Agri IoT Platform — Architecture Microservices

Plateforme de supervision agricole IoT basée sur une architecture microservices événementielle (**MQTT / Mosquitto**, **FastAPI**, **SQLite par service**, **API Gateway**, **Simulateur** et **Dashboard Web**).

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

## Tests automatisés

```powershell
python -m pytest -v
```
