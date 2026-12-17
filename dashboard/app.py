# Tableau de bord : électricité et météo en France
#   Lancé par le service « dashboard » du docker-compose -> http://localhost:8501
#
# Il ne calcule presque rien : il affiche les tables produites par Spark
#   /gold/*       (jobs batch 01_nettoyage.py et 02_agregats.py)
#   /streaming/*  (job temps réel 03_streaming.py, alimenté par Kafka)
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import donnees
import style

st.set_page_config(page_title="Électricité et météo en France", page_icon="⚡", layout="wide")

from style import (COULEURS, ORDRE_NATIONAL, ORDRE_REGIONAL, SERIES, FRAMBOISE, ROSE, ROSE_PALE, CORAIL,
                   TURQUOISE, GRIS, BORDEAUX, MISE_EN_PAGE, AXES)

NOMS = {"nucleaire": "Nucléaire", "gaz": "Gaz", "thermique": "Thermique fossile", "eolien": "Éolien",
        "solaire": "Solaire", "bioenergies": "Bioénergies", "hydraulique": "Hydraulique",
        "fioul": "Fioul", "charbon": "Charbon"}

st.html(style.CSS)


def graphique(fig, hauteur=380):
    fig.update_layout(height=hauteur, **MISE_EN_PAGE)
    fig.update_xaxes(**AXES)
    fig.update_yaxes(**AXES)
    fig.update_traces(selector=dict(type="scatter", mode="lines"), line_width=2.4)
    st.plotly_chart(fig, use_container_width=True)


def voir_donnees(df):
    with st.expander("🔎 Voir les données"):
        st.dataframe(df, use_container_width=True, hide_index=True)


@st.cache_data(ttl=3600, show_spinner="Lecture des résultats Spark dans HDFS…")
def gold(nom):
    df = donnees.gold(nom)
    for c in ["jour", "mois"]:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c])
    return df


# ---------- En-tête ----------
st.html(style.bandeau())

try:
    indicateurs = gold("indicateurs")
except Exception as erreur:
    st.error("Les résultats Spark ne sont pas encore dans HDFS. Lancez d'abord les jobs batch :\n\n"
             "`docker compose exec jupyter bash /home/jovyan/projet/traitement/lancer_batch.sh`\n\n"
             f"Détail : {erreur}")
    st.stop()

onglets = st.tabs(["💡 Vue d'ensemble", "🌡️ Météo et consommation", "🌬️ Mix et CO2", "🗺️ Régions",
                   "🕗 Habitudes et prévisions", "🔁 Échanges et Ecowatt", "🔴 Temps réel"])

