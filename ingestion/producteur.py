# Producteur temps réel : envoie les nouvelles données éCO2mix dans Kafka.
# Toutes les 5 minutes, il demande à l'API seulement les lignes plus récentes
# que la dernière envoyée (le « curseur »), comme une synchro incrémentale Fivetran.
import os
import json
import time
from datetime import datetime, timedelta, timezone

import requests
from kafka import KafkaProducer

API = "https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets/{}/exports/json"

# Jeu de données ODRÉ  ->  topic Kafka
SOURCES = {
    "eco2mix-national-tr": "eco2mix_national_tr",
    "eco2mix-regional-tr": "eco2mix_regional_tr",
}

# Le curseur est gardé dans un fichier : après un redémarrage, on ne renvoie pas les mêmes lignes
FICHIER_CURSEURS = "/home/jovyan/projet/ingestion/curseurs.json"


def lire_curseurs():
    if os.path.exists(FICHIER_CURSEURS):
        with open(FICHIER_CURSEURS) as f:
            return json.load(f)
    # Premier lancement : on part d'hier, pour avoir tout de suite des données
    hier = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    return {jeu: hier for jeu in SOURCES}


def ecrire_curseurs(curseurs):
    with open(FICHIER_CURSEURS, "w") as f:
        json.dump(curseurs, f, indent=2)


producteur = KafkaProducer(bootstrap_servers="kafka:9092",
                           value_serializer=lambda v: json.dumps(v).encode("utf-8"))
curseurs = lire_curseurs()

while True:
    for jeu, topic in SOURCES.items():
        filtre = f"date_heure > date'{curseurs[jeu]}' and consommation is not null"
        try:
            lignes = requests.get(API.format(jeu), params={"where": filtre, "order_by": "date_heure"}).json()
        except requests.RequestException as erreur:
            print("Erreur réseau, on réessaie au prochain tour :", erreur)
            continue

        for ligne in lignes:
            cle = ligne.get("code_insee_region", "France")      # la région, ou "France" pour le national
            producteur.send(topic, ligne, key=cle.encode("utf-8"))
        producteur.flush()

        if lignes:
            curseurs[jeu] = lignes[-1]["date_heure"]            # la plus récente envoyée
            ecrire_curseurs(curseurs)
        print(f"{topic} : {len(lignes)} nouvelles lignes, curseur = {curseurs[jeu]}")

    time.sleep(300)
