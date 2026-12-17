# Projet Big Data : électricité et météo

On étudie la consommation et la production d'électricité en France (données RTE éCO2mix),
et on les relie à la météo (Météo-France).

## Démarrer

```bash
# 1. Tout démarrer (la 1re fois : construction de l'image)
docker compose up -d --build

# 2. Attendre la fin de l'ingestion (le message « Terminé »)
docker compose logs -f init

# 3. Lancer les traitements Spark batch (/raw -> /silver -> /gold), quelques minutes
docker compose exec jupyter bash /home/jovyan/projet/traitement/lancer_batch.sh

# 4. Ouvrir le tableau de bord : http://localhost:8501
```

Le temps réel démarre tout seul : le service `producteur` remplit Kafka, le service `streaming`
(Spark Structured Streaming) lit Kafka et écrit dans HDFS. Suivre : `docker compose logs -f producteur streaming`.


## Architecture

```
                         BATCH
ODRÉ (RTE) + Météo-France ──► init.sh ──► HDFS /raw ──► Spark 01_nettoyage ──► HDFS /silver ──► Spark 02_agregats ──► HDFS /gold ─┐
                                          (bruts)                              (Parquet propre)                      (agrégats)    │
                         TEMPS RÉEL                                                                                                 ├─► Streamlit
API éCO2mix temps réel ──► producteur.py ──► Kafka (2 topics) ──► Spark 03_streaming ──► HDFS /streaming ─────────────────────────┘    :8501
```

Les données suivent l'architecture **médaillon** : bronze (`/raw`, fichiers bruts intouchés),
argent (`/silver`, nettoyé et typé), or (`/gold`, petites tables prêtes à afficher).
C'est une architecture **Lambda** : une branche batch sur l'historique, une branche temps réel sur les nouvelles mesures,
réunies dans le tableau de bord.

| Dossier | Contenu | Qui |
|---------|---------|-----|
| `ingestion/` | `init.sh`, `regions.csv`, `producteur.py` | Adjakim |
| `traitement/` | `01_nettoyage.py`, `02_agregats.py` (batch), `03_streaming.py` (temps réel), `lancer_batch.sh` | Sonia |
| `dashboard/` | `app.py` (Streamlit), `donnees.py` (lecture HDFS) | Sonia |

## Les données (ingestion)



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
- national seulement : `prevision_j`, `prevision_j1` (MW), `taux_co2` (g/kWh), `ech_comm_angleterre`, `ech_comm_espagne`, `ech_comm_italie`, `ech_comm_suisse`, `ech_comm_allemagne_belgique` (MW, **négatif = la France exporte**)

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



## Les traitements (Spark)

### Batch

| Job | Lit | Écrit | Ce qu'il fait |
|-----|-----|-------|---------------|
| `01_nettoyage.py` | `/raw` | `/silver/eco2mix_regional`, `eco2mix_national`, `meteo_horaire`, `ecowatt` | Réunit fichiers définitifs et temps réel, convertit les dates (UTC), type les nombres, retire lignes vides et doublons. Lit les `.csv.gz` météo, écarte les valeurs aberrantes, fait la moyenne horaire par département et la rattache à la région. Ecowatt : pire signal du jour. |
| `02_agregats.py` | `/silver` | `/gold/*` (12 tables) | Jointure éCO2mix ↔ météo à l'heure, puis agrégats : voir ci-dessous. |

| Table `/gold` | Question |
|---------------|----------|
| `conso_journaliere_region` | Consommation, production et météo, par région et par jour |
| `conso_journaliere_national` | France par jour : consommation, prévision, CO2, filières, échanges, température moyenne |
| `thermosensibilite`, `gradient_chauffage` | Combien de MW de plus par degré en moins ? (pente = covariance / variance, jours ouvrés sous 15 °C) |
| `mix_mensuel` | Production par filière, part bas carbone et CO2, par mois |
| `profil_horaire` | Consommation moyenne par heure, selon la saison et semaine / week-end |
| `erreur_prevision` | Erreur moyenne des prévisions RTE J et J-1 |
| `echanges_mensuels` | Ventes et achats avec chaque voisin (positif = la France vend) |
| `couverture_regionale` | Production / consommation de chaque région, par an |
| `eolien_vent` | Production éolienne selon le vent mesuré |
| `ecowatt_jours` | Jours d'alerte Ecowatt avec la consommation et la température du jour |
| `indicateurs` | Périodes couvertes et volumes traités |

Les dates sont en UTC dans `/silver`. Les « jours » et « heures de la journée » de `/gold` sont en heure de Paris.

### Temps réel

`03_streaming.py` (service `streaming`) lit les deux topics Kafka toutes les minutes et écrit dans HDFS :

| Sortie | Contenu |
|--------|---------|
| `/streaming/national` | Chaque mesure + production totale, part bas carbone, écart à la prévision, alertes (écart > 3 %, CO2 > 50 g/kWh) |
| `/streaming/regional` | Chaque mesure régionale + taux de couverture |
| `/streaming/regional_horaire` | Moyenne par région et par heure (fenêtre d'1 h, watermark d'1 h) |
| `/streaming/_checkpoints` | Position dans Kafka, pour reprendre après un redémarrage |

## Le tableau de bord

http://localhost:8501, 7 onglets : vue d'ensemble, météo et consommation, mix et CO2, régions,
habitudes et prévisions, échanges et Ecowatt, temps réel. Chaque graphique a un « Voir les données ».
L'habillage (palette rose / bordeaux, illustrations dessinées en SVG, animations) est dans `dashboard/style.py`,
le thème Streamlit dans `dashboard/.streamlit/config.toml`. Aucune image n'est téléchargée : tout marche hors ligne
(seules les polices viennent de Google Fonts, avec une police de secours sinon).

Après un nouveau `lancer_batch.sh`, le tableau de bord garde ses données en cache 1 heure :
menu ⋮ → *Clear cache* pour les recharger tout de suite.