# =====================================================================
with onglets[0]:
    france = gold("conso_journaliere_national").sort_values("jour")
    mix = gold("mix_mensuel").sort_values("mois")
    mix = mix[mix["nb_jours"] >= 28]                         # mois complets seulement
    ind = indicateurs.iloc[0]
    annee = int(france["jour"].dt.year.max()) - 1           # dernière année complète
    an = france[france["jour"].dt.year == annee]
    mix_an = mix[mix["mois"].dt.year == annee]

    st.html(style.intro("ensemble", "Vue d'ensemble",
                        "Ce que la France consomme, jour après jour, et pourquoi l'hiver pèse si lourd sur le réseau."))
    mesures = (ind["lignes_national"] + ind["lignes_regional"] + ind["mesures_meteo"]) / 1e6
    st.html(style.cartes([
        ("calendrier", "Période éCO2mix", f"{pd.Timestamp(ind['debut_eco2mix']).year} – {pd.Timestamp(ind['fin_eco2mix']).year}", None),
        ("donnees", "Mesures traitées", f"{mesures:.1f} M", "éCO2mix + stations météo"),
        ("eclair", f"Consommation {annee}", f"{an['conso_gwh'].sum() / 1000:.0f} TWh", None),
        ("feuille", f"Part bas carbone {annee}",
         f"{mix_an['bas_carbone_gwh'].sum() / mix_an['production_gwh'].sum() * 100:.1f} %", "nucléaire + renouvelables"),
        ("nuage", f"CO2 moyen {annee}", f"{an['taux_co2'].mean():.0f} g/kWh", None),
    ]))

    st.subheader("Consommation de la France, jour par jour")
    france["moyenne_30j"] = france["conso_moy_mw"].rolling(30, center=True).mean()
    fig = go.Figure()
    fig.add_scatter(x=france["jour"], y=france["conso_moy_mw"], name="Moyenne du jour",
                    mode="lines", line=dict(color=ROSE_PALE, width=1))
    fig.add_scatter(x=france["jour"], y=france["moyenne_30j"], name="Moyenne sur 30 jours",
                    mode="lines", line=dict(color=FRAMBOISE))
    fig.update_yaxes(title="MW")
    graphique(fig)
    st.caption("Chaque hiver la consommation monte de près de 50 % : le chauffage électrique. "
               "On voit aussi la baisse de l'hiver 2022-2023 (sobriété, prix de l'énergie).")

    st.subheader("Plus il fait froid, plus on consomme")
    avec_t = france.dropna(subset=["temperature"])
    fig = px.scatter(avec_t, x="temperature", y="conso_moy_mw", opacity=0.45,
                     color_discrete_sequence=[FRAMBOISE],
                     labels={"temperature": "Température moyenne des 12 villes (°C)",
                             "conso_moy_mw": "Consommation moyenne du jour (MW)"},
                     hover_data={"jour": "|%d/%m/%Y"})
    fig.update_layout(hovermode="closest")
    graphique(fig)
    voir_donnees(france)

# =====================================================================
with onglets[1]:
    gradient = gold("gradient_chauffage")
    gradient["pct_par_degre"] = (-gradient["mw_par_degre"] / gradient["conso_moy_mw"] * 100).round(2)
    gradient = gradient.sort_values("mw_par_degre")

    st.html(style.intro("meteo", "Météo et consommation",
                        "Quand il fait froid, les radiateurs s'allument : combien de mégawatts pour chaque degré perdu ?"))
    st.subheader("Combien de MW en plus quand la température baisse d'1 °C ?")
    st.caption("Pente de la consommation en fonction de la température, jours ouvrés sous 15 °C "
               "(calculée par Spark : covariance / variance).")
    gauche, droite = st.columns(2)
    with gauche:
        fig = px.bar(gradient, x=-gradient["mw_par_degre"], y="libelle_region", orientation="h",
                     color_discrete_sequence=[FRAMBOISE],
                     labels={"x": "MW de plus par °C en moins", "libelle_region": ""})
        fig.update_layout(hovermode="closest", title="En MW")
        graphique(fig, 420)
    with droite:
        fig = px.bar(gradient.sort_values("pct_par_degre"), x="pct_par_degre", y="libelle_region",
                     orientation="h", color_discrete_sequence=[ROSE],
                     labels={"pct_par_degre": "% de la consommation moyenne par °C en moins",
                             "libelle_region": ""})
        fig.update_layout(hovermode="closest", title="En % de la consommation de la région")
        graphique(fig, 420)
    voir_donnees(gradient)

    st.subheader("Courbe de consommation selon la température")
    thermo = gold("thermosensibilite")
    regions = sorted(thermo["libelle_region"].unique())
    choix = st.multiselect("Régions (3 au plus)", regions, max_selections=3,
                           default=[r for r in ["Île-de-France", "Auvergne-Rhône-Alpes", "Provence-Alpes-Côte d'Azur"]
                                    if r in regions])
    sel = thermo[thermo["libelle_region"].isin(choix)].sort_values("temperature_arrondie")
    fig = px.line(sel, x="temperature_arrondie", y="conso_moy_mw", color="libelle_region", markers=True,
                  color_discrete_sequence=SERIES, category_orders={"libelle_region": choix},
                  labels={"temperature_arrondie": "Température du jour (°C)",
                          "conso_moy_mw": "Consommation moyenne (MW)", "libelle_region": ""})
    graphique(fig)
    st.caption("La courbe descend jusqu'à 15-18 °C (chauffage), puis remonte un peu dans le Sud "
               "quand il fait très chaud (climatisation).")

    st.subheader("Une région, jour par jour")
    jours = gold("conso_journaliere_region")
    region = st.selectbox("Région", regions, key="region_jour")
    r = jours[jours["libelle_region"] == region].sort_values("jour")
    fig = go.Figure()
    fig.add_scatter(x=r["jour"], y=r["conso_moy_mw"], name="Consommation (MW)", mode="lines",
                    line=dict(color=FRAMBOISE, width=1))
    fig.update_yaxes(title="MW")
    graphique(fig, 300)
    fig = go.Figure()
    fig.add_scatter(x=r["jour"], y=r["temperature"], name="Température (°C)", mode="lines",
                    line=dict(color=CORAIL, width=1))
    fig.update_yaxes(title="°C")
    graphique(fig, 250)

