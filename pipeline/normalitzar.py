"""Converteix els CSV originals de despeses (formats diferents segons l'any) en una sola taula.

Sortida: dades/net/despeses.csv
  - una fila per línia del fitxer original, sense agregar ni treure res
  - imports en cèntims enters
  - font_fitxer i font_fila: on és exactament aquesta xifra a l'original (fila 1 = capçalera)

Ús:  python -m pipeline.normalitzar
"""

from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

from pipeline.comu import ARREL, COLUMNES, IMPORTS, MANIFEST, NET, ErrorNumero, a_centims, llegeix_json

SORTIDA = NET / "despeses.csv"
CAMPS_SORTIDA = ["any"] + COLUMNES + ["font_fitxer", "font_fila"]


def descodifica(dades: bytes) -> str:
    try:
        return dades.decode("utf-8-sig")
    except UnicodeDecodeError:
        return dades.decode("cp1252")


def normalitza_codi(camp: str, valor: str) -> str:
    valor = valor.strip()
    if camp == "organic" and valor.isdigit():
        return valor.zfill(4)  # 705 i 0705 són el mateix òrgan
    return valor


def realinea(fila: list[str]) -> list[str] | None:
    """Recompon una fila on l'origen s'ha menjat textos buits i ha omplert el final amb comes.

    Passa en unes quantes files del 2016: p. ex. "313","3131" (grup sense text, seguit del codi
    de programa) i, al final, ",," de més perquè quadrin les 28 columnes. Els codis són
    numèrics i els textos no: on hi ha dos codis seguits, hi falta un text i es deixa buit.
    Retorna None si la fila no encaixa amb aquest patró (llavors és un error de veritat).
    """
    while fila and fila[-1].strip() == "":
        fila = fila[:-1]
    if len(fila) < len(IMPORTS):
        return None
    imports, prefix = fila[-len(IMPORTS):], fila[:-len(IMPORTS)]
    parelles, i = [], 0
    while i < len(prefix):
        codi = prefix[i].strip()
        if not codi.isdigit():
            return None
        seguent = prefix[i + 1].strip() if i + 1 < len(prefix) else ""
        if i + 1 < len(prefix) and not seguent.isdigit():
            parelles += [codi, prefix[i + 1]]
            i += 2
        else:
            parelles += [codi, ""]
            i += 1
    if len(parelles) != 20:
        return None
    return parelles + imports


def llegeix_fitxer(path: Path, any_: int, font: str):
    text = descodifica(path.read_bytes())
    lector = csv.reader(io.StringIO(text))
    capcalera = next(lector)
    if len(capcalera) != len(COLUMNES):
        raise ValueError(f"{font}: s'esperaven {len(COLUMNES)} columnes i n'hi ha {len(capcalera)}")
    for num, fila in enumerate(lector, start=2):
        if not any(c.strip() for c in fila):
            continue
        if len(fila) != len(COLUMNES):
            raise ValueError(f"{font} fila {num}: {len(fila)} columnes")
        if not fila[18].strip().isdigit():
            # El codi de subprograma no és un codi: fila desplaçada a l'origen.
            arreglada = realinea(fila)
            if arreglada is None:
                raise ValueError(f"{font} fila {num}: fila desplaçada que no es pot recompondre")
            print(f"  avís: {font} fila {num} recomposta (textos buits a l'origen)")
            fila = arreglada
        registre = {"any": any_, "font_fitxer": font, "font_fila": num}
        for camp, valor in zip(COLUMNES, fila):
            if camp in IMPORTS:
                try:
                    registre[camp] = a_centims(valor)
                except ErrorNumero as e:
                    raise ValueError(f"{font} fila {num}, {camp}: {e}") from e
            elif camp.endswith("_text"):
                registre[camp] = " ".join(valor.split())
            else:
                registre[camp] = normalitza_codi(camp, valor)
        yield registre


def fitxers_vigents() -> list[tuple[int, Path, str]]:
    manifest = llegeix_json(MANIFEST, {"fitxers": {}})
    vigents = []
    for entrada in manifest["fitxers"].values():
        if entrada["dataset"] != "pressupost-despeses" or not entrada["versions"]:
            continue
        rel = entrada["versions"][-1]["fitxer"]
        vigents.append((entrada["any"], ARREL / rel, rel))
    anys = [a for a, _, _ in vigents]
    duplicats = {a for a in anys if anys.count(a) > 1}
    if duplicats:
        raise ValueError(f"Hi ha més d'un fitxer per als anys {sorted(duplicats)}")
    return sorted(vigents)


def main() -> int:
    vigents = fitxers_vigents()
    if not vigents:
        print("No hi ha fitxers. Executa primer pipeline.descarregar.")
        return 1
    SORTIDA.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with open(SORTIDA, "w", encoding="utf-8", newline="") as f:
        escriptor = csv.DictWriter(f, fieldnames=CAMPS_SORTIDA, lineterminator="\n")
        escriptor.writeheader()
        for any_, path, rel in vigents:
            n = 0
            for registre in llegeix_fitxer(path, any_, rel):
                escriptor.writerow(registre)
                n += 1
            print(f"{any_}: {n} línies")
            total += n
    print(f"Total: {total} línies -> {SORTIDA.relative_to(ARREL)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
