#!/usr/bin/env python3
"""Recopie les énoncés dans docs/ (miroir MkDocs), comme pour la formation DevOps.

  ateliers/NN-Nom/README.md  ->  docs/ateliers/nn-nom.md   (images/ -> docs/ateliers/images/)

Usage : python scripts/synchroniser_docs.py           # met à jour docs/
        python scripts/synchroniser_docs.py --check   # signale les miroirs périmés, sans rien écrire

Seuls les liens diffèrent : ../NN-Nom/README.md devient nn-nom.md (la page MkDocs).
Un lien vers un modèle (starter/NOM.md ou starter/NOM.xlsx) devient un bouton de téléchargement :
le fichier est copié en docs/ateliers/telechargements/NOM.md.txt (MkDocs ne le transforme
pas en page) et le navigateur l'enregistre sous NOM.md.
Les énoncés se modifient dans ateliers/, jamais dans docs/.
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SOURCES = [
    (RACINE / "ateliers", "[0-9][0-9]*-*/README.md", RACINE / "docs" / "ateliers"),  # NN-… et NNbis-…
]


def page(dossier: str) -> str:
    """13-Chaine-Controle-Bitbucket-Pipelines -> 13-chaine-controle-bitbucket-pipelines.md"""
    return dossier.lower() + ".md"


def convertir(texte: str) -> str:
    # ](../NN-Nom/README.md#ancre) -> ](nn-nom.md#ancre)
    return re.sub(
        r"\]\(\.\./((?:\d\d(?:bis)?|Lab-\d\d)-[^/)]+)/README\.md(#[^)]*)?\)",
        lambda m: f"]({page(m.group(1))}{m.group(2) or ''})",
        texte,
    )


TELECHARGEMENT = re.compile(r"\]\(starter/([A-Za-z0-9_-]+\.(?:md|xlsx))\)")


def modeles(texte: str) -> list[str]:
    """Noms des modèles Markdown à proposer en téléchargement (liens ](starter/NOM.md))."""
    return TELECHARGEMENT.findall(texte)


def publie(nom: str) -> str:
    """Nom du fichier publié : un .md reçoit .txt (sinon MkDocs en ferait une page)."""
    return nom + ".txt" if nom.endswith(".md") else nom


def convertir_telechargements(texte: str) -> str:
    # ](starter/RISQUES.md) -> ](telechargements/RISQUES.md.txt){: download="RISQUES.md" }
    # ](starter/RISQUES.xlsx) -> ](telechargements/RISQUES.xlsx){: download="RISQUES.xlsx" }
    return TELECHARGEMENT.sub(lambda m: f'](telechargements/{publie(m.group(1))}){{: download="{m.group(1)}" }}', texte)


def main() -> int:
    verifier = "--check" in sys.argv
    perimes = []
    for base, motif, cible_dir in SOURCES:
        for readme in sorted(base.glob(motif)):
            cible = cible_dir / page(readme.parent.name)
            source = readme.read_text(encoding="utf-8")
            attendu = convertir_telechargements(convertir(source))
            for nom in modeles(source):
                modele = readme.parent / "starter" / nom
                copie = cible_dir / "telechargements" / publie(nom)
                if not copie.exists() or copie.read_bytes() != modele.read_bytes():
                    perimes.append(copie.relative_to(RACINE).as_posix())
                    if not verifier:
                        copie.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(modele, copie)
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
