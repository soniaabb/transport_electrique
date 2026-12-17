# Job 3 (temps réel) : Kafka -> Spark Structured Streaming -> HDFS /streaming
#
# Lancé automatiquement par le service « streaming » du docker-compose.
# À la main :  docker compose exec jupyter spark-submit /home/jovyan/projet/traitement/03_streaming.py
#
# Entrées : les topics remplis par ingestion/producteur.py (une ligne éCO2mix par message JSON)
#   eco2mix_national_tr   France entière, toutes les 15 min
#   eco2mix_regional_tr   12 régions, toutes les 15 min
#
# Sorties (Parquet, ajout toutes les minutes) :
#   /streaming/national         chaque mesure + écart à la prévision, part bas carbone, alertes
#   /streaming/regional         chaque mesure régionale + taux de couverture
#   /streaming/regional_horaire moyenne par région et par heure (fenêtre glissante d'1 h, avec watermark)
#
# Les « checkpoints » (dans /streaming/_checkpoints) retiennent où on en est dans Kafka :
# si le job redémarre, il reprend là où il s'était arrêté, sans perte ni doublon.
from pyspark.sql import functions as F
from pyspark.sql.types import StructType, StructField, StringType

from commun import (STREAMING, FILIERES_REGION, FILIERES_NATIONAL, BAS_CARBONE,
                    session, somme)

KAFKA = "kafka:9092"
DECLENCHEUR = "1 minute"
SEUIL_ECART_PREVISION = 3.0      # % : au-delà, la consommation s'écarte nettement de la prévision RTE
SEUIL_CO2 = 50.0                 # g/kWh : au-delà, l'électricité française est « carbonée » (gaz, charbon)

# Le streaming garde 1 cœur : l'autre reste libre pour les jobs batch
spark = session("03_streaming", coeurs=1, memoire="1g")


def schema(colonnes_texte, colonnes_nombres):
    # Tout en texte : l'API renvoie parfois un nombre entre guillemets ("pompage": "0"),
    # ce qui rendrait la ligne entière illisible avec un type nombre. On convertit après.
    return StructType([StructField(c, StringType()) for c in colonnes_texte + colonnes_nombres])


NOMBRES_NATIONAL = ["consommation", "prevision_j", "prevision_j1", "taux_co2", "ech_physiques"] + FILIERES_NATIONAL
NOMBRES_REGIONAL = ["consommation", "ech_physiques"] + FILIERES_REGION
SCHEMA_NATIONAL = schema(["date_heure"], NOMBRES_NATIONAL)
SCHEMA_REGIONAL = schema(["date_heure", "code_insee_region", "libelle_region"], NOMBRES_REGIONAL)


def lire_topic(topic, schema_json, colonnes_nombres):
    """Lit un topic Kafka et transforme chaque message JSON en colonnes."""
    return (spark.readStream.format("kafka")
            .option("kafka.bootstrap.servers", KAFKA)
            .option("subscribe", topic)
            .option("startingOffsets", "earliest")      # 1er lancement : tout ce que Kafka a gardé
            .option("failOnDataLoss", "false")
            .load()
            .select(F.from_json(F.col("value").cast("string"), schema_json).alias("m"),
                    F.col("timestamp").alias("recu_a"))
            .select("m.*", "recu_a")
            .select(*[F.col(c).cast("double").alias(c) if c in colonnes_nombres else F.col(c)
                      for c in [f.name for f in schema_json.fields] + ["recu_a"]])
            .withColumn("date_heure", F.to_timestamp("date_heure"))
            .where(F.col("date_heure").isNotNull() & F.col("consommation").isNotNull()))


def ecrire(df, nom, mode="append"):
    return (df.writeStream.format("parquet")
            .option("path", f"{STREAMING}/{nom}")
            .option("checkpointLocation", f"{STREAMING}/_checkpoints/{nom}")
            .outputMode(mode)
            .trigger(processingTime=DECLENCHEUR)
            .queryName(nom)
            .start())


# ---------- France : indicateurs calculés à chaque message ----------
production_nat = somme([c for c in FILIERES_NATIONAL if c != "pompage"])
national = (lire_topic("eco2mix_national_tr", SCHEMA_NATIONAL, NOMBRES_NATIONAL)
            .withColumn("production", production_nat)
            .withColumn("part_bas_carbone_pct", F.round(somme(BAS_CARBONE) / F.col("production") * 100, 1))
            .withColumn("ecart_prevision_pct",
                        F.round((F.col("consommation") - F.col("prevision_j")) / F.col("prevision_j") * 100, 2))
            .withColumn("alerte_prevision", F.abs(F.col("ecart_prevision_pct")) > SEUIL_ECART_PREVISION)
            .withColumn("alerte_co2", F.col("taux_co2") > SEUIL_CO2)
            .withColumn("jour", F.to_date("date_heure")))

# ---------- Régions : chaque mesure ----------
regional = (lire_topic("eco2mix_regional_tr", SCHEMA_REGIONAL, NOMBRES_REGIONAL)
            .withColumn("production", somme([c for c in FILIERES_REGION if c != "pompage"]))
            .withColumn("taux_couverture_pct", F.round(F.col("production") / F.col("consommation") * 100, 1))
            .withColumn("jour", F.to_date("date_heure")))

# ---------- Régions : agrégat par fenêtre d'une heure (état gardé par Spark) ----------
# Le watermark dit à Spark d'attendre les retardataires 1 h, puis de figer la fenêtre et de l'écrire.
regional_horaire = (regional
                    .withWatermark("date_heure", "1 hour")
                    .groupBy(F.window("date_heure", "1 hour"), "code_insee_region", "libelle_region")
                    .agg(F.round(F.avg("consommation")).alias("conso_moy_mw"),
                         F.round(F.avg("production")).alias("production_moy_mw"),
                         F.count("*").alias("nb_mesures"))
                    .select(F.col("window.start").alias("heure"), "code_insee_region", "libelle_region",
                            "conso_moy_mw", "production_moy_mw", "nb_mesures"))

ecrire(national, "national")
ecrire(regional, "regional")
ecrire(regional_horaire, "regional_horaire")
print("Streaming démarré : topics eco2mix_national_tr et eco2mix_regional_tr -> /streaming")
spark.streams.awaitAnyTermination()
