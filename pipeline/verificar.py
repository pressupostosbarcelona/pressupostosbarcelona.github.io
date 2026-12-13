"""Comprova que les xifres normalitzades quadren amb els totals oficials.

1. Executat: la suma de la columna "Obligat" per any i capítol ha de coincidir amb el
   liquidat oficial del dataset OD04 "Evolució de les despeses per capítols"
   (milions d'€ amb 1 decimal, per tant tolerància de 0,05 M€ per capítol).
2. Coherència interna: crèdit inicial + modificacions = crèdit definitiu, per a cada any.
3. Pressupostat inicial: es compara amb config/totals_oficials.json quan hi ha una xifra
   oficial apuntada (amb la font i la pàgina). Si no n'hi ha, es diu "sense referència".

Un any que no quadra fa fallar el procés, tret que estigui a config/excepcions.json
amb el motiu. En aquest cas, aquella dada es marca com a NO publicable.

Sortida: dades/net/verificacio.json
Ús:  python -m pipeline.verificar
"""

from __future__ import annotations

import csv
import sys
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal

from pipeline.comu import ARREL, CONFIG, MANIFEST, NET, escriu_json, llegeix_json

TOLERANCIA_CAPITOL = Decimal("0.051")  # M€: OD04 arrodoneix a 0,1
TOLERANCIA_INTERNA = 100  # cèntims per any (1 €), per arrodoniments de l'origen


def m_eur(centims: int) -> Decimal:
    return (Decimal(centims) / Decimal(100_000_000)).quantize(Decimal("0.001"))


def llegeix_od04() -> tuple[dict, str]:
    manifest = llegeix_json(MANIFEST, {"fitxers": {}})
    entrades = [e for e in manifest["fitxers"].values()
                if e["dataset"] == "evolucio-despeses-per-capitols" and e["versions"]]
    if len(entrades) != 1:
        raise ValueError(f"S'esperava 1 fitxer OD04 i n'hi ha {len(entrades)}")
    rel = entrades[0]["versions"][-1]["fitxer"]
    oficial: dict[int, dict[str, Decimal]] = defaultdict(dict)
    with open(ARREL / rel, encoding="utf-8-sig", newline="") as f:
        for fila in csv.DictReader(f):
            imp = next(v for k, v in fila.items() if k.startswith("Imports"))
            oficial[int(fila["Any"])][fila["Codi_Capitol"].strip()] = Decimal(imp.strip() or "0")
    return oficial, rel


def main() -> int:
    excepcions = llegeix_json(CONFIG / "excepcions.json", {})
    totals_oficials = llegeix_json(CONFIG / "totals_oficials.json", {})

    obligat = defaultdict(lambda: defaultdict(int))
    inicial = defaultdict(int)
    modif = defaultdict(int)
    definitiu = defaultdict(int)
    with open(NET / "despeses.csv", encoding="utf-8", newline="") as f:
        for fila in csv.DictReader(f):
            a = int(fila["any"])
            obligat[a][fila["capitol"]] += int(fila["obligat"])
            inicial[a] += int(fila["credit_inicial"])
            modif[a] += int(fila["modificacions"])
            definitiu[a] += int(fila["credit_definitiu"])

    oficial, font_od04 = llegeix_od04()
    informe = {"generat": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
               "font_executat": font_od04, "anys": {}}
    errors, avisos = [], []

    for a in sorted(obligat):
        exc = excepcions.get(str(a), {})
        res = {"executat": {}, "inicial": {}, "coherencia": {}}

        # 1. Executat contra OD04
        capitols = []
        quadra = a in oficial
        for cap in sorted(set(obligat[a]) | set(oficial.get(a, {}))):
            nostre = m_eur(obligat[a].get(cap, 0))
            ref = oficial.get(a, {}).get(cap)
            ok = ref is not None and abs(nostre - ref) <= TOLERANCIA_CAPITOL
            quadra &= ok
            capitols.append({"capitol": cap, "dades_meur": str(nostre),
                             "oficial_meur": None if ref is None else str(ref), "quadra": ok})
        total_nostre = m_eur(sum(obligat[a].values()))
        total_ref = sum(oficial.get(a, {}).values(), Decimal(0))
        res["executat"] = {"quadra": quadra, "total_dades_meur": str(total_nostre),
                           "total_oficial_meur": str(total_ref), "capitols": capitols}
        if quadra:
            res["executat"]["publicable"] = True
            if "executat" in exc:
                avisos.append(f"{a}: l'executat ja quadra; es pot treure l'excepció de config/excepcions.json")
        elif "executat" in exc:
            res["executat"]["publicable"] = False
            res["executat"]["motiu"] = exc["executat"]
            avisos.append(f"{a}: executat NO publicat ({exc['executat']})")
        else:
            res["executat"]["publicable"] = False
            errors.append(f"{a}: l'executat no quadra amb OD04 ({total_nostre} vs {total_ref} M€)")

        # 2. Coherència interna
        dif = inicial[a] + modif[a] - definitiu[a]
        res["coherencia"] = {"inicial_mes_modificacions_menys_definitiu_eur": dif / 100,
                             "quadra": abs(dif) <= TOLERANCIA_INTERNA}
        if abs(dif) > TOLERANCIA_INTERNA:
            avisos.append(f"{a}: inicial + modificacions - definitiu = {dif / 100:.2f} €")

        # 3. Inicial contra el total oficial apuntat a mà (si n'hi ha)
        ref_ini = totals_oficials.get(str(a), {}).get("inicial_eur")
        if ref_ini is None:
            res["inicial"] = {"estat": "sense referència", "total_dades_meur": str(m_eur(inicial[a]))}
            res["inicial"]["publicable"] = True
        else:
            ok = abs(inicial[a] - round(Decimal(str(ref_ini)) * 100)) <= TOLERANCIA_INTERNA
            res["inicial"] = {"estat": "quadra" if ok else "no quadra",
                              "total_dades_meur": str(m_eur(inicial[a])),
                              "total_oficial_eur": ref_ini,
                              "font": totals_oficials[str(a)].get("font"),
                              "publicable": ok or "inicial" in exc}
            if not ok and "inicial" not in exc:
                errors.append(f"{a}: el crèdit inicial no quadra amb el total oficial")

        informe["anys"][str(a)] = res
        estat = "OK " if res["executat"]["publicable"] else "-- "
        print(f"{estat}{a}: obligat {total_nostre} M€ / oficial {total_ref} M€ · inicial {m_eur(inicial[a])} M€")

    escriu_json(NET / "verificacio.json", informe)
    for a in avisos:
        print("AVÍS:", a)
    for e in errors:
        print("ERROR:", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
