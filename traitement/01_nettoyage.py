# Job 1 (batch) : /raw (bruts) -> /silver (Parquet nettoyé et typé)
#
#   docker compose exec jupyter spark-submit /home/jovyan/projet/traitement/01_nettoyage.py
#
# Ce que fait le job :
#   1. éCO2mix régional et national : fichiers « définitifs » + « temps réel » réunis,
#      dates converties, nombres typés, doublons retirés.
#   2. Météo-France : 24 fichiers .csv.gz lus directement, moyenne horaire par département,
#      puis rattachement à la région grâce à regions.csv.
#   3. Ecowatt : niveau d'alerte par jour (1 vert, 2 orange, 3 rouge).
from pyspark.sql import functions as F

from commun import (RAW, SILVER, FILIERES_REGION, FILIERES_NATIONAL, ECHANGES,
                    session, lire_csv, nombre, colonnes_presentes)

spark = session("01_nettoyage", memoire="2500m")


def eco2mix(nom_def, nom_tr, cles, colonnes_nombres):
    """Réunit le fichier définitif et le fichier temps réel d'éCO2mix, puis nettoie."""
    morceaux = []
    for nom, origine in [(nom_def, "definitif"), (nom_tr, "temps_reel")]:
        brut = lire_csv(spark, f"{RAW}/eco2mix/{nom}")
        nombres = colonnes_presentes(brut, colonnes_nombres)
        df = brut.select(
            *[F.col(c) for c in cles if c != "date_heure"],
            F.to_timestamp("date_heure").alias("date_heure"),        # ISO avec fuseau -> instant UTC
            *[nombre(c).alias(c) for c in nombres],
            F.lit(origine).alias("origine"))
        # Colonnes absentes de ce fichier : ajoutées vides, pour pouvoir réunir les deux
        for c in colonnes_nombres:
            if c not in nombres:
                df = df.withColumn(c, F.lit(None).cast("double"))
        morceaux.append(df.select(*cles, *colonnes_nombres, "origine"))

    definitif, temps_reel = morceaux
    # Le temps réel ne sert que pour la période que le fichier définitif ne couvre pas encore
    fin_definitif = definitif.agg(F.max("date_heure")).first()[0]
    tout = definitif.unionByName(temps_reel.where(F.col("date_heure") > F.lit(fin_definitif)))

    # Lignes vides (créneaux futurs, quarts d'heure sans mesure) et doublons retirés
    return (tout.where(F.col("date_heure").isNotNull() & F.col("consommation").isNotNull())
                .dropDuplicates([c for c in cles])
                .withColumn("annee", F.year("date_heure")))


print("1. éCO2mix régional")
regional = eco2mix("eco2mix_regional.csv", "eco2mix_regional_tr.csv",
                   ["code_insee_region", "libelle_region", "date_heure"],
                   ["consommation"] + FILIERES_REGION + ["ech_physiques"])
regional.write.mode("overwrite").partitionBy("annee").parquet(f"{SILVER}/eco2mix_regional")

print("2. éCO2mix national")
national = eco2mix("eco2mix_national.csv", "eco2mix_national_tr.csv",
                   ["date_heure"],
                   ["consommation", "prevision_j", "prevision_j1", "taux_co2", "ech_physiques"]
                   + FILIERES_NATIONAL + ECHANGES)
national.write.mode("overwrite").partitionBy("annee").parquet(f"{SILVER}/eco2mix_national")

print("3. Météo-France (lecture des .csv.gz)")
regions = lire_csv(spark, f"{RAW}/referentiel/regions.csv")
meteo_brute = lire_csv(spark, f"{RAW}/meteo/H_*.csv.gz")
mesures = colonnes_presentes(meteo_brute, ["T", "FF", "RR1", "U"])
meteo = (meteo_brute
         .select(F.trim("NUM_POSTE").alias("poste"),
                 F.to_timestamp(F.trim("AAAAMMJJHH"), "yyyyMMddHH").alias("date_heure"),
                 *[nombre(c).alias(c) for c in mesures])
         .withColumn("departement", F.substring("poste", 1, 2))
         .where(F.col("date_heure") >= "2020-01-01"))
# Valeurs aberrantes (capteur en panne) écartées
meteo = (meteo.withColumn("T", F.when(F.col("T").between(-40, 50), F.col("T")))
              .withColumn("FF", F.when(F.col("FF").between(0, 80), F.col("FF")))
              .withColumn("RR1", F.when(F.col("RR1").between(0, 200), F.col("RR1"))))

noms = {"T": "temperature", "FF": "vent", "RR1": "pluie", "U": "humidite"}
meteo_horaire = (meteo.groupBy("departement", "date_heure")
                 .agg(*[F.avg(c).alias(noms[c]) for c in mesures],
                      F.countDistinct("poste").alias("nb_stations"))
                 .join(F.broadcast(regions.withColumnRenamed("departement_meteo", "departement")),
                       "departement")
                 .withColumn("annee", F.year("date_heure")))
meteo_horaire.write.mode("overwrite").partitionBy("annee").parquet(f"{SILVER}/meteo_horaire")

print("4. Ecowatt")
# Ancien signal (2020-2022) : un niveau par région et par moment de la journée (nuit, matin, après-midi, soir).
# Nouveau signal (2022-) : une couleur par jour pour la France (couleur_du_jour) + un niveau par heure.
# Niveaux : 1 vert, 2 orange, 3 rouge. On garde, pour chaque jour, le pire niveau annoncé.
ancien = lire_csv(spark, f"{RAW}/ecowatt/signal_ecowatt.csv")
ancien = ancien.select(F.to_date("date").alias("jour"),
                       F.greatest(*[nombre(c) for c in ["nuit", "matin", "apres_midi", "soir"]])
                        .cast("int").alias("niveau"))
nouveau = lire_csv(spark, f"{RAW}/ecowatt/nouveau_signal_ecowatt.csv")
nouveau = nouveau.select(F.to_date("date").alias("jour"), nombre("couleur_du_jour").cast("int").alias("niveau"))
alertes = (ancien.unionByName(nouveau)
           .where(F.col("jour").isNotNull() & F.col("niveau").between(1, 3))
           .groupBy("jour").agg(F.max("niveau").alias("niveau")))
alertes.write.mode("overwrite").parquet(f"{SILVER}/ecowatt")

for nom in ["eco2mix_regional", "eco2mix_national", "meteo_horaire", "ecowatt"]:
    print(f"  {SILVER}/{nom} : {spark.read.parquet(f'{SILVER}/{nom}').count()} lignes")
spark.stop()
