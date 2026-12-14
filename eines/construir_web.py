"""Construeix els JSON petits que llegeix la web a partir de les dades netes.

Entrada:  dades/net/despeses.csv, dades/net/verificacio.json, dades/originals/manifest.json,
          config/cistelles/*.json, config/equivalencies.csv, config/poblacio.csv, config/ipc.csv
Sortida:  dades/web/resum.json, dades/web/elements.json, dades/web/partides.json

Regles:
- Els imports es desen en cèntims enters, tal com surten de la taula neta.
- Un any que la verificació marca com a no publicable surt com a null (no s'estima res).
- Població i IPC només es fan servir si hi ha la xifra oficial al fitxer de config.

Ús:  python eines/construir_web.py
"""

from __future__ import annotations

import csv
import json
import sys
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ARREL = Path(__file__).resolve().parent.parent
NET = ARREL / "dades" / "net"
ORIGINALS = ARREL / "dades" / "originals"
CONFIG = ARREL / "config"
SORTIDA = ARREL / "dades" / "web"

PRIMER_ANY = 2016
DARRER_ANY = 2026
ANYS = list(range(PRIMER_ANY, DARRER_ANY + 1))
NIVELLS = ["area", "politica", "grup", "programa", "subprograma"]
TIPUS = {"ini": "credit_inicial", "exe": "obligat"}


def llegeix_json(path: Path, defecte):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else defecte


def llegeix_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f) if not (r.get(next(iter(r)), "") or "").startswith("#")]


def desa(nom: str, dades) -> None:
    SORTIDA.mkdir(parents=True, exist_ok=True)
    text = json.dumps(dades, ensure_ascii=False, separators=(",", ":"))
    (SORTIDA / nom).write_text(text, encoding="utf-8")
    print(f"{nom}: {len(text) / 1024:.0f} kB")


def publicable(verif: dict) -> dict[str, dict[int, bool]]:
    """Per a cada tipus i any, si la verificació permet publicar-lo."""
    res = {"ini": {}, "exe": {}}
    for any_, d in verif.get("anys", {}).items():
        res["ini"][int(any_)] = bool(d.get("inicial", {}).get("publicable", False))
        res["exe"][int(any_)] = bool(d.get("executat", {}).get("publicable", False))
    return res


