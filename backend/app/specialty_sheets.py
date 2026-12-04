"""Fiches « i » des spécialités : description, « Inclus », « Non inclus ».

Une fiche par spécialité (décision de Ben, 04/12), publiée par versions :
une version publiée ne change jamais. La demande garde une copie de la
version que le client a vue (crud.add_mission) : c'est elle qui dit ce que
le prestataire doit faire, même si la fiche change ensuite.
"""

import argparse
import json
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app import conditions
from backend.app.database import SessionLocal
from backend.app.models import Service, Specialty, SpecialtySheet

MAX_DESCRIPTION = 600
MAX_ENTRY = 300
MAX_ENTRIES = 20


class SheetError(ValueError):
    def __init__(self, code: str, status: int = 409):
        super().__init__(code)
        self.code = code
        self.status = status


def _text(value, limit: int) -> str:
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit:
        raise SheetError("invalid_sheet", 422)
    return value.strip()


def checked_content(content: dict) -> dict:
    """Le français est obligatoire ; lingala et anglais s'ajoutent quand ils
    sont relus. Chaque langue a une description et au moins un « Inclus »."""
    if not isinstance(content, dict) or "fr" not in content or not set(content) <= set(conditions.LANGUAGES):
        raise SheetError("invalid_sheet", 422)
    checked = {}
    for language in conditions.LANGUAGES:
        if language not in content:
            continue
        sections = content[language]
        if not isinstance(sections, dict) or set(sections) != {"description", "included", "excluded"}:
            raise SheetError("invalid_sheet", 422)
        lists = {}
        for key in ("included", "excluded"):
            entries = sections[key]
            if not isinstance(entries, list) or len(entries) > MAX_ENTRIES:
                raise SheetError("invalid_sheet", 422)
            lists[key] = [_text(entry, MAX_ENTRY) for entry in entries]
        if not lists["included"]:
            raise SheetError("invalid_sheet", 422)
        checked[language] = {"description": _text(sections["description"], MAX_DESCRIPTION), **lists}
    return checked


def lock_service(db: Session, service_key: str) -> None:
    """Verrou du service : l'équipe le prend pour publier une spécialité ou une
    fiche, la demande pour lire le catalogue tel qu'il est à cet instant."""
    service = db.get(Service, service_key, with_for_update=True, populate_existing=True)
    if service is None or not service.is_active:
        raise SheetError("unknown_service", 404)


def view(sheet: SpecialtySheet) -> dict:
    return {"version": sheet.version, "content": sheet.content}


def publish(db: Session, service_key: str, specialty_code: str, version: str, content: dict) -> SpecialtySheet:
    """Publie une version. Republier la même version avec le même contenu ne
    fait rien ; avec un autre contenu, c'est refusé (une version vue par un
    client ne change jamais)."""
    if not conditions.VERSION_PATTERN.fullmatch(version):
        raise SheetError("invalid_sheet_version", 422)
    checked = checked_content(content)
    lock_service(db, service_key)
    if db.get(Specialty, (service_key, specialty_code)) is None:
        raise SheetError("unknown_specialty", 404)
    previous = db.scalar(select(SpecialtySheet).where(
        SpecialtySheet.service_key == service_key,
        SpecialtySheet.specialty_code == specialty_code,
        SpecialtySheet.version == version,
    ))
    if previous is not None:
        if previous.content != checked:
            raise SheetError("sheet_version_already_published")
        return previous
    sheet = SpecialtySheet(service_key=service_key, specialty_code=specialty_code, version=version, content=checked)
    db.add(sheet)
    db.flush()
    return sheet


def _latest(db: Session, service_key: str, specialty_code: str) -> SpecialtySheet | None:
    return db.scalar(
        select(SpecialtySheet)
        .where(SpecialtySheet.service_key == service_key, SpecialtySheet.specialty_code == specialty_code)
        .order_by(SpecialtySheet.id.desc())
        .limit(1)
    )