# =====================================================================
with onglets[2]:
    st.html(style.intro("mix", "Mix et CO2",
                        "Nucléaire, vent, soleil, gaz… d'où vient chaque kilowattheure, et combien de CO2 il émet."))
    st.subheader("D'où vient l'électricité ? Production par filière, par mois")
    longue = mix.melt(id_vars="mois", value_vars=[f"{f}_gwh" for f in ORDRE_NATIONAL],
                      var_name="filiere", value_name="gwh")
    longue["filiere"] = longue["filiere"].str.replace("_gwh", "").map(NOMS)
    fig = px.area(longue, x="mois", y="gwh", color="filiere",
                  color_discrete_map={NOMS[f]: COULEURS[f] for f in ORDRE_NATIONAL},
                  category_orders={"filiere": [NOMS[f] for f in ORDRE_NATIONAL]},
                  labels={"gwh": "GWh", "mois": "", "filiere": ""})
    fig.update_traces(line_width=0.5)
    graphique(fig, 450)

    gauche, droite = st.columns(2)
    with gauche:
        st.subheader("Taux de CO2 moyen")
        fig = px.line(mix, x="mois", y="taux_co2", color_discrete_sequence=[FRAMBOISE],
                      labels={"taux_co2": "g de CO2 par kWh", "mois": ""})
        graphique(fig, 320)
    with droite:
        st.subheader("Part bas carbone de la production")
        fig = px.line(mix, x="mois", y="part_bas_carbone_pct", color_discrete_sequence=[TURQUOISE],
                      labels={"part_bas_carbone_pct": "%", "mois": ""})
        graphique(fig, 320)
    st.caption("Le CO2 monte l'hiver, quand on allume les centrales à gaz pour passer les pics. "
               "2022 se voit nettement : beaucoup de réacteurs nucléaires à l'arrêt (corrosion).")
    voir_donnees(mix)

# =====================================================================
with onglets[3]:
    st.html(style.intro("regions", "Régions",
                        "Certaines régions produisent bien plus qu'elles ne consomment, d'autres dépendent de leurs voisines."))
    couverture = gold("couverture_regionale")
    annees = sorted(couverture.loc[couverture["nb_jours"] > 300, "annee"].unique())
    annee_r = st.select_slider("Année", annees, value=annees[-1])
    cr = couverture[couverture["annee"] == annee_r].sort_values("taux_couverture_pct")

    st.subheader("Quelles régions produisent plus qu'elles ne consomment ?")
    cr["bilan"] = cr["taux_couverture_pct"].ge(100).map({True: "Produit plus qu'elle ne consomme",
                                                         False: "Consomme plus qu'elle ne produit"})
    fig = px.bar(cr, x="taux_couverture_pct", y="libelle_region", orientation="h", color="bilan",
                 color_discrete_map={"Produit plus qu'elle ne consomme": FRAMBOISE,
                                     "Consomme plus qu'elle ne produit": TURQUOISE},
                 labels={"taux_couverture_pct": "Production / consommation (%)", "libelle_region": "",
                         "bilan": ""})
    fig.add_vline(x=100, line_dash="dot", line_color=GRIS)
    fig.update_layout(hovermode="closest")
    graphique(fig, 450)
    st.caption("Les régions avec beaucoup de réacteurs (Centre-Val de Loire, Grand Est, Auvergne-Rhône-Alpes) "
               "alimentent l'Île-de-France, qui produit très peu.")

    st.subheader("Production par filière")
    longue = cr.melt(id_vars="libelle_region", value_vars=[f"{f}_gwh" for f in ORDRE_REGIONAL],
                     var_name="filiere", value_name="gwh")
    longue["filiere"] = longue["filiere"].str.replace("_gwh", "").map(NOMS)
    fig = px.bar(longue, x="gwh", y="libelle_region", color="filiere", orientation="h",
                 color_discrete_map={NOMS[f]: COULEURS[f] for f in ORDRE_REGIONAL},
                 category_orders={"filiere": [NOMS[f] for f in ORDRE_REGIONAL],
                                  "libelle_region": list(cr["libelle_region"])},
                 labels={"gwh": "GWh", "libelle_region": "", "filiere": ""})
    fig.update_layout(hovermode="closest")
    graphique(fig, 480)
    voir_donnees(cr)