def sense_accents(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def bon_nom(noms_per_any: dict[int, str]) -> str:
    """Nom del darrer any, escrit de la millor manera que hagi aparegut (amb accents i sense majúscules)."""
    anys = sorted(noms_per_any, reverse=True)
    base = sense_accents(noms_per_any[anys[0]])
    variants = [noms_per_any[a] for a in anys if sense_accents(noms_per_any[a]) == base]
    nom = max(variants, key=lambda t: (sum(not c.isascii() for c in t), not t.isupper()))
    return nom.capitalize() if nom.isupper() else nom


def serie_buida():
    return [None] * len(ANYS)


def main() -> int:
    verif = llegeix_json(NET / "verificacio.json", {})
    manifest = llegeix_json(ORIGINALS / "manifest.json", {"fitxers": {}})
    pub = publicable(verif)

    # Fitxers originals: índex curt per no repetir rutes a cada xifra.
    fitxers, idx_fitxer = [], {}
    for clau, f in manifest.get("fitxers", {}).items():
        for v in f.get("versions", []):
            idx_fitxer[v["fitxer"]] = len(fitxers)
            fitxers.append({
                "nom": f.get("nom"), "dataset": f.get("dataset"), "any": f.get("any"),
                "url": f.get("url"), "ruta": v["fitxer"], "sha256": v["sha256"],
                "bytes": v.get("bytes"), "baixat": v.get("baixat"),
                "modificat_origen": v.get("modificat_origen"),
            })

    noms = {}                                   # (nivell, codi) -> (any, text)
    elem = defaultdict(lambda: {"ini": defaultdict(int), "exe": defaultdict(int)})
    files = defaultdict(lambda: defaultdict(list))   # subprograma -> any -> [files]
    fitxer_any = {}
    part = {}
    total = {"ini": defaultdict(int), "exe": defaultdict(int)}
    linies = defaultdict(lambda: defaultdict(int))   # codi -> any -> nombre de línies
    economica = defaultdict(dict)                   # codi econòmic -> any -> text
    descartades = []    # files amb codis no vàlids: compten al total però no es classifiquen

    with open(NET / "despeses.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            a = int(r["any"])
            if a not in ANYS:
                continue
            fitxer_any[a] = idx_fitxer.get(r["font_fitxer"])
            for t, col in TIPUS.items():
                total[t][a] += int(r[col])
            # Alguns anys perden el zero inicial dels codis del deute (politica "1" en lloc de "01").
            for n, nv in enumerate(NIVELLS, start=1):
                if r[nv].isdigit():
                    r[nv] = r[nv].zfill(n)
            if not (all(r[c].isdigit() for c in NIVELLS + ["subconcepte", "organic"])
                    and all(len(r[nv]) == n for n, nv in enumerate(NIVELLS, start=1))):
                descartades.append({"any": a, "fitxer": r["font_fitxer"], "fila": int(r["font_fila"])})
                continue
            for nv in ("capitol", "article", "concepte"):
                if r[nv].isdigit():
                    economica[r[nv]][a] = r[nv + "_text"].strip()
            for nv in NIVELLS:
                codi = r[nv]
                noms.setdefault(codi, (nv, {}))[1][a] = r[nv + "_text"].strip()
                for t, col in TIPUS.items():
                    elem[codi][t][a] += int(r[col])
                linies[codi][a] += 1
            files[r["subprograma"]][a].append(int(r["font_fila"]))
            clau = f'{r["subprograma"]}.{r["subconcepte"]}.{r["organic"]}'
            p = part.get(clau)
            if p is None:
                p = part[clau] = {"sc": {}, "og": {}, "ini": serie_buida(), "exe": serie_buida(), "r": serie_buida()}
            p["sc"][a] = r["subconcepte_text"].strip()
            p["og"][a] = r["organic_text"].strip()
            i = ANYS.index(a)
            for t, col in TIPUS.items():
                p[t][i] = (p[t][i] or 0) + int(r[col])
            p["r"][i] = int(r["font_fila"])

    def serie(valors: dict, t: str):
        s = serie_buida()
        for a, v in valors.items():
            if pub[t].get(a, False):
                s[ANYS.index(a)] = v
        return s

    # Elements de la classificació per programes (àrea → subprograma).
    elements = {}
    for codi, d in elem.items():
        nv, per_any = noms[codi]
        nom = bon_nom(per_any)
        e = {"n": nom, "nv": NIVELLS.index(nv) + 1, "ini": serie(d["ini"], "ini"), "exe": serie(d["exe"], "exe"),
             "l": [linies[codi].get(a, 0) for a in ANYS]}
        if nv == "subprograma":
            e["f"] = [sorted(files[codi].get(a, [])) for a in ANYS]
        elements[codi] = e
    for codi in elements:                      # el pare és el codi un dígit més curt que existeix
        pare = codi[:-1]
        while pare and pare not in elements:
            pare = pare[:-1]
        if pare:
            elements[codi]["p"] = pare

    # Partides (subprograma × subconcepte × orgànic).
    for p in part.values():
        p["n"] = bon_nom(p.pop("sc"))
        p["o"] = bon_nom(p.pop("og"))
    claus = sorted(part)
    organs = sorted({p["o"] for p in part.values()})
    idx_organ = {o: i for i, o in enumerate(organs)}
    # n: nom del subconcepte; o: índex a "on" (nom de l'òrgan gestor).
    partides = {"k": claus, "n": [], "o": [], "on": organs, "ini": [], "exe": [], "r": []}
    for k in claus:
        p = part[k]
        partides["n"].append(p["n"])
        partides["o"].append(idx_organ[p["o"]])
        for t in ("ini", "exe"):
            partides[t].append([v if (v is not None and pub[t].get(ANYS[i], False)) else None
                                for i, v in enumerate(p[t])])
        partides["r"].append(p["r"])

    # Cistelles de referència: una partida hi entra l'any que compleix alguna regla.
    def compleix(regla: dict, clau: str, any_: int) -> bool:
        sub, subc, org = clau.split(".")
        return ((regla.get("subprograma") in (None, sub)) and (regla.get("subconcepte") in (None, subc))
                and (regla.get("organic") in (None, org)) and (not regla.get("anys") or any_ in regla["anys"]))

    cistelles = []
    for path in sorted((CONFIG / "cistelles").glob("*.json")):
        c = llegeix_json(path, {})
        c["fitxer"] = f"config/cistelles/{path.name}"
        tot = {"ini": serie_buida(), "exe": serie_buida()}
        linies = []
        for k in claus:
            p = part[k]
            sel = {"ini": serie_buida(), "exe": serie_buida()}
            regles = set()
            for i, a in enumerate(ANYS):
                for j, regla in enumerate(c.get("inclou", [])):
                    if p["r"][i] is not None and compleix(regla, k, a):
                        regles.add(j)
                        for t in ("ini", "exe"):
                            if pub[t].get(a, False):
                                sel[t][i] = p[t][i]
                                tot[t][i] = (tot[t][i] or 0) + p[t][i]
                        break
            if regles:
                linies.append({"k": k, "n": f'{p["n"]} · {p["o"]}', "regles": sorted(regles), **sel, "r": p["r"]})
        for t in ("ini", "exe"):                # un any publicable sense cap línia val 0, no null
            tot[t] = [(0 if v is None and pub[t].get(a, False) and (a in fitxer_any) else v)
                      for a, v in zip(ANYS, tot[t])]
        c.update(tot)
        c["linies"] = linies
        cistelles.append(c)

    # Població i IPC: només xifres oficials del fitxer de config.
    pobl = {int(r["any"]): int(r["habitants"]) for r in llegeix_csv(CONFIG / "poblacio.csv") if r.get("habitants")}
    ipc = {int(r["any"]): float(r["index"]) for r in llegeix_csv(CONFIG / "ipc.csv") if r.get("index")}

    quadratura = []
    for any_, d in sorted(verif.get("anys", {}).items()):
        e = d.get("executat", {})
        quadratura.append({"any": int(any_), "dades": e.get("total_dades_meur"), "oficial": e.get("total_oficial_meur"),
                           "quadra": e.get("quadra"), "publicable": e.get("publicable"), "motiu": e.get("motiu")})

    resum = {
        "generat": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "anys": ANYS,
        "total": {"ini": serie(total["ini"], "ini"), "exe": serie(total["exe"], "exe")},
        "fitxer_any": [fitxer_any.get(a) for a in ANYS],
        "motius": {t: {str(a): verif["anys"][str(a)][k].get("motiu")
                       for a in ANYS if str(a) in verif.get("anys", {}) and not pub[t].get(a, False)}
                   for t, k in (("ini", "inicial"), ("exe", "executat"))},
        "poblacio": [pobl.get(a) for a in ANYS],
        "ipc": [ipc.get(a) for a in ANYS],
        "poblacio_fonts": llegeix_csv(CONFIG / "poblacio.csv"),
        "ipc_fonts": llegeix_csv(CONFIG / "ipc.csv"),
        "fitxers": fitxers,
        "font_executat": verif.get("font_executat"),
        "economica": {c: bon_nom(v) for c, v in sorted(economica.items())},
        "quadratura": quadratura,
        "sense_classificar": descartades,
        "cistelles": cistelles,
        "equivalencies": llegeix_csv(CONFIG / "equivalencies.csv"),
    }
    if descartades:
        print(f"Avís: {len(descartades)} files amb codis no vàlids, no classificades per programa.")
    desa("resum.json", resum)
    desa("elements.json", elements)
    desa("partides.json", partides)
    return 0


if __name__ == "__main__":
    sys.exit(main())
