"""Baixa els fitxers originals d'Open Data BCN i en desa el hash.

Cada fitxer es desa tal com arriba, amb el nom  <sha256 curt>_<nom original>.
Un fitxer ja desat no se sobreescriu mai: si l'Ajuntament el canvia, es desa la
versió nova al costat i el manifest en guarda l'historial.

Ús:  python -m pipeline.descarregar                 (baixa i desa els fitxers)
     python -m pipeline.descarregar --comprovar     (només mira si n'hi ha de nous o canviats)

Nota: el servidor de fitxers d'Open Data BCN respon 403 a les descàrregues des de GitHub
Actions (les metadades sí que es poden llegir). Per això els fitxers es baixen des de
l'ordinador del responsable i GitHub Actions només comprova si n'hi ha de nous.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from pipeline.comu import CKAN, DATASETS, MANIFEST, ORIGINALS, PRIMER_ANY, escriu_json, llegeix_json, sha256

def _usa_certificats_del_sistema() -> None:
    """Fa que Python verifiqui els certificats amb el magatzem del sistema operatiu.

    En ordinadors de feina amb inspecció SSL corporativa, el certificat de l'empresa
    només és al magatzem de Windows (o macOS) i Python no el veu: dona l'error
    CERTIFICATE_VERIFY_FAILED. El paquet 'truststore' ho resol sense desactivar
    la verificació. Si no està instal·lat (p. ex. a GitHub Actions), no cal.
    """
    try:
        import truststore
    except ImportError:
        return
    truststore.inject_into_ssl()


_usa_certificats_del_sistema()

AGENT = "pressupostosbarcelona-pipeline/1.0 (+https://pressupostosbarcelona.github.io)"


def obre(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    return urllib.request.urlopen(req, timeout=120)


def metadades(dataset: str) -> dict:
    with obre(f"{CKAN}/package_show?id={dataset}") as r:
        resposta = json.load(r)
    if not resposta.get("success"):
        raise RuntimeError(f"Open Data BCN no ha retornat el conjunt {dataset}")
    return resposta["result"]


def any_del_recurs(nom: str) -> int | None:
    m = re.match(r"\s*(\d{4})", nom)
    return int(m.group(1)) if m else None


def nom_segur(nom: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", nom).strip("-")


def baixa(url: str, desti_dir: Path) -> tuple[Path, str, int]:
    desti_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=desti_dir, delete=False) as tmp:
        with obre(url) as r:
            while bloc := r.read(1 << 16):
                tmp.write(bloc)
        tmp_path = Path(tmp.name)
    return tmp_path, sha256(tmp_path), tmp_path.stat().st_size


def pendents(manifest: dict) -> list[str]:
    """Llista els recursos d'Open Data que encara no tenim o que han canviat a l'origen."""
    pendents = []
    for dataset, opcions in DATASETS.items():
        for recurs in metadades(dataset)["resources"]:
            if (recurs.get("format") or "").upper() != "CSV":
                continue
            any_ = any_del_recurs(recurs["name"])
            if opcions["per_any"] and (any_ is None or any_ < PRIMER_ANY):
                continue
            entrada = manifest["fitxers"].get(f"{dataset}/{recurs['id']}")
            if not entrada or not entrada["versions"]:
                pendents.append(f"nou: {recurs['name']}")
            elif entrada.get("modificat_origen") != recurs.get("last_modified"):
                pendents.append(f"modificat a l'origen: {recurs['name']} ({recurs.get('last_modified')})")
    return pendents


def main() -> int:
    if "--comprovar" in sys.argv:
        llista = pendents(llegeix_json(MANIFEST, {"fitxers": {}}))
        print("\n".join(llista) if llista else "Tot al dia.")
        return 2 if llista else 0
    ara = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    manifest = llegeix_json(MANIFEST, {"fitxers": {}})
    canvis = []

    for dataset, opcions in DATASETS.items():
        meta = metadades(dataset)
        for recurs in meta["resources"]:
            if (recurs.get("format") or "").upper() != "CSV":
                continue
            any_ = any_del_recurs(recurs["name"])
            if opcions["per_any"] and (any_ is None or any_ < PRIMER_ANY):
                continue
            clau = f"{dataset}/{recurs['id']}"
            entrada = manifest["fitxers"].setdefault(clau, {
                "dataset": dataset,
                "recurs_id": recurs["id"],
                "any": any_ if opcions["per_any"] else None,
                "versions": [],
            })
            entrada["nom"] = recurs["name"]
            entrada["url"] = recurs["url"]
            entrada["pagina"] = f"https://opendata-ajuntament.barcelona.cat/data/ca/dataset/{dataset}"
            entrada["modificat_origen"] = recurs.get("last_modified")
            entrada["comprovat"] = ara

            desti_dir = ORIGINALS / dataset
            tmp, hash_, mida = baixa(recurs["url"], desti_dir)
            actual = entrada["versions"][-1] if entrada["versions"] else None
            if actual and actual["sha256"] == hash_:
                tmp.unlink()
                continue

            fitxer = desti_dir / f"{hash_[:12]}_{nom_segur(Path(recurs['url']).name)}"
            if fitxer.exists():
                tmp.unlink()
            else:
                tmp.replace(fitxer)
            entrada["versions"].append({
                "sha256": hash_,
                "bytes": mida,
                "fitxer": fitxer.relative_to(ORIGINALS.parent.parent).as_posix(),
                "baixat": ara,
                "modificat_origen": recurs.get("last_modified"),
            })
            canvis.append(f"{'nou' if actual is None else 'CANVIAT'}: {recurs['name']} ({hash_[:12]})")

    manifest["actualitzat"] = ara
    escriu_json(MANIFEST, manifest)
    print("\n".join(canvis) if canvis else "Cap fitxer nou ni canviat.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
