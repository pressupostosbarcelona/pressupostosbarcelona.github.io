"""Funcions i rutes compartides pel pipeline."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

ARREL = Path(__file__).resolve().parent.parent
DADES = ARREL / "dades"
ORIGINALS = DADES / "originals"
NET = DADES / "net"
CONFIG = ARREL / "config"
MANIFEST = ORIGINALS / "manifest.json"

PRIMER_ANY = 2016

CKAN = "https://opendata-ajuntament.barcelona.cat/data/api/3/action"

# Conjunts de dades d'Open Data BCN que fem servir.
DATASETS = {
    # Pressupost de despeses, una línia per aplicació pressupostària, un CSV per any.
    "pressupost-despeses": {"per_any": True},
    # Totals liquidats oficials per any i capítol (milions d'€, 1 decimal). Serveix per quadrar.
    "evolucio-despeses-per-capitols": {"per_any": False},
}

# Ordre de les 28 columnes del CSV de despeses (els noms canvien segons l'any, l'ordre no).
COLUMNES = [
    "capitol", "capitol_text",
    "article", "article_text",
    "concepte", "concepte_text",
    "subconcepte", "subconcepte_text",
    "organic", "organic_text",
    "area", "area_text",
    "politica", "politica_text",
    "grup", "grup_text",
    "programa", "programa_text",
    "subprograma", "subprograma_text",
    "credit_inicial", "modificacions", "credit_definitiu",
    "autoritzat", "disposat", "obligat", "pagat", "pendent_pagament",
]
IMPORTS = COLUMNES[20:]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 16), b""):
            h.update(bloc)
    return h.hexdigest()


def llegeix_json(path: Path, defecte):
    if not path.exists():
        return defecte
    return json.loads(path.read_text(encoding="utf-8"))


def escriu_json(path: Path, dades) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dades, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class ErrorNumero(ValueError):
    pass


def a_centims(text: str) -> int:
    """Converteix un import dels CSV a cèntims enters, sense arrodonir res en silenci.

    Formats que es troben als fitxers:
      "3.190.432,34"  (2016-2017)       -> separador de milers '.' i decimal ','
      "3064280,8"     (2018)            -> decimal ','
      "3107585.26"    (2019 en endavant) -> decimal '.'
      "35.000,00" i "-20374.66" barrejats dins la mateixa fila (2021-2022)
    Un valor com "35.000" (sense coma) és ambigu: es rebutja en lloc d'endevinar-lo.
    """
    s = (text or "").strip().replace(" ", "")
    if s == "":
        return 0
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif s.count(".") > 1:
        raise ErrorNumero(f"import ambigu: {text!r}")
    elif "." in s:
        enter, dec = s.lstrip("-").split(".")
        if len(dec) == 3 and len(enter) <= 3 and enter not in ("", "0"):
            raise ErrorNumero(f"import ambigu (milers o decimals?): {text!r}")
    try:
        valor = Decimal(s) * 100
    except InvalidOperation as e:
        raise ErrorNumero(f"import no numèric: {text!r}") from e
    if valor != valor.to_integral_value():
        raise ErrorNumero(f"import amb més de 2 decimals: {text!r}")
    return int(valor)
