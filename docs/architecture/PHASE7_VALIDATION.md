# Phase 7 — Installation et validation (Windows PowerShell)

Exécuter toutes les commandes depuis la racine :
`C:\Users\user\Desktop\agri_iot_platform_starter\agri_iot_platform`

## 1. Vérifier l'extraction
L'archive contient un dossier racine `agri_iot_phase7_monitoring_service`.
Après `Expand-Archive`, le dossier source attendu est :
`.\agri_iot_phase7_monitoring_service\services\monitoring_service`

```powershell
$source = ".\agri_iot_phase7_monitoring_service\services\monitoring_service"
Test-Path "$source\requirements.txt"
Test-Path "$source\app\main.py"
(Get-Item "$source\app\main.py").Length
```

Les deux premières commandes doivent afficher `True` et la taille doit être supérieure à zéro.

## 2. Sauvegarder puis intégrer le service
Cette étape ne remplace pas les autres microservices. Si un service monitoring existe déjà, arrêtez-vous et comparez-le avant de continuer.

```powershell
if (Test-Path ".\services\monitoring_service") {
    throw "services\monitoring_service existe déjà. Faites une sauvegarde et comparez avant remplacement."
}
New-Item -ItemType Directory -Force ".\services" | Out-Null
Copy-Item "$source" ".\services\" -Recurse
```

Les fichiers de contrats ne sont pas copiés : le service tolère les enveloppes JSON usuelles et aucun contrat partagé existant n'est modifié.

## 3. Installer les dépendances
Utiliser Python du venv pour éviter l'appel direct à `pip.exe` :

```powershell
python -m pip install -r .\services\monitoring_service\requirements.txt
```

Si `python` ne pointe pas vers le venv :
```powershell
.\.venv\Scripts\python.exe -m pip install -r .\services\monitoring_service\requirements.txt
```

Ne désactivez pas les politiques de sécurité Windows si une commande est bloquée.

## 4. Lancer les tests unitaires
```powershell
python -m pytest .\services\monitoring_service\tests -v
```
Résultat attendu : 5 tests passent (4 tests de traitement + 1 test API).

## 5. Configurer le broker MQTT
Le service est prévu sur le port REST `8005`. Par défaut, MQTT utilise `localhost:1883`.

Vérifier le broker :
```powershell
docker compose ps
Test-NetConnection 127.0.0.1 -Port 1883
```

**Très important :** les noms de topics des phases précédentes peuvent différer. Avant de démarrer le service, vérifiez les topics exacts dans les configurations MQTT des services Ingestion, Analysis et Device. Définissez ensuite les variables `MQTT_STATUS_TOPIC` et `MQTT_MEASUREMENT_TOPIC` selon vos topics réels. Ne modifiez pas les topics producteurs pour les faire correspondre à des valeurs supposées.

Exemple de configuration temporaire dans PowerShell (adapter les topics après vérification) :
```powershell
$env:MQTT_HOST = "127.0.0.1"
$env:MQTT_PORT = "1883"
$env:MQTT_STATUS_TOPIC = "agri/devices/+/status"
$env:MQTT_MEASUREMENT_TOPIC = "agri/measurements/created"
$env:MONITORING_OFFLINE_AFTER_SECONDS = "300"
$env:MQTT_ENABLED = "true"
```

## 6. Démarrer le Monitoring Service
Dans un terminal PowerShell dédié :
```powershell
python -m uvicorn services.monitoring_service.app.main:app --host 0.0.0.0 --port 8005
```
Laisser ce terminal ouvert.

## 7. Vérifier les endpoints (autre terminal)
```powershell
Invoke-RestMethod http://127.0.0.1:8005/health
Invoke-RestMethod http://127.0.0.1:8005/api/v1/monitoring/summary
Invoke-RestMethod http://127.0.0.1:8005/api/v1/monitoring/devices
```
Documentation : `http://127.0.0.1:8005/docs`

## 8. Tester l'historique via MQTT
Publier un événement de test avec un `device_id` explicite. Exemple :
```powershell
$payload = '{"event_id":"phase7-test-001","event_type":"device.status.changed","occurred_at":"2026-12-03T20:00:00+00:00","payload":{"device_id":"PHASE7_TEST_DEVICE","status":"online"}}'
docker exec agri_mqtt_broker mosquitto_pub -h localhost -t "agri/devices/PHASE7_TEST_DEVICE/status" -m $payload -q 1
```
Cette commande suppose que le conteneur s'appelle `agri_mqtt_broker` et que le topic correspond à la variable `MQTT_STATUS_TOPIC`. Adaptez-les si votre installation diffère.

Après publication :
```powershell
Invoke-RestMethod http://127.0.0.1:8005/api/v1/monitoring/devices
Invoke-RestMethod http://127.0.0.1:8005/api/v1/monitoring/devices/PHASE7_TEST_DEVICE
Invoke-RestMethod "http://127.0.0.1:8005/api/v1/monitoring/devices/PHASE7_TEST_DEVICE/history?limit=10"
```
Le device de test doit apparaître et l'historique doit contenir l'événement `phase7-test-001`.

## 9. Vérifier l'isolation de la base
```powershell
Test-Path .\data\monitoring_service\monitoring.db
```
Le résultat doit être `True`. La base appartient exclusivement au Monitoring Service.

## Critères de validation de la phase
- [ ] Les fichiers sont présents et non vides.
- [ ] Les dépendances s'installent dans le venv.
- [ ] Les tests unitaires passent.
- [ ] `/health` répond.
- [ ] Le résumé et la liste des équipements répondent.
- [ ] Un événement MQTT est consommé.
- [ ] L'équipement apparaît dans l'état courant et son historique.
- [ ] La base indépendante est créée.

Ne considérez pas la phase validée tant que chaque critère n'est pas confirmé.