# =====================================================================
with onglets[4]:
    st.html(style.intro("habitudes", "Habitudes et prévisions",
                        "Le rythme d'une journée, la justesse des prévisions de RTE, et le vent qui fait tourner les éoliennes."))
    st.subheader("À quelle heure consomme-t-on ?")
    profil = gold("profil_horaire")
    saison = st.radio("Saison", ["hiver", "printemps", "été", "automne"], horizontal=True)
    p = profil[profil["saison"] == saison].sort_values("heure")
    fig = px.line(p, x="heure", y="conso_moy_mw", color="type_jour",
                  color_discrete_map={"semaine": FRAMBOISE, "week-end": TURQUOISE},
                  labels={"heure": "Heure (Paris)", "conso_moy_mw": "Consommation moyenne (MW)", "type_jour": ""})
    fig.update_xaxes(dtick=2)
    graphique(fig)
    st.caption("En semaine, la consommation monte le matin, reste haute jusqu'en milieu de journée, puis "
               "atteint son pic vers 19 h. La petite remontée vers 23 h vient des chauffe-eau, "
               "déclenchés au début des heures creuses.")

    st.subheader("RTE prévoit-il bien la consommation ?")
    erreur = gold("erreur_prevision").sort_values("mois")
    longue = erreur.melt(id_vars="mois", value_vars=["erreur_j1_pct", "erreur_j_pct"],
                         var_name="prevision", value_name="erreur")
    longue["prevision"] = longue["prevision"].map({"erreur_j1_pct": "Prévision de la veille (J-1)",
                                                   "erreur_j_pct": "Prévision du jour même (J)"})
    fig = px.line(longue, x="mois", y="erreur", color="prevision", color_discrete_sequence=[TURQUOISE, FRAMBOISE],
                  labels={"erreur": "Erreur moyenne (%)", "mois": "", "prevision": ""})
    graphique(fig, 320)
    voir_donnees(erreur)

    st.subheader("L'éolien suit-il le vent mesuré ?")
    eolien = gold("eolien_vent")
    regions_eol = sorted(eolien["libelle_region"].unique())
    choix_eol = st.multiselect("Régions (3 au plus)", regions_eol, max_selections=3, key="eol",
                               default=[r for r in ["Hauts-de-France", "Grand Est", "Occitanie"] if r in regions_eol])
    e = eolien[eolien["libelle_region"].isin(choix_eol)].sort_values("vent_arrondi")
    fig = px.line(e, x="vent_arrondi", y="eolien_moy_mw", color="libelle_region", markers=True,
                  color_discrete_sequence=SERIES, category_orders={"libelle_region": choix_eol},
                  labels={"vent_arrondi": "Vent moyen mesuré à la station (m/s)",
                          "eolien_moy_mw": "Production éolienne moyenne (MW)", "libelle_region": ""})
    graphique(fig, 350)
    st.caption("La production éolienne suit bien le vent mesuré, même avec une seule station par région.")

