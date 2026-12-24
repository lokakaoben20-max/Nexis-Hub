"""Catalogue des spécialités et journal des publications de l'équipe."""

from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import evenements, profils, specialty_sheets
from backend.app.models import MISSION_MODES, AdminRole, Service, Specialty, SpecialtyChange


class SpecialtyError(ValueError):
    def __init__(self, code: str, status: int):
        super().__init__(code)
        self.code = code
        self.status = status


Mode = Literal["sur_place", "a_distance"]
Diagnostic = Literal["requis", "sans", "devis_direct", "selon_besoin", "selon_besoin_sur_place", "si_panne"]
MODE_ORDER = MISSION_MODES
DIAGNOSTICS = frozenset(("requis", "sans", "devis_direct", "selon_besoin", "selon_besoin_sur_place", "si_panne"))


def intervention(modes: list[str], diagnostic: str) -> tuple[list[str], str]:
    if not modes or len(modes) != len(set(modes)) or not set(modes).issubset(MODE_ORDER):
        raise SpecialtyError("specialty_modes_invalid", 422)
    if diagnostic not in DIAGNOSTICS:
        raise SpecialtyError("specialty_diagnostic_invalid", 422)
    # Un diagnostic se fait aussi à distance (Ben, 11/12/2026 : informatique,
    # logiciels, graphisme) : « requis » et « selon le besoin » valent dans
    # les deux modes. Les autres indications supposent un déplacement.
    if diagnostic not in ("sans", "requis", "selon_besoin") and "sur_place" not in modes:
        raise SpecialtyError("specialty_diagnostic_requires_on_site", 422)
    if diagnostic == "selon_besoin_sur_place" and set(modes) != set(MODE_ORDER):
        raise SpecialtyError("specialty_diagnostic_requires_both_modes", 422)
    return [mode for mode in MODE_ORDER if mode in modes], diagnostic


# Ce que l'indication de diagnostic d'une spécialité impose à une demande
# (backend/app/diagnostic.py) : diagnostic obligatoire avant tout devis
# (« requis », décision de Ben du 23/12/2026), au choix du prestataire
# (diagnostic ou devis direct), ou aucun.
DIAGNOSTIC_REQUIRED = "required"
DIAGNOSTIC_OPTIONAL = "optional"
DIAGNOSTIC_NONE = "none"


def diagnostic_policy(diagnostic: str, mode: str) -> str:
    """Politique de diagnostic d'une demande, selon l'indication de sa
    spécialité et le mode choisi par le client."""
    if diagnostic not in DIAGNOSTICS:
        raise SpecialtyError("specialty_diagnostic_invalid", 422)
    if diagnostic == "requis":
        return DIAGNOSTIC_REQUIRED
    if diagnostic in ("selon_besoin", "si_panne"):
        return DIAGNOSTIC_OPTIONAL
    if diagnostic == "selon_besoin_sur_place":
        return DIAGNOSTIC_OPTIONAL if mode == "sur_place" else DIAGNOSTIC_NONE
    return DIAGNOSTIC_NONE


def view(specialty: Specialty) -> dict:
    return {
        "code": specialty.code,
        "names": specialty.names,
        "position": specialty.position,
        "is_active": specialty.is_active,
        "modes": specialty.modes,
        "diagnostic": specialty.diagnostic,
    }


def active_codes(db: Session, service_key: str) -> list[str]:
    return list(db.scalars(
        select(Specialty.code).where(
            Specialty.service_key == service_key, Specialty.is_active,
            Specialty.modes.is_not(None), Specialty.diagnostic.is_not(None),
        )
    ))


def active_catalogue(db: Session) -> dict[str, list[dict]]:
    rows = db.scalars(
        select(Specialty)
        .join(Service, Specialty.service_key == Service.key)
        .where(Service.is_active, Specialty.is_active, Specialty.modes.is_not(None), Specialty.diagnostic.is_not(None))
        .order_by(Specialty.service_key, Specialty.position, Specialty.code)
    )
    # Chaque spécialité porte la dernière version de sa fiche « i » (ou rien
    # tant que l'équipe ne l'a pas publiée) : le canal la montre et renvoie
    # sa version avec la demande.
    sheets = specialty_sheets.current_sheets(db)
    catalogue = {}
    for specialty in rows:
        catalogue.setdefault(specialty.service_key, []).append(
            {**view(specialty), "sheet": sheets.get((specialty.service_key, specialty.code))}
        )
    return catalogue


def publish(
    db: Session, *, admin_account_id: int | None, service_key: str, code: str,
    names: dict[str, str], position: int, is_active: bool, modes: list[str], diagnostic: str,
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

    modes, diagnostic = intervention(modes, diagnostic)
    had_published = bool(active_codes(db, service_key))
    specialty = db.get(Specialty, (service_key, code), populate_existing=True)
    state = {
        "code": code, "names": names, "position": position, "is_active": is_active,
        "modes": modes, "diagnostic": diagnostic,
    }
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
        specialty.modes = modes
        specialty.diagnostic = diagnostic

    change = SpecialtyChange(service_key=service_key, code=code, admin_role_id=role.id, state=state)
    db.add(change)
    db.flush()
    if not had_published and active_codes(db, service_key):
        # Dès la première spécialité publiée, seuls les prestataires qui ont
        # choisi la leur reçoivent les demandes du service : chacun est
        # prévenu pour faire son choix.
        evenements.specialties_published(db, service_key, change.id)
    return specialty