def current_sheets(db: Session) -> dict[tuple[str, str], dict]:
    """Dernière version de chaque fiche, par (service, spécialité)."""
    latest_ids = select(func.max(SpecialtySheet.id)).group_by(SpecialtySheet.service_key, SpecialtySheet.specialty_code)
    rows = db.scalars(select(SpecialtySheet).where(SpecialtySheet.id.in_(latest_ids)))
    return {(sheet.service_key, sheet.specialty_code): view(sheet) for sheet in rows}


def sheet_for_request(db: Session, service_key: str, specialty_code: str | None, version: str | None) -> dict | None:
    """Fiche que la demande garde. Appelée sous le verrou du service : la
    version que le client a vue doit être la dernière publiée
    (`sheet_version_outdated` sinon, le canal relit le catalogue)."""
    if specialty_code is None:
        if version is not None:
            raise SheetError("sheet_version_outdated")
        return None
    latest = _latest(db, service_key, specialty_code)
    if latest is None and version is None:
        return None
    if latest is None or latest.version != version:
        raise SheetError("sheet_version_outdated")
    return view(latest)


def entries(document: dict) -> list[dict]:
    """Fiches d'un fichier livré (docs/fiches_specialites.json, format
    `schema_version` 1) : une liste {service_key, code, version, content}.
    Les aides et libellés du même fichier sont pour les canaux, pas pour ici."""
    if not isinstance(document, dict) or document.get("schema_version") != 1:
        raise SheetError("invalid_sheet_file", 422)
    sheets = document.get("fiches")
    if not isinstance(sheets, list) or not sheets:
        raise SheetError("invalid_sheet_file", 422)
    seen = set()
    for entry in sheets:
        if not isinstance(entry, dict) or set(entry) != {"service_key", "code", "version", "content"}:
            raise SheetError("invalid_sheet_file", 422)
        key = (entry["service_key"], entry["code"])
        if key in seen:
            raise SheetError("invalid_sheet_file", 422)
        seen.add(key)
    return sheets


def publish_file(db: Session, document: dict, *, ready_only: bool = False) -> tuple[list[SpecialtySheet], list[str]]:
    """Publie les fiches du fichier dans la transaction de l'appelant : toutes
    ou aucune. Une fiche déjà publiée à l'identique ne change rien.

    `ready_only` : seules les fiches dont la spécialité existe déjà sont
    publiées ; les autres sont rendues, nommées, comme en attente (leur
    service ou leur spécialité n'est pas encore au catalogue)."""
    published, waiting = [], []
    for entry in entries(document):
        if ready_only and db.get(Specialty, (entry["service_key"], entry["code"])) is None:
            waiting.append(f"{entry['service_key']}/{entry['code']}")
            continue
        published.append(publish(db, entry["service_key"], entry["code"], entry["version"], entry["content"]))
    return published, waiting


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Publier les fiches « i » des spécialités (fichier au format de docs/fiches_specialites.json).",
    )
    parser.add_argument("fichier", type=Path)
    parser.add_argument(
        "--pretes", action="store_true",
        help="publier seulement les fiches des spécialités déjà au catalogue, et lister les autres",
    )
    args = parser.parse_args()

    with SessionLocal() as db:
        try:
            sheets, waiting = publish_file(
                db, json.loads(args.fichier.read_text(encoding="utf-8")), ready_only=args.pretes,
            )
            lines = [f"publiée : {sheet.service_key}/{sheet.specialty_code} {sheet.version}" for sheet in sheets]
            lines += [f"en attente (spécialité pas encore au catalogue) : {key}" for key in waiting]
            # Toutes les fiches du fichier, ou aucune.
            db.commit()
        except (OSError, ValueError) as error:
            parser.exit(1, f"Publication refusée — {error}\n")
        print("\n".join(lines))


if __name__ == "__main__":
    main()