# =====================================================================
with onglets[5]:
    st.html(style.intro("echanges", "Échanges et Ecowatt",
                        "L'électricité traverse les frontières tous les jours. Et quand le réseau est tendu, Ecowatt sonne l'alerte."))
    st.subheader("Échanges commerciaux avec les voisins")
    echanges = gold("echanges_mensuels").sort_values("mois")
    echanges = echanges[echanges["nb_jours"] >= 28]
    pays = {"angleterre": "Royaume-Uni", "espagne": "Espagne", "italie": "Italie", "suisse": "Suisse",
            "allemagne_belgique": "Allemagne et Belgique"}
    longue = echanges.melt(id_vars="mois", value_vars=list(pays), var_name="pays", value_name="gwh")
    longue["pays"] = longue["pays"].map(pays)
    fig = px.bar(longue, x="mois", y="gwh", color="pays",
                 color_discrete_sequence=["#b0305c", "#2a9d8f", "#f47b52", "#3b6fb6", "#d9a21b"],
                 labels={"gwh": "GWh (positif = la France vend)", "mois": "", "pays": ""})
    fig.update_layout(barmode="relative", bargap=0.1)
    graphique(fig, 420)
    st.caption("La France est presque toujours exportatrice, sauf en 2022 (parc nucléaire réduit).")
    voir_donnees(echanges)

    st.subheader("Jours d'alerte Ecowatt")
    eco = gold("ecowatt_jours")
    niveaux = {1: "Vert", 2: "Orange", 3: "Rouge"}
    eco["signal"] = eco["niveau"].map(niveaux)
    eco["jour"] = eco["jour"].dt.date
    alertes = eco[eco["niveau"] >= 2].sort_values("jour")
    st.html(style.cartes([
        ("calendrier", "Jours suivis", f"{len(eco)}", None),
        ("alerte", "Jours orange", f"{int((eco['niveau'] == 2).sum())}", "consommation à surveiller"),
        ("alerte", "Jours rouges", f"{int((eco['niveau'] == 3).sum())}", "risque de coupure"),
    ]))
    if len(alertes):
        st.dataframe(alertes[["jour", "signal", "conso_moy_mw", "pic_mw", "temperature", "taux_co2"]]
                     .rename(columns={"conso_moy_mw": "conso moyenne (MW)", "pic_mw": "pic (MW)",
                                      "temperature": "température (°C)", "taux_co2": "CO2 (g/kWh)"}),
                     use_container_width=True, hide_index=True)
        moyenne = (eco.groupby("signal")[["conso_moy_mw", "temperature"]].mean().round(1)
                   .rename(columns={"conso_moy_mw": "conso moyenne (MW)", "temperature": "température (°C)"}))
        st.write("Moyennes selon le signal :")
        st.dataframe(moyenne, use_container_width=True)
    else:
        st.info("Aucun jour orange ou rouge dans les données Ecowatt.")

