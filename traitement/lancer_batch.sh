#!/bin/bash
# Lance les deux jobs batch, dans l'ordre, sur le cluster Spark.
#   docker compose exec jupyter bash /home/jovyan/projet/traitement/lancer_batch.sh
# À relancer après chaque nouvelle ingestion (init.sh). Durée : quelques minutes.
set -e
cd /home/jovyan/projet/traitement
echo "=== Job 1 : nettoyage /raw -> /silver ==="
spark-submit 01_nettoyage.py
echo "=== Job 2 : agrégats /silver -> /gold ==="
spark-submit 02_agregats.py
echo "Terminé. Tableau de bord : http://localhost:8501"
