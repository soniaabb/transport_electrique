#!/bin/bash
# Ingestion : télécharge les données brutes, puis les copie dans HDFS.

ODRE=https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets
METEO=https://meteofrance.s3.sbg.io.cloud.ovh.net/data/synchro_ftp/BASE/HOR

# Télécharge l'adresse $1 dans le fichier $2, sauf si le fichier est déjà là
telecharger() {
  if [ ! -f "$2" ]; then
    echo "Téléchargement de $2"
    curl -sfL -o "$2" "$1"
  fi
}

mkdir -p /donnees/eco2mix /donnees/ecowatt /donnees/meteo /donnees/referentiel

echo "1. Électricité (RTE)"
cd /donnees/eco2mix
telecharger $ODRE/eco2mix-regional-cons-def/exports/csv eco2mix_regional.csv
telecharger $ODRE/eco2mix-national-cons-def/exports/csv eco2mix_national.csv
telecharger $ODRE/eco2mix-regional-tr/exports/csv eco2mix_regional_tr.csv
telecharger $ODRE/eco2mix-national-tr/exports/csv eco2mix_national_tr.csv

cd /donnees/ecowatt
telecharger $ODRE/signal-ecowatt/exports/csv signal_ecowatt.csv
telecharger $ODRE/nouveau_signal_ecowatt/exports/csv nouveau_signal_ecowatt.csv

echo "2. Météo-France : 12 départements (ceux de regions.csv), 2020 à 2026"
cd /donnees/meteo
telecharger $METEO/H_descriptif_champs.csv H_descriptif_champs.csv
for dep in 75 45 21 76 59 67 44 35 33 31 69 13; do
  telecharger $METEO/H_${dep}_previous-2020-2024.csv.gz H_${dep}_2020-2024.csv.gz
  telecharger $METEO/H_${dep}_latest-2025-2026.csv.gz H_${dep}_2025-2026.csv.gz
done

echo "3. Table des régions"
cp /ingestion/regions.csv /donnees/referentiel/

echo "4. Copie dans HDFS"
hdfs dfsadmin -safemode wait
hdfs dfs -mkdir -p /raw
hdfs dfs -put -f /donnees/* /raw/
hdfs dfs -du -h /raw
echo "Terminé"