# =====================================================================
with onglets[6]:
    st.html(style.intro("direct", "En direct",
                        "API éCO2mix → Kafka → Spark Streaming → HDFS. Mis à jour toutes les minutes ; "
                        "RTE publie une mesure tous les quarts d'heure."))

    @st.fragment(run_every=60)
    def temps_reel():
        nat = donnees.temps_reel("national")
        if nat.empty:
            st.info("Pas encore de données temps réel. Vérifiez que les services « producteur » et "
                    "« streaming » tournent : `docker compose logs -f producteur streaming`.")
            return
        nat = (nat.sort_values("recu_a").drop_duplicates("date_heure", keep="last")
                  .sort_values("date_heure"))
        nat = nat[nat["date_heure"] >= nat["date_heure"].max() - pd.Timedelta(hours=48)]
        dernier = nat.iloc[-1]
        heure = pd.Timestamp(dernier["date_heure"]).tz_localize("UTC").tz_convert("Europe/Paris")

        st.html(f'<span class="direct"><i class="clignote"></i>Dernière mesure : {heure:%d/%m à %H:%M}</span>')
        st.html(style.cartes([
            ("eclair", "Consommation", f"{dernier['consommation']:,.0f} MW".replace(",", " "),
             f"{dernier['ecart_prevision_pct']:+.1f} % par rapport à la prévision"),
            ("nuage", "Taux de CO2", f"{dernier['taux_co2']:.0f} g/kWh", None),
            ("feuille", "Part bas carbone", f"{dernier['part_bas_carbone_pct']:.1f} %", None),
            ("signal", "Mesures reçues (48 h)", f"{len(nat)}", None),
        ]))

        for _, ligne in nat.tail(4).iterrows():          # alertes de la dernière heure
            quand = pd.Timestamp(ligne["date_heure"]).tz_localize("UTC").tz_convert("Europe/Paris")
            if ligne["alerte_prevision"]:
                st.html(style.alerte(f"{quand:%d/%m %H:%M} : consommation à {ligne['ecart_prevision_pct']:+.1f} % "
                                     "de la prévision RTE"))
            if ligne["alerte_co2"]:
                st.html(style.alerte(f"{quand:%d/%m %H:%M} : électricité carbonée ({ligne['taux_co2']:.0f} g/kWh)"))

        paris = nat.assign(date_heure=pd.to_datetime(nat["date_heure"]).dt.tz_localize("UTC")
                           .dt.tz_convert("Europe/Paris"))
        fig = go.Figure()
        fig.add_scatter(x=paris["date_heure"], y=paris["prevision_j"], name="Prévision RTE (J)",
                        mode="lines", line=dict(color=GRIS, dash="dot"))
        fig.add_scatter(x=paris["date_heure"], y=paris["consommation"], name="Consommation mesurée",
                        mode="lines", line=dict(color=FRAMBOISE))
        fig.update_yaxes(title="MW")
        graphique(fig, 350)

        gauche, droite = st.columns(2)
        with gauche:
            st.write("**Production en ce moment**")
            filieres = [f for f in ORDRE_NATIONAL if f in nat.columns]
            maintenant = pd.DataFrame({"filiere": [NOMS[f] for f in filieres],
                                       "mw": [dernier[f] for f in filieres]})
            fig = px.bar(maintenant, x="mw", y="filiere", orientation="h", color="filiere",
                         color_discrete_map={NOMS[f]: COULEURS[f] for f in filieres},
                         labels={"mw": "MW", "filiere": ""})
            fig.update_layout(showlegend=False, hovermode="closest")
            graphique(fig, 320)
        with droite:
            st.write("**Régions : dernière mesure**")
            reg = donnees.temps_reel("regional")
            if not reg.empty:
                reg = reg.sort_values("date_heure").drop_duplicates("code_insee_region", keep="last")
                reg["date_heure"] = (pd.to_datetime(reg["date_heure"]).dt.tz_localize("UTC")
                                     .dt.tz_convert("Europe/Paris").dt.strftime("%d/%m %H:%M"))
                st.dataframe(reg[["libelle_region", "date_heure", "consommation", "production",
                                  "taux_couverture_pct"]]
                             .rename(columns={"libelle_region": "région", "date_heure": "heure",
                                              "consommation": "conso (MW)", "production": "production (MW)",
                                              "taux_couverture_pct": "couverture (%)"})
                             .sort_values("conso (MW)", ascending=False),
                             use_container_width=True, hide_index=True)

        horaire = donnees.temps_reel("regional_horaire")
        if not horaire.empty:
            st.write("**Moyenne horaire par région** (fenêtres d'1 h calculées par Spark Streaming)")
            region = st.selectbox("Région", sorted(horaire["libelle_region"].unique()), key="region_tr")
            h = horaire[horaire["libelle_region"] == region].sort_values("heure")
            fig = go.Figure()
            fig.add_bar(x=h["heure"], y=h["conso_moy_mw"], name="Consommation", marker_color=FRAMBOISE)
            fig.add_bar(x=h["heure"], y=h["production_moy_mw"], name="Production", marker_color=TURQUOISE)
            fig.update_yaxes(title="MW")
            graphique(fig, 300)

    temps_reel()

st.html(style.pied())
