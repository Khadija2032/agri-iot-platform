# Architecture — Monitoring Service

```text
Device / Ingestion / Analysis services
                |
                | événements JSON via MQTT
                v
       Monitoring MQTT Consumer
                |
                v
       Normalisation + déduplication
                |
          SQLite dédiée
          /           \
 état courant       historique
          \           /
             REST API
```

Le service est un observateur : il ne commande pas les équipements et ne modifie aucune base externe.
L'état `online/offline` est une estimation basée sur la fraîcheur du dernier événement reçu, pas une preuve de connectivité réseau directe.
