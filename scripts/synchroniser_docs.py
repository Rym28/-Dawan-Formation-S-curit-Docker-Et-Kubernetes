#!/usr/bin/env python3
"""Recopie les énoncés dans docs/ (miroir MkDocs), comme pour la formation DevOps.

  ateliers/NN-Nom/README.md  ->  docs/ateliers/nn-nom.md   (images/ -> docs/ateliers/images/)
  Lab-0N-Nom/README.md       ->  docs/labs/lab-0n-nom.md

Usage : python scripts/synchroniser_docs.py           # met à jour docs/
        python scripts/synchroniser_docs.py --check   # signale les miroirs périmés, sans rien écrire

Seuls les liens diffèrent : ../NN-Nom/README.md devient nn-nom.md (la page MkDocs).
Les énoncés se modifient dans ateliers/ et Lab-0N/, jamais dans docs/.
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SOURCES = [
    (RACINE / "ateliers", "[0-9][0-9]-*/README.md", RACINE / "docs" / "ateliers"),
    (RACINE, "Lab-0[0-9]-*/README.md", RACINE / "docs" / "labs"),
]


def page(dossier: str) -> str:
    """13-Chaine-Controle-Bitbucket-Pipelines -> 13-chaine-controle-bitbucket-pipelines.md"""
    return dossier.lower() + ".md"


def convertir(texte: str) -> str:
    # ](../NN-Nom/README.md#ancre) -> ](nn-nom.md#ancre)
    return re.sub(
        r"\]\(\.\./((?:\d\d|Lab-\d\d)-[^/)]+)/README\.md(#[^)]*)?\)",
        lambda m: f"]({page(m.group(1))}{m.group(2) or ''})",
        texte,
    )


def main() -> int:
    verifier = "--check" in sys.argv
    perimes = []
    for base, motif, cible_dir in SOURCES:
        for readme in sorted(base.glob(motif)):
            cible = cible_dir / page(readme.parent.name)
            attendu = convertir(readme.read_text(encoding="utf-8"))
            actuel = cible.read_text(encoding="utf-8") if cible.exists() else None
            if actuel != attendu:
                perimes.append(cible.relative_to(RACINE).as_posix())
                if not verifier:
                    cible.parent.mkdir(parents=True, exist_ok=True)
                    cible.write_text(attendu, encoding="utf-8", newline="\n")
            for image in sorted((readme.parent / "images").glob("*")):
                copie = cible_dir / "images" / image.name
                if not copie.exists() or copie.read_bytes() != image.read_bytes():
                    perimes.append(copie.relative_to(RACINE).as_posix())
                    if not verifier:
                        copie.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(image, copie)
    action = "à mettre à jour" if verifier else "mis à jour"
    print(f"{len(perimes)} fichier(s) {action}" + (" : " + ", ".join(perimes) if perimes else ""))
    return 1 if verifier and perimes else 0


if __name__ == "__main__":
    sys.exit(main())
