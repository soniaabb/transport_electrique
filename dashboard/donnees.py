# Lecture des résultats Spark (Parquet) stockés dans HDFS, pour le tableau de bord.
#
# Le tableau de bord ne lance pas Spark : il lit les petites tables « gold » déjà calculées.
# Il passe par WebHDFS (l'API HTTP de HDFS, port 9870) avec la bibliothèque « hdfs ».
# Pour tester sans HDFS, on peut mettre RACINE_LOCALE=/un/dossier (même arborescence que HDFS).
import io
import os
import time

import pandas as pd

WEBHDFS = os.environ.get("WEBHDFS", "http://namenode:9870")
RACINE_LOCALE = os.environ.get("RACINE_LOCALE")


class _Local:
    """Même interface que le client HDFS, mais sur un dossier local (pour les tests)."""
    def _p(self, chemin):
        return os.path.join(RACINE_LOCALE, chemin.lstrip("/"))

    def list(self, chemin, status=False):
        noms = sorted(os.listdir(self._p(chemin)))
        if not status:
            return noms
        return [(n, {"type": "DIRECTORY" if os.path.isdir(os.path.join(self._p(chemin), n)) else "FILE",
                     "modificationTime": os.path.getmtime(os.path.join(self._p(chemin), n)) * 1000})
                for n in noms]

    def lire(self, chemin):
        with open(self._p(chemin), "rb") as f:
            return f.read()


class _Hdfs:
    def __init__(self):
        from hdfs import InsecureClient
        self.client = InsecureClient(WEBHDFS, user="root")

    def list(self, chemin, status=False):
        return self.client.list(chemin, status=status)

    def lire(self, chemin):
        with self.client.read(chemin) as lecteur:
            return lecteur.read()


client = _Local() if RACINE_LOCALE else _Hdfs()


def _fichiers_parquet(dossier, depuis_ms=None):
    """Fichiers part-*.parquet d'un dossier écrit par Spark (sous-dossiers de partition compris)."""
    fichiers = []
    for nom, info in client.list(dossier, status=True):
        if nom.startswith(("_", ".")):
            continue                                  # _SUCCESS, _spark_metadata, fichiers cachés
        chemin = f"{dossier}/{nom}"
        if info["type"] == "DIRECTORY":
            fichiers += _fichiers_parquet(chemin, depuis_ms)
        elif nom.endswith(".parquet") and (depuis_ms is None or info["modificationTime"] >= depuis_ms):
            fichiers.append(chemin)
    return fichiers


def _lire_dossier(dossier, depuis_ms=None):
    tables = [pd.read_parquet(io.BytesIO(client.lire(f))) for f in _fichiers_parquet(dossier, depuis_ms)]
    tables = [t for t in tables if len(t)]
    return pd.concat(tables, ignore_index=True) if tables else pd.DataFrame()


def gold(nom):
    """Une table d'agrégats calculée par traitement/02_agregats.py."""
    return _lire_dossier(f"/gold/{nom}")


def temps_reel(nom, heures=48):
    """Résultats du job de streaming écrits ces dernières heures (fichiers récents seulement)."""
    try:
        depuis = (time.time() - heures * 3600) * 1000
        return _lire_dossier(f"/streaming/{nom}", depuis)
    except Exception:                                 # dossier pas encore créé par le streaming
        return pd.DataFrame()
