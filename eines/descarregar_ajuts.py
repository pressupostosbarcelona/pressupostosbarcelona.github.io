"""Baixa les subvencions atorgades per l'Ajuntament de Barcelona des de l'API d'Open Data BCN.

Font:    Open Data BCN, conjunt "subvencions-atorgades-ajuntament-i-instituts"
         (https://opendata-ajuntament.barcelona.cat/data/ca/dataset/subvencions-atorgades-ajuntament-i-instituts)
Sortida: dades/ajuts/subvencions.csv i dades/ajuts/manifest.json

Es fa servir l'API de consulta (datastore_search) perquè la descàrrega directa del fitxer
respon 403 des de GitHub Actions. Les dades són les mateixes registre a registre.

Privacitat: el NIF no es desa. Si el beneficiari és una persona física (NIF de persona,
o sense NIF i sense forma jurídica al nom), el nom se substitueix per "Persona física".

Ús:  python eines/descarregar_ajuts.py
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ARREL = Path(__file__).resolve().parent.parent
SORTIDA = ARREL / "dades" / "ajuts"
API = "https://opendata-ajuntament.barcelona.cat/data/api/3/action"
CONJUNT = "subvencions-atorgades-ajuntament-i-instituts"
PAGINA = 5000

CAMPS = ["id", "codi", "any", "data_atorgament", "objecte", "beneficiari", "persona_fisica",
         "organ_gestor", "tipologia", "entitat", "import_atorgat", "import_reintegrat"]

# Lletres inicials dels NIF de persones jurídiques i entitats (la resta són persones).
LLETRES_ENTITAT = set("ABCDEFGHJNPQRSUVW")
FORMA_JURIDICA = re.compile(
    r"\b(s\.?l\.?u?|s\.?a\.?|sccl|scp|sl|slu|coop\w*|associaci\w*|asociaci\w*|fundaci\w*|federaci\w*|"
    r"club|consorci\w*|institut\w*|universitat|ajuntament|col·lectiu|centre|ateneu|esbart|agrupaci\w*|"
    r"afa|ampa|fundacion|gremi|cambra|uni[oó]|plataforma|xarxa|coordinadora|comunitat|parr[oò]quia|"
    r"entitat|aeie|ae|ong|orfe[oó]|casal|teatre|escola|companyia|obra|cooperativa)\b", re.I)


def api(accio: str, **params) -> dict:
    url = f"{API}/{accio}?" + urllib.parse.urlencode(params)
    for intent in range(4):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                dades = json.load(r)
            if not dades.get("success"):
                raise RuntimeError(dades.get("error"))
            return dades["result"]
        except Exception as e:  # noqa: BLE001
            if intent == 3:
                raise
            print(f"  error ({e}); ho torno a provar", file=sys.stderr)
            time.sleep(5 * (intent + 1))
    raise RuntimeError("inabastable")


def import_cents(text) -> int:
    text = str(text or "").strip()
    if not text:
        return 0
    if "," in text:  # 1.234,56
        text = text.replace(".", "").replace(",", ".")
    return round(float(text) * 100)


def es_persona(nif: str, nom: str) -> bool:
    nif = (nif or "").strip().upper()
    if nif:
        return nif[0] not in LLETRES_ENTITAT
    return not FORMA_JURIDICA.search(nom or "")


def fila(r: dict) -> dict:
    data = (r.get("Data_Atorgament") or "")[:10]
    nom = " ".join((r.get("Beneficiari") or "").split())
    persona = es_persona(r.get("NIF_CIF") or "", nom)
    return {
        "id": r["_id"],
        "codi": (r.get("Codi_De_Subvencio") or "").strip(),
        "any": data[:4],
        "data_atorgament": data,
        "objecte": " ".join((r.get("Objecte") or "").split()),
        "beneficiari": "Persona física" if persona else nom,
        "persona_fisica": "1" if persona else "0",
        "organ_gestor": " ".join((r.get("Organ_Gestor") or "").split()),
        "tipologia": " ".join((r.get("Tipologia_De_Subvencio") or "").split()),
        "entitat": " ".join((r.get("Entitat_Municipal") or "").split()),
        "import_atorgat": import_cents(r.get("Import_Atorgat_Inicial")),
        "import_reintegrat": import_cents(r.get("Import_Reintegrat_Total")),
    }


def recurs_csv(paquet: dict) -> dict:
    """El recurs CSV que té les dades carregades a l'API."""
    recursos = [r for r in paquet["resources"] if r.get("datastore_active")]
    if not recursos:
        raise SystemExit("El conjunt no té cap recurs consultable per l'API.")
    return max(recursos, key=lambda r: r.get("last_modified") or r.get("created") or "")


def main() -> int:
    paquet = api("package_show", id=CONJUNT)
    recurs = recurs_csv(paquet)
    print(f"Recurs: {recurs['name']} ({recurs['id']})")
    files, desplac, total = [], 0, None
    while True:
        res = api("datastore_search", resource_id=recurs["id"], limit=PAGINA, offset=desplac, sort="_id asc")
        total = res.get("total", total)
        if not res["records"]:
            break
        files += [fila(r) for r in res["records"]]
        desplac += len(res["records"])
        print(f"  {desplac} / {total}")
        if desplac >= (total or 0):
            break
    if total is not None and len(files) != total:
        raise SystemExit(f"S'esperaven {total} registres i se n'han baixat {len(files)}.")

    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CAMPS, lineterminator="\n")
    w.writeheader()
    w.writerows(files)
    text = buf.getvalue()
    SORTIDA.mkdir(parents=True, exist_ok=True)
    desti = SORTIDA / "subvencions.csv"
    anterior = desti.read_text(encoding="utf-8") if desti.exists() else None
    if anterior == text:
        print("Sense canvis.")
        return 0
    desti.write_text(text, encoding="utf-8")
    manifest = {
        "conjunt": CONJUNT,
        "url": f"https://opendata-ajuntament.barcelona.cat/data/ca/dataset/{CONJUNT}",
        "recurs": recurs["id"],
        "recurs_nom": recurs.get("name"),
        "recurs_modificat": recurs.get("last_modified"),
        "metode": "API datastore_search, tots els registres ordenats per _id",
        "registres": len(files),
        "baixat": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fitxer": "dades/ajuts/subvencions.csv",
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "privacitat": "Sense NIF. Les persones físiques surten com a 'Persona física'.",
    }
    (SORTIDA / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(files)} registres desats a {desti.relative_to(ARREL)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
