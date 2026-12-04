"""Publication versionnée des fiches « Inclus / Non inclus » du catalogue."""

import argparse
import json
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app import conditions
from backend.app.database import SessionLocal
from backend.app.models import Service, ServiceScope


class ScopeError(ValueError):
    def __init__(self, code: str, status: int = 409):
        super().__init__(code)
        self.code = code
        self.status = status


def _checked_content(content: dict) -> dict:
    if not isinstance(content, dict) or "fr" not in content or not set(content) <= set(conditions.LANGUAGES):
        raise ScopeError("invalid_scope", 422)
    checked = {}
    for language, sections in content.items():
        if not isinstance(sections, dict) or set(sections) != {"included", "excluded"}:
            raise ScopeError("invalid_scope", 422)
        checked[language] = {}
        for key, entries in sections.items():
            if not isinstance(entries, list) or len(entries) > 30 or any(
                not isinstance(entry, str) or not 1 <= len(entry.strip()) <= 500 for entry in entries
            ):
                raise ScopeError("invalid_scope", 422)
            checked[language][key] = [entry.strip() for entry in entries]
        if not checked[language]["included"]:
            raise ScopeError("invalid_scope", 422)
    return checked


def _lock_service(db: Session, service_key: str) -> None:
    service = db.get(Service, service_key, with_for_update=True, populate_existing=True)
    if service is None or not service.is_active:
        raise ScopeError("unknown_service", 404)


def _view(scope: ServiceScope) -> dict:
    return {"version": scope.version, "content": scope.content}


def publish(db: Session, service_key: str, version: str, content: dict) -> ServiceScope:
    if not conditions.VERSION_PATTERN.fullmatch(version):
        raise ScopeError("invalid_scope_version", 422)
    checked = _checked_content(content)
    _lock_service(db, service_key)
    previous = db.scalar(select(ServiceScope).where(
        ServiceScope.service_key == service_key, ServiceScope.version == version
    ))
    if previous is not None:
        if previous.content != checked:
            raise ScopeError("scope_version_already_published")
        return previous

    scope = ServiceScope(service_key=service_key, version=version, content=checked)
    db.add(scope)
    db.flush()
    return scope


def current_scopes(db: Session) -> dict[str, dict]:
    latest_ids = select(func.max(ServiceScope.id)).group_by(ServiceScope.service_key)
    rows = db.scalars(select(ServiceScope).where(ServiceScope.id.in_(latest_ids)))
    return {scope.service_key: _view(scope) for scope in rows}


def scope_for_request(db: Session, service_key: str, version: str | None) -> dict | None:
    """La version vue et l'instant de création sont vérifiés sous le même verrou."""
    _lock_service(db, service_key)
    latest = db.scalar(select(ServiceScope).where(ServiceScope.service_key == service_key)
                       .order_by(ServiceScope.id.desc()).limit(1))
    if latest is None and version is None:
        return None
    if latest is None or latest.version != version:
        raise ScopeError("scope_version_outdated")
    return _view(latest)


def main() -> None:
    parser = argparse.ArgumentParser(description="Publier une fiche « Inclus / Non inclus »")
    parser.add_argument("service")
    parser.add_argument("version")
    parser.add_argument("fichier", type=Path)
    args = parser.parse_args()

    with SessionLocal() as db:
        try:
            content = json.loads(args.fichier.read_text(encoding="utf-8"))
            scope = publish(db, args.service, args.version, content)
            result = _view(scope)
            db.commit()
        except (OSError, ValueError) as error:
            parser.exit(1, f"Publication refusée — {error}\n")
        print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
