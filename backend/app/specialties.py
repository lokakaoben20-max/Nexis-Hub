"""Catalogue des spécialités et journal des publications de l'équipe."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import profils
from backend.app.models import AdminRole, Service, Specialty, SpecialtyChange


class SpecialtyError(ValueError):
    def __init__(self, code: str, status: int):
        super().__init__(code)
        self.code = code
        self.status = status


def view(specialty: Specialty) -> dict:
    return {
        "code": specialty.code,
        "names": specialty.names,
        "position": specialty.position,
        "is_active": specialty.is_active,
    }


def active_catalogue(db: Session) -> dict[str, list[dict]]:
    rows = db.scalars(
        select(Specialty)
        .join(Service, Specialty.service_key == Service.key)
        .where(Service.is_active, Specialty.is_active)
        .order_by(Specialty.service_key, Specialty.position, Specialty.code)
    )
    catalogue = {}
    for specialty in rows:
        catalogue.setdefault(specialty.service_key, []).append(view(specialty))
    return catalogue


def publish(
    db: Session, *, admin_account_id: int | None, service_key: str, code: str,
    names: dict[str, str], position: int, is_active: bool,
) -> Specialty:
    role = db.scalar(
        select(AdminRole)
        .where(AdminRole.account_id == admin_account_id, AdminRole.revoked_at.is_(None))
        .with_for_update()
    )
    if role is None:
        raise SpecialtyError("not_admin", 403)
    # Le verrou du service sérialise les créations et les modifications,
    # même quand aucune ligne de spécialité n'existe encore.
    service = db.get(Service, service_key, with_for_update=True, populate_existing=True)
    if service is None or not service.is_active or service_key in profils.CLIENT_EXCLUDED_SERVICES:
        raise SpecialtyError("specialty_service_unavailable", 404)

    specialty = db.get(Specialty, (service_key, code), populate_existing=True)
    state = {"code": code, "names": names, "position": position, "is_active": is_active}
    if specialty is None:
        if not is_active:
            raise SpecialtyError("specialty_not_found", 404)
        specialty = Specialty(service_key=service_key, **state)
        db.add(specialty)
        db.flush()
    else:
        if view(specialty) == state:
            return specialty
        specialty.names = names
        specialty.position = position
        specialty.is_active = is_active

    db.add(SpecialtyChange(service_key=service_key, code=code, admin_role_id=role.id, state=state))
    db.flush()
    return specialty
