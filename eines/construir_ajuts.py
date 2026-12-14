"""Classifica les subvencions per temes i construeix el JSON de la pàgina Ajuts.

Entrada:  dades/ajuts/subvencions.csv, dades/ajuts/manifest.json, config/temes/*.json
Sortida:  dades/web/ajuts.json

Regles:
- L'import d'un ajut és l'atorgat menys el reintegrat, en cèntims.
- L'any és el de la data d'atorgament.
- Només es comparen els anys amb dades completes (com a mínim MIN_AJUTS ajuts); la resta
  es compta a part i es diu a la pàgina.
- Un ajut entra a un tema si el seu objecte encaixa amb algun patró d'alguna categoria i
  amb cap patró d'excloure (vegeu config/temes/*.json). Cap import s'estima ni es reparteix.

Ús:  python eines/construir_ajuts.py
"""

from __future__ import annotations

import csv
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ARREL = Path(__file__).resolve().parent.parent
ENTRADA = ARREL / "dades" / "ajuts"
TEMES = ARREL / "config" / "temes"
SORTIDA = ARREL / "dades" / "web" / "ajuts.json"
MIN_AJUTS = 1000


def normalitza(text: str) -> str:
    text = unicodedata.normalize("NFKD", (text or "").lower().replace("l·l", "ll").replace("l.l", "ll"))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).replace("’", "'").split())


class Tema:
    def __init__(self, id_: str, cfg: dict):
        self.id, self.cfg = id_, cfg
        self.categories = [(c["id"], [re.compile(p) for p in c["patrons"]]) for c in cfg["categories"]]
        self.excloure = [re.compile(p) for p in cfg.get("excloure", [])]
        self.excloure_codis = set(cfg.get("excloure_codis", []))
        self.categoria_codis = cfg.get("categoria_codis", {})
        ids = [c for c, _ in self.categories]
        for codi, cat in self.categoria_codis.items():
            if cat not in ids:
                raise SystemExit(f"{id_}: el codi {codi} apunta a una categoria que no existeix ({cat}).")

    def classifica(self, codi: str, objecte_norm: str) -> int | None:
        """Índex de la categoria, o None si l'ajut no és d'aquest tema."""
        if codi in self.categoria_codis:
            return [c for c, _ in self.categories].index(self.categoria_codis[codi])
        if codi in self.excloure_codis or any(p.search(objecte_norm) for p in self.excloure):
            return None
        for i, (_, patrons) in enumerate(self.categories):
            if any(p.search(objecte_norm) for p in patrons):
                return i
        return None


def carrega_temes() -> list[Tema]:
    return [Tema(p.stem, json.loads(p.read_text(encoding="utf-8"))) for p in sorted(TEMES.glob("*.json"))]


def main() -> int:
    fitxer = ENTRADA / "subvencions.csv"
    if not fitxer.exists():
        print("No hi ha dades/ajuts/subvencions.csv: executa abans eines/descarregar_ajuts.py")
        return 0
    manifest = json.loads((ENTRADA / "manifest.json").read_text(encoding="utf-8"))
    temes = carrega_temes()

    with open(fitxer, encoding="utf-8", newline="") as f:
        files = list(csv.DictReader(f))
    per_any = Counter(r["any"] for r in files)
    anys = sorted(int(a) for a, n in per_any.items() if a.isdigit() and n >= MIN_AJUTS)
    fora = sum(n for a, n in per_any.items() if not (a.isdigit() and int(a) in anys))

    total = defaultdict(int)
    nombre = defaultdict(int)
    ajuts = []
    for num, r in enumerate(files, start=2):  # fila 1 = capçalera
        if not (r["any"].isdigit() and int(r["any"]) in anys):
            continue
        any_ = int(r["any"])
        imp = int(r["import_atorgat"]) - int(r["import_reintegrat"])
        total[any_] += imp
        nombre[any_] += 1
        obj = normalitza(r["objecte"])
        for t, tema in enumerate(temes):
            cat = tema.classifica(r["codi"], obj)
            if cat is not None:
                ajuts.append([any_, r["codi"], r["objecte"], r["beneficiari"], r["organ_gestor"],
                              r["tipologia"], imp, t, cat, num])

    ajuts.sort(key=lambda a: (a[7], a[0], -a[6]))
    dades = {
        "font": {k: manifest.get(k) for k in ("conjunt", "url", "recurs", "recurs_nom", "recurs_modificat",
                                              "metode", "registres", "baixat", "fitxer", "sha256", "privacitat")},
        "anys": anys,
        "fora_de_rang": fora,
        "total": [total[a] for a in anys],
        "nombre": [nombre[a] for a in anys],
        "temes": [{"id": t.id, "nom": t.cfg["nom"], "descripcio": t.cfg.get("descripcio", ""),
                   "fitxer": f"config/temes/{t.id}.json",
                   "categories": [{"id": c["id"], "nom": c["nom"]} for c in t.cfg["categories"]]} for t in temes],
        "camps": ["any", "codi", "objecte", "beneficiari", "gestor", "tipologia", "import", "tema", "categoria", "fila"],
        "ajuts": ajuts,
    }
    SORTIDA.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(dades, ensure_ascii=False, separators=(",", ":"))
    SORTIDA.write_text(text, encoding="utf-8")
    print(f"ajuts.json: {len(text) / 1024:.0f} kB, {len(ajuts)} ajuts classificats, anys {anys}")
    for t, tema in enumerate(temes):
        n = Counter(a[8] for a in ajuts if a[7] == t)
        print(f"  {tema.id}: " + ", ".join(f"{c}={n[i]}" for i, (c, _) in enumerate(tema.categories)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
