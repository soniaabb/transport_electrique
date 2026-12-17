# Outils partagés par les jobs Spark du projet.
#
# Les données sont rangées dans HDFS en trois couches (architecture « médaillon ») :
#   /raw     fichiers bruts, tels que téléchargés par ingestion/init.sh   (bronze)
#   /silver  données nettoyées et typées, en Parquet                        (argent)
#   /gold    petites tables d'agrégats, lues par le tableau de bord         (or)
#   /streaming  résultats du job temps réel (Kafka -> Spark -> HDFS)
import os

from pyspark.sql import SparkSession, functions as F

# Racine des données : HDFS dans Docker. On peut la changer (ex. dossier local) pour tester.
RACINE = os.environ.get("RACINE_DONNEES", "hdfs://namenode:9000")
MASTER = os.environ.get("SPARK_MASTER", "spark://spark-master:7077")

RAW = f"{RACINE}/raw"
SILVER = f"{RACINE}/silver"
GOLD = f"{RACINE}/gold"
STREAMING = f"{RACINE}/streaming"

# Filières de production d'éCO2mix (en MW). Toutes ne sont pas dans tous les fichiers.
FILIERES_REGION = ["thermique", "nucleaire", "eolien", "solaire", "hydraulique", "bioenergies", "pompage"]
FILIERES_NATIONAL = ["fioul", "charbon", "gaz", "nucleaire", "eolien", "solaire", "hydraulique",
                     "bioenergies", "pompage"]
ECHANGES = ["ech_comm_angleterre", "ech_comm_espagne", "ech_comm_italie", "ech_comm_suisse",
            "ech_comm_allemagne_belgique"]
# Sources sans émission directe de CO2
BAS_CARBONE = ["nucleaire", "eolien", "solaire", "hydraulique", "bioenergies"]


def session(nom, coeurs=None, memoire="2g"):
    """Crée la session Spark. coeurs = nombre max de cœurs pris sur le cluster."""
    builder = (SparkSession.builder.appName(nom).master(MASTER)
               .config("spark.executor.memory", memoire)
               .config("spark.sql.session.timeZone", "UTC")
               .config("spark.sql.shuffle.partitions", "24"))
    if coeurs:
        builder = builder.config("spark.cores.max", str(coeurs))
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark


def lire_csv(spark, chemin):
    """Lit un CSV « ; » brut. Tout est lu en texte : on type nous-mêmes, colonne par colonne."""
    df = spark.read.option("header", True).option("sep", ";").csv(chemin)
    # Les exports ODRÉ commencent par un BOM UTF-8 (caractère invisible) collé au 1er nom de colonne
    return df.toDF(*[c.lstrip("\ufeff").strip() for c in df.columns])


def nombre(colonne):
    """Texte -> nombre décimal. Accepte « 12.5 », « 12,5 » et les espaces ; vide -> null."""
    texte = F.regexp_replace(F.trim(F.col(colonne)), ",", ".")
    return F.when(texte == "", None).otherwise(texte).cast("double")


def colonnes_presentes(df, colonnes):
    return [c for c in colonnes if c in df.columns]


def somme(colonnes):
    """Somme de colonnes en ignorant les valeurs manquantes (null compte pour 0)."""
    total = F.lit(0.0)
    for c in colonnes:
        total = total + F.coalesce(F.col(c), F.lit(0.0))
    return total


def ecrire_gold(df, nom):
    """Les tables « gold » sont petites : un seul fichier Parquet, facile à lire pour le tableau de bord."""
    df.coalesce(1).write.mode("overwrite").parquet(f"{GOLD}/{nom}")
    print(f"  {GOLD}/{nom} : {df.count()} lignes")
