"""Catalogue des services et des communes servies, tel que le backend le tient.

Le backend est la seule source du catalogue (tables `services` et `communes`,
modifiées seulement par une migration). Le bot le lit une fois au démarrage
(`load`) et refuse de démarrer sans lui : il n'y a pas de liste de secours,
qui finirait par différer de celle du backend.

`SERVICES` et `COMMUNES` sont remplis sur place : les modules qui les ont
importés voient le catalogue chargé.
"""

import asyncio
import logging
import time
import unicodedata

import httpx

# Clé du service -> libellé affiché (icône + nom français), dans l'ordre du catalogue.
SERVICES: dict[str, str] = {}
# (nom de la commune, donnée du bouton « commune_… »), dans l'ordre du catalogue.
COMMUNES: list[tuple[str, str]] = []
_NAMES: dict[str, dict[str, str]] = {}
_ICONS: dict[str, str] = {}
# Règles du choix des services d'un prestataire (backend, `GET /api/services`) :
# nombre maximum et services qu'il ne peut pas prendre. Le backend refuse de
# toute façon ; le bot s'en sert pour n'afficher que ce qui sera accepté.
PROVIDER_RULES: dict = {"max_services": None, "excluded_services": ()}
# Services qu'un client ne choisit plus pour une mission (« Autre service » :
# son besoin part à l'équipe, mission.client_need).
CLIENT_EXCLUDED_SERVICES: list[str] = []
# Spécialités publiées de chaque service (clé du service -> liste de
# {"code", "names", "modes", "sheet"}), dans l'ordre du catalogue. `sheet` :
# dernière version de la fiche « i » (description, Inclus, Non inclus), ou
# None tant que l'équipe ne l'a pas publiée. Un service absent
# n'a pas de spécialité : sa demande part sans spécialité ni mode.
SPECIALTIES: dict[str, list[dict]] = {}

# Façons d'intervenir connues du bot (backend, models.MISSION_MODES) et types
# de bâtiment. Le client les voit tous (Ben, 04/12) ; un prestataire
# particulier ne choisit jamais le site industriel, réservé aux entreprises
# vérifiées (le backend le refuse : verified_company_required).
MODES = ("sur_place", "a_distance")
ON_SITE = "sur_place"
REMOTE = "a_distance"
PLACE_TYPES = ("house", "apartment", "office", "shop", "industrial_site")
CLIENT_PLACE_TYPES = PLACE_TYPES
PROVIDER_PLACE_TYPES = ("house", "apartment", "office", "shop")

# Préfixes des boutons d'une spécialité (la choisir, voir sa fiche) :
# `callback_data` de Telegram tient en 64 octets. Même longueur pour les deux.
SPECIALTY_PREFIX = "req_sp:"
SHEET_PREFIX = "req_si:"
MAX_CALLBACK_BYTES = 64

# Le catalogue est relu au plus une fois par minute à l'ouverture d'une
# demande : une spécialité publiée par l'équipe apparaît sans redémarrer le
# bot. Un refus du backend (spécialité exigée, retirée) force la relecture.
REFRESH_INTERVAL_SECONDS = 60.0
_SOURCE: dict = {}
_LOADED_AT = [0.0]

logger = logging.getLogger("nexis.bot")


class CatalogueUnavailable(RuntimeError):
    """Le backend n'a pas donné de catalogue utilisable."""


def commune_callback(name: str) -> str:
    """Donnée du bouton d'une commune : « commune_ » + premier mot du nom, en
    minuscules sans accents (« Autre commune » -> « commune_autre »). Les
    boutons déjà envoyés gardent ainsi leur sens."""
    first_word = name.split()[0] if name.split() else ""
    ascii_word = unicodedata.normalize("NFKD", first_word).encode("ascii", "ignore").decode().lower()
    return f"commune_{ascii_word}"


