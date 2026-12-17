# Job 2 (batch) : /silver -> /gold (agrégats pour le tableau de bord)
#
#   docker compose exec jupyter spark-submit /home/jovyan/projet/traitement/02_agregats.py
#
# Chaque table « gold » répond à une question du tableau de bord :
#   conso_journaliere_region   Comment évoluent consommation et météo, jour par jour, par région ?
#   conso_journaliere_national Consommation, prévision, CO2 et production de la France, par jour
#   thermosensibilite          Combien de MW de plus quand il fait 1 °C de moins ? (courbe par région)
#   gradient_chauffage         La même chose résumée en un chiffre par région (pente sous 15 °C)
#   mix_mensuel                D'où vient l'électricité, mois par mois, et combien de CO2 ?
#   profil_horaire             À quelle heure consomme-t-on, selon la saison et le jour ?
#   erreur_prevision           RTE prévoit-il bien la consommation ?
#   echanges_mensuels          À qui la France vend-elle (ou achète-t-elle) de l'électricité ?
#   couverture_regionale       Quelles régions produisent plus qu'elles ne consomment ?
#   eolien_vent                L'éolien suit-il vraiment le vent mesuré ?
#   ecowatt_jours              Les jours d'alerte Ecowatt : quelle météo, quelle consommation ?
#   indicateurs                Chiffres clés (périodes couvertes, volumes)
from pyspark.sql import functions as F

from commun import (SILVER, FILIERES_REGION, FILIERES_NATIONAL, ECHANGES, BAS_CARBONE,
                    session, somme, ecrire_gold)

spark = session("02_agregats", memoire="2500m")

regional = spark.read.parquet(f"{SILVER}/eco2mix_regional")
national = spark.read.parquet(f"{SILVER}/eco2mix_national")
meteo = spark.read.parquet(f"{SILVER}/meteo_horaire")
ecowatt = spark.read.parquet(f"{SILVER}/ecowatt")

# Les dates sont en UTC. Pour parler d'« heure de la journée » ou de « jour », on passe à l'heure de Paris.
def heure_paris(colonne="date_heure"):
    return F.from_utc_timestamp(F.col(colonne), "Europe/Paris")

# Énergie d'une journée (GWh) = puissance moyenne (MW) x 24 h / 1000.
# On passe par la moyenne : ça marche quel que soit le pas (15 min, 30 min) et s'il manque des créneaux.
def gwh(colonne):
    return F.round(F.avg(colonne) * 24 / 1000, 2)


print("1. Consommation et météo par région et par jour")
# éCO2mix est au pas de 30 min, la météo au pas d'1 h : on ramène éCO2mix à l'heure, puis on joint
regional_h = (regional
              .withColumn("heure", F.date_trunc("hour", "date_heure"))
              .groupBy("code_insee_region", "libelle_region", "heure")
              .agg(*[F.avg(c).alias(c) for c in ["consommation"] + FILIERES_REGION]))
meteo_h = meteo.select("code_insee_region", F.col("date_heure").alias("heure"),
                       "ville_meteo", "temperature", "vent", "pluie")
regional_meteo = regional_h.join(meteo_h, ["code_insee_region", "heure"], "left")

conso_region = (regional_meteo
                .withColumn("jour", F.to_date(heure_paris("heure")))
                .groupBy("code_insee_region", "libelle_region", "jour")
                .agg(F.round(F.avg("consommation")).alias("conso_moy_mw"),
                     F.round(F.max("consommation")).alias("conso_max_mw"),
                     gwh("consommation").alias("conso_gwh"),
                     *[gwh(c).alias(f"{c}_gwh") for c in FILIERES_REGION],
                     F.round(F.avg("temperature"), 1).alias("temperature"),
                     F.round(F.min("temperature"), 1).alias("temperature_min"),
                     F.round(F.avg("vent"), 1).alias("vent"),
                     F.round(F.sum("pluie"), 1).alias("pluie_mm"),
                     F.count("consommation").alias("nb_heures"))
                .where(F.col("nb_heures") >= 20)                 # jours presque complets seulement
                .withColumn("jour_semaine", F.dayofweek("jour"))  # 1 = dimanche, 7 = samedi
                .withColumn("week_end", F.col("jour_semaine").isin(1, 7)))
