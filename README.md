# Projet Big Data : électricité et météo

On étudie la consommation et la production d'électricité en France (données RTE éCO2mix),
et on les relie à la météo (Météo-France).

## Démarrer

```bash
docker compose up -d --build
docker compose logs -f init        # suit le téléchargement (attendre « Terminé »)
```

| Service | Adresse |
|---------|---------|
| HDFS    | http://localhost:9870 |
| Spark   | http://localhost:8080 |
| Jupyter | http://localhost:8888 |
| Kafka   | `kafka:9092` (conteneurs), `localhost:9094` (PC) |

Tout arrêter : `docker compose down`. Tout effacer, données comprises : `docker compose down -v`.

## Architecture

```
ODRÉ (RTE) + Météo-France ──► init.sh ──► volume « donnees » ──► HDFS /raw
API éCO2mix temps réel    ──► producteur.py ──► Kafka
HDFS + Kafka ──► Spark (batch et streaming) ──► tableau de bord
```

| Dossier | Contenu | Qui |
|---------|---------|-----|
| `ingestion/` | `init.sh`, `regions.csv`, `producteur.py` | Adjakim |
| `traitement/` | jobs Spark | Sonia |
| `dashboard/` | tableau de bord | Sonia |

## Les données (ingestion)

Toutes les sources sont ouvertes, sans clé d'API. Les données RTE viennent d'ODRÉ
(le portail open data des réseaux d'énergie) : ce sont les mêmes que sur data.rte-france.com, sans compte à créer.

| Fichier dans HDFS | Source | Contenu |
|-------------------|--------|---------|
| `/raw/eco2mix/eco2mix_regional.csv` | ODRÉ `eco2mix-regional-cons-def` | 12 régions, toutes les 30 min, 2013 à août 2026 |
| `/raw/eco2mix/eco2mix_regional_tr.csv` | ODRÉ `eco2mix-regional-tr` | Même chose pour les mois récents (pas encore consolidés) |
| `/raw/eco2mix/eco2mix_national.csv` | ODRÉ `eco2mix-national-cons-def` | France entière : consommation, prévisions, CO2, échanges |
| `/raw/eco2mix/eco2mix_national_tr.csv` | ODRÉ `eco2mix-national-tr` | Même chose pour les mois récents |
| `/raw/ecowatt/signal_ecowatt.csv` | ODRÉ `signal-ecowatt` | Alerte Ecowatt par jour et par région (2020-2022) |
| `/raw/ecowatt/nouveau_signal_ecowatt.csv` | ODRÉ `nouveau_signal_ecowatt` | Alerte Ecowatt par jour et par heure |
| `/raw/meteo/H_<dep>_<période>.csv.gz` | Météo-France, données horaires | Une ligne par station et par heure, 12 départements, 2020 à 2026 |
| `/raw/meteo/H_descriptif_champs.csv` | Météo-France | Signification des colonnes météo |
| `/raw/referentiel/regions.csv` | écrit par nous | Région ↔ département utilisé pour sa météo |

Les fichiers sont copiés **tels que téléchargés** (les fichiers météo restent en `.gz`, Spark les lit directement).

**Taille mesurée** : 918 Mo dans HDFS. Une fois décompressée, la météo fait 3,8 Go (11,4 millions de lignes),
soit environ **4,3 Go** de données en tout avec éCO2mix (550 Mo).

### Colonnes utiles

**éCO2mix** (séparateur `;`)
- `date_heure` : date et heure en UTC, par exemple `2026-08-31T21:30:00+00:00`
- `code_insee_region`, `libelle_region` (régional seulement)
- `consommation` : en MW
- filières de production en MW : `nucleaire`, `eolien`, `solaire`, `hydraulique`, `thermique` (régional) ou `gaz`, `charbon`, `fioul` (national), `bioenergies`
- national seulement : `prevision_j`, `prevision_j1` (MW), `taux_co2` (g/kWh), `ech_comm_angleterre`, `ech_comm_espagne`, `ech_comm_italie`, `ech_comm_suisse`, `ech_comm_allemagne_belgique` (MW, positif = export)

**Météo-France** (séparateur `;`)
- `NUM_POSTE` : numéro de la station (les 2 premiers chiffres = le département)
- `AAAAMMJJHH` : date et heure en UTC, par exemple `2020010113`
- `T` : température en °C
- `FF` : vent moyen en m/s
- `RR1` : pluie de l'heure en mm

**Table des régions** : `code_insee_region;libelle_region;departement_meteo;ville_meteo`.
On relie éCO2mix et la météo avec `code_insee_region` → `departement_meteo` → début de `NUM_POSTE`.

## Le temps réel (Kafka)

`ingestion/producteur.py` interroge l'API éCO2mix temps réel toutes les 5 minutes.
Il ne demande que les lignes plus récentes que la dernière envoyée (le « curseur », gardé dans `ingestion/curseurs.json`).
Au premier lancement, il envoie les dernières 24 heures.

| Topic | Clé | Message (JSON) |
|-------|-----|----------------|
| `eco2mix_national_tr` | `France` | une ligne de `eco2mix-national-tr` : `date_heure`, `consommation`, `prevision_j`, `taux_co2`, filières… |
| `eco2mix_regional_tr` | code de la région | une ligne de `eco2mix-regional-tr` : `date_heure`, `code_insee_region`, `consommation`, filières… |

Les messages ont les mêmes colonnes que les fichiers CSV du même jeu.

## Choix techniques

| Outil | Pourquoi |
|-------|----------|
| HDFS | Demandé. Garde les fichiers bruts, répartis en blocs. Un seul datanode, donc une copie par bloc (`dfs_replication=1`). |
| Spark | Demandé. Traite plusieurs Go en parallèle, en batch et en streaming. |
| Kafka | Demandé pour le temps réel. Garde les messages même si Spark redémarre. |
| `init.sh` dans Docker | Une commande récupère tout. Il ne retélécharge pas un fichier déjà présent. |
| Pas de YARN | Spark utilise son propre gestionnaire. Moins de services, moins de mémoire. |
| ODRÉ plutôt que l'API RTE | Mêmes données officielles de RTE, sans compte ni clé. |
| Météo 2020-2026, 12 départements | Plus de 2 Go avec la météo, tout en restant rapide à traiter. |