def fill(body: dict) -> None:
    """Remplace le catalogue par celui reçu de `GET /api/services`. Tout
    contenu inattendu est refusé en bloc : le catalogue d'avant reste."""
    try:
        services = [
            (item["key"], item["icon"] or "", {language: item["names"][language] for language in ("fr", "ln", "en")})
            for item in body["services"]
        ]
        communes = [str(name) for name in body["communes"]]
        max_services = body.get("provider_max_services")
        excluded_services = tuple(str(key) for key in body.get("provider_excluded_services") or ())
        client_excluded = [str(key) for key in body.get("client_excluded_services") or ()]
        if max_services is not None and (not isinstance(max_services, int) or max_services < 1):
            raise TypeError("provider_max_services")
        specialties = {item["key"]: _specialties(item.get("specialties") or []) for item in body["services"]}
    except (KeyError, TypeError) as error:
        raise CatalogueUnavailable(f"catalogue illisible : {error!r}") from error
    if not services or not communes:
        raise CatalogueUnavailable("catalogue vide")
    callbacks = [commune_callback(name) for name in communes]
    if len(set(callbacks)) != len(callbacks) or "commune_" in callbacks:
        raise CatalogueUnavailable("deux communes donneraient le même bouton")
    if len({key for key, _, _ in services}) != len(services):
        raise CatalogueUnavailable("service en double")

    SERVICES.clear()
    _NAMES.clear()
    _ICONS.clear()
    for key, icon, names in services:
        SERVICES[key] = f"{icon} {names['fr']}".strip()
        _NAMES[key] = names
        _ICONS[key] = icon
    COMMUNES[:] = list(zip(communes, callbacks))
    PROVIDER_RULES.update(max_services=max_services, excluded_services=excluded_services)
    CLIENT_EXCLUDED_SERVICES[:] = client_excluded
    SPECIALTIES.clear()
    SPECIALTIES.update({key: items for key, items in specialties.items() if items})
    _LOADED_AT[0] = time.monotonic()


def _specialties(items: list) -> list[dict]:
    """Spécialités d'un service telles que le backend les publie. Une
    spécialité dont le bot ne connaît pas un mode, ou dont le bouton ne
    tiendrait pas dans Telegram, n'est pas proposée (elle ne pourrait pas être
    demandée) ; le reste du catalogue garde sa valeur."""
    kept = []
    for item in items:
        code = item["code"]
        names = {language: str(item["names"].get(language) or item["names"]["fr"]) for language in ("fr", "ln", "en")}
        modes = [str(mode) for mode in item["modes"]]
        if not isinstance(code, str) or not code or not modes or not set(modes) <= set(MODES):
            logger.warning("Spécialité ignorée (mode inconnu du bot) : %r", code)
            continue
        if len(f"{SPECIALTY_PREFIX}{code}".encode()) > MAX_CALLBACK_BYTES:
            logger.error("Spécialité ignorée (code trop long pour un bouton Telegram) : %r", code)
            continue
        kept.append({
            "code": code, "names": names, "modes": [mode for mode in MODES if mode in modes],
            "sheet": _sheet(code, item.get("sheet")),
        })
    return kept


def _sheet(code: str, sheet) -> dict | None:
    """Fiche « i » telle que le backend la publie ; une fiche illisible n'est
    pas montrée (la demande part alors sans version et le backend, seul juge,
    la refuse : le catalogue est relu)."""
    if sheet is None:
        return None
    try:
        version, content = sheet["version"], sheet["content"]
        if not isinstance(version, str) or not version:
            raise ValueError(version)
        texts = {}
        for language, sections in content.items():
            texts[language] = {
                "description": str(sections["description"]),
                "included": [str(entry) for entry in sections["included"]],
                "excluded": [str(entry) for entry in sections["excluded"]],
            }
        if "fr" not in texts:
            raise ValueError("fr")
    except (KeyError, TypeError, ValueError, AttributeError):
        logger.error("Fiche de spécialité illisible : %r", code)
        return None
    return {"version": version, "content": texts}