conso_region.cache()
ecrire_gold(conso_region, "conso_journaliere_region")

print("2. France par jour")
conso_france = (national
                .withColumn("jour", F.to_date(heure_paris()))
                .groupBy("jour")
                .agg(F.round(F.avg("consommation")).alias("conso_moy_mw"),
                     F.round(F.max("consommation")).alias("pic_mw"),
                     gwh("consommation").alias("conso_gwh"),
                     F.round(F.avg("prevision_j")).alias("prevision_j_mw"),
                     F.round(F.avg("taux_co2"), 1).alias("taux_co2"),
                     *[gwh(c).alias(f"{c}_gwh") for c in FILIERES_NATIONAL],
                     *[gwh(c).alias(f"{c}_gwh") for c in ECHANGES]))
# Température « France » = moyenne des 12 villes ce jour-là
temp_france = (conso_region.where(F.col("temperature").isNotNull())
               .groupBy("jour").agg(F.round(F.avg("temperature"), 1).alias("temperature")))
conso_france = conso_france.join(temp_france, "jour", "left")
conso_france.cache()
ecrire_gold(conso_france, "conso_journaliere_national")

print("3. Thermosensibilité : consommation selon la température")
avec_meteo = conso_region.where(F.col("temperature").isNotNull() & ~F.col("week_end"))
thermo = (avec_meteo
          .withColumn("temperature_arrondie", F.round("temperature").cast("int"))
          .groupBy("code_insee_region", "libelle_region", "temperature_arrondie")
          .agg(F.round(F.avg("conso_moy_mw")).alias("conso_moy_mw"),
               F.count("*").alias("nb_jours"))
          .where(F.col("nb_jours") >= 5))
ecrire_gold(thermo, "thermosensibilite")

# Pente de la droite conso = a x température + b, sur les jours froids (< 15 °C, chauffage allumé).
# a = covariance / variance. Un a de -150 veut dire : 1 °C de moins -> 150 MW de plus.
gradient = (avec_meteo.where(F.col("temperature") < 15)
            .groupBy("code_insee_region", "libelle_region")
            .agg(F.round(F.covar_samp("temperature", "conso_moy_mw")
                         / F.var_samp("temperature"), 1).alias("mw_par_degre"),
                 F.round(F.corr("temperature", "conso_moy_mw"), 3).alias("correlation"),
                 F.round(F.avg("conso_moy_mw")).alias("conso_moy_mw"),
                 F.count("*").alias("nb_jours")))
ecrire_gold(gradient, "gradient_chauffage")

print("4. Mix de production et CO2 par mois")
mois = F.date_trunc("month", heure_paris()).cast("date")
prod_nat = [f"{c}_gwh" for c in FILIERES_NATIONAL if c != "pompage"]
mix = (conso_france.withColumn("mois", F.date_trunc("month", "jour").cast("date"))
       .groupBy("mois")
       .agg(*[F.round(F.sum(f"{c}_gwh"), 1).alias(f"{c}_gwh") for c in FILIERES_NATIONAL],
            F.round(F.sum("conso_gwh"), 1).alias("conso_gwh"),
            F.round(F.sum(somme(prod_nat)), 1).alias("production_gwh"),
            F.round(F.sum(somme([f"{c}_gwh" for c in BAS_CARBONE])), 1).alias("bas_carbone_gwh"),
            F.round(F.avg("taux_co2"), 1).alias("taux_co2"),
            F.count("*").alias("nb_jours"))                  # pour écarter les mois incomplets
       .withColumn("part_bas_carbone_pct",
                   F.round(F.col("bas_carbone_gwh") / F.col("production_gwh") * 100, 1)))
ecrire_gold(mix, "mix_mensuel")

print("5. Profil horaire de la consommation")
local = heure_paris()
saison = (F.when(F.month(local).isin(12, 1, 2), "hiver")
          .when(F.month(local).isin(3, 4, 5), "printemps")
          .when(F.month(local).isin(6, 7, 8), "été")
          .otherwise("automne"))