async def load(base_url: str, headers: dict, attempts: int = 10, delay: float = 3.0) -> None:
    """Charge le catalogue au démarrage. Le backend peut démarrer juste après
    le bot : quelques essais, puis refus de démarrer."""
    _SOURCE.update(base_url=base_url, headers=headers)
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            async with httpx.AsyncClient(timeout=5.0, headers=headers) as client:
                response = await client.get(f"{base_url}/api/services")
            response.raise_for_status()
            fill(response.json())
            return
        except (httpx.HTTPError, ValueError, CatalogueUnavailable) as error:
            last_error = error
            logger.warning("Catalogue indisponible (essai %s/%s) : %r", attempt, attempts, error)
            if attempt < attempts:
                await asyncio.sleep(delay)
    raise CatalogueUnavailable(f"le backend n'a pas donné le catalogue : {last_error!r}")


async def refresh(force: bool = False) -> None:
    """Relit le catalogue (au plus une fois par minute, sauf `force`). Un
    échec garde le catalogue d'avant : le backend reste juge à la création
    de la mission."""
    if not _SOURCE or (not force and time.monotonic() - _LOADED_AT[0] < REFRESH_INTERVAL_SECONDS):
        return
    try:
        async with httpx.AsyncClient(timeout=5.0, headers=_SOURCE["headers"]) as client:
            response = await client.get(f"{_SOURCE['base_url']}/api/services")
        response.raise_for_status()
        fill(response.json())
    except (httpx.HTTPError, ValueError, CatalogueUnavailable) as error:
        logger.warning("Catalogue non relu, celui d'avant reste : %r", error)


def specialties_of(service: str) -> list[dict]:
    return SPECIALTIES.get(service, [])


def specialty(service: str, code: str) -> dict | None:
    return next((item for item in specialties_of(service) if item["code"] == code), None)


def specialty_label(service: str, code: str, lang: str = "fr") -> str:
    """Nom d'une spécialité dans la langue de la personne ; le code brut pour
    une spécialité qui n'est plus publiée."""
    item = specialty(service, code)
    if item is None:
        return code
    return item["names"].get(lang) or item["names"]["fr"]


def sheet(service: str, code: str) -> dict | None:
    item = specialty(service, code)
    return item["sheet"] if item is not None else None


def sheet_texts(service: str, code: str, lang: str = "fr") -> dict | None:
    """Description, Inclus et Non inclus dans la langue de la personne
    (français tant que sa langue n'est pas relue)."""
    found = sheet(service, code)
    if found is None:
        return None
    return found["content"].get(lang) or found["content"]["fr"]


def is_service_key(value) -> bool:
    return isinstance(value, str) and value in SERVICES


def service_label(key: str, lang: str = "fr") -> str:
    """Libellé d'un service dans la langue de la personne ; la clé brute pour
    un service qui n'est plus au catalogue (ancienne mission)."""
    names = _NAMES.get(key)
    if names is None:
        return key
    return f"{_ICONS.get(key, '')} {names.get(lang) or names['fr']}".strip()


def commune_from_callback(data: str) -> str | None:
    return next((name for name, callback_data in COMMUNES if callback_data == data), None)


def client_service_keys() -> list[str]:
    """Services qu'un client peut demander comme mission."""
    return [key for key in SERVICES if key not in CLIENT_EXCLUDED_SERVICES]


def provider_service_keys(selected=()) -> list[str]:
    """Services qu'un prestataire peut voir dans sa liste : le catalogue sans
    les services exclus, sauf ceux qu'il a déjà (profil d'avant la règle)."""
    excluded = PROVIDER_RULES["excluded_services"]
    return [key for key in SERVICES if key not in excluded or key in selected]


def provider_service_refusal(selected, key: str, original=()) -> str | None:
    """Pourquoi un prestataire ne peut pas ajouter `key` à `selected`, ou None.
    `original` = ses services enregistrés : les reprendre est toujours permis
    (le backend accepte une liste qui n'ajoute rien)."""
    if key in original:
        return None
    if key in PROVIDER_RULES["excluded_services"]:
        return "service_not_for_providers"
    max_services = PROVIDER_RULES["max_services"]
    if max_services is not None and len(selected) >= max_services:
        return "too_many_services"
    return None