profil = (national
          .withColumn("saison", saison)
          .withColumn("type_jour", F.when(F.dayofweek(local).isin(1, 7), "week-end").otherwise("semaine"))
          .withColumn("heure", F.hour(local) + F.floor(F.minute(local) / 30) / 2)   # pas de 30 min
          .groupBy("saison", "type_jour", "heure")
          .agg(F.round(F.avg("consommation")).alias("conso_moy_mw"),
               F.round(F.avg("solaire")).alias("solaire_mw"),
               F.round(F.avg("taux_co2"), 1).alias("taux_co2")))
ecrire_gold(profil, "profil_horaire")

print("6. Qualité des prévisions RTE")
erreur = (national.where(F.col("prevision_j").isNotNull())
          .withColumn("mois", mois)
          .groupBy("mois")
          .agg(F.round(F.avg(F.abs(F.col("prevision_j") - F.col("consommation")) / F.col("consommation")) * 100, 2)
                .alias("erreur_j_pct"),
               F.round(F.avg(F.abs(F.col("prevision_j1") - F.col("consommation")) / F.col("consommation")) * 100, 2)
                .alias("erreur_j1_pct"),
               F.round(F.avg(F.col("prevision_j") - F.col("consommation"))).alias("biais_j_mw")))
ecrire_gold(erreur, "erreur_prevision")

print("7. Échanges avec les pays voisins")
echanges = (conso_france.withColumn("mois", F.date_trunc("month", "jour").cast("date"))
            .groupBy("mois")
            # Dans éCO2mix, un échange négatif est une exportation : on change le signe (positif = la France vend)
            .agg(*[F.round(-F.sum(f"{c}_gwh"), 1).alias(c.replace("ech_comm_", "")) for c in ECHANGES],
                 F.count("*").alias("nb_jours")))
ecrire_gold(echanges, "echanges_mensuels")

print("8. Couverture régionale : production / consommation")
prod_region = [f"{c}_gwh" for c in FILIERES_REGION if c != "pompage"]
couverture = (conso_region.withColumn("annee", F.year("jour"))
              .groupBy("code_insee_region", "libelle_region", "annee")
              .agg(F.round(F.sum("conso_gwh")).alias("conso_gwh"),
                   F.round(F.sum(somme(prod_region))).alias("production_gwh"),
                   *[F.round(F.sum(c)).alias(c) for c in prod_region],
                   F.count("*").alias("nb_jours"))
              .withColumn("taux_couverture_pct",
                          F.round(F.col("production_gwh") / F.col("conso_gwh") * 100, 1)))
ecrire_gold(couverture, "couverture_regionale")

print("9. Éolien et vent")
eolien = (regional_meteo.where(F.col("vent").isNotNull() & F.col("eolien").isNotNull())
          .withColumn("vent_arrondi", F.round(F.col("vent") * 2) / 2)     # classes de 0,5 m/s
          .groupBy("code_insee_region", "libelle_region", "vent_arrondi")
          .agg(F.round(F.avg("eolien")).alias("eolien_moy_mw"), F.count("*").alias("nb_heures"))
          .where(F.col("nb_heures") >= 20))
ecrire_gold(eolien, "eolien_vent")

print("10. Jours Ecowatt")
ecowatt_jours = (ecowatt.join(conso_france.select("jour", "conso_moy_mw", "pic_mw", "temperature",
                                                   "taux_co2", "nucleaire_gwh"), "jour", "left"))
ecrire_gold(ecowatt_jours, "ecowatt_jours")

print("11. Indicateurs clés")
indicateurs = (national.agg(F.min("date_heure").alias("debut_eco2mix"),
                            F.max("date_heure").alias("fin_eco2mix"),
                            F.count("*").alias("lignes_national"))
               .crossJoin(regional.agg(F.count("*").alias("lignes_regional")))
               .crossJoin(meteo.agg(F.min("date_heure").alias("debut_meteo"),
                                    F.max("date_heure").alias("fin_meteo"),
                                    F.sum("nb_stations").alias("mesures_meteo"))))
ecrire_gold(indicateurs, "indicateurs")

spark.stop()
