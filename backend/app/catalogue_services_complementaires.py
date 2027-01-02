"""Les 8 services qui manquaient au catalogue pour publier les 68 spécialités
de `docs/catalogue_specialites_proposition.json` (demande de Ben du
2026-12-27).

Tous en module A : ni visite ni frais au niveau du service. Le diagnostic,
offert ou payant, se règle par spécialité (`specialties.diagnostic_policy`,
décision de Ben du 11/12/2026), jamais ici.

« Autre service » reste le dernier de la liste.

Figé : c'est exactement ce que la migration `a7c8d9e0f1b2` écrit dans une
vraie base, et ce que `database.init_db()` écrit dans une base de test, après
le catalogue initial. Ne jamais modifier ces listes : un autre changement
passe par une nouvelle migration.
"""

import sqlalchemy as sa

AUTRE = "service_autre"

# (clé, nom fr, nom ln, nom en, catégorie, icône), dans l'ordre d'affichage,
# juste avant « Autre service ».
SERVICES = (
    ("service_peinture", "Peinture", "Peinture", "Painting", "Maison", "🖌️"),
    ("service_demenagement", "Déménagement", "Kolongola biloko", "Moving", "Maison", "🚚"),
    ("service_electromenager", "Électroménager", "Bisaleli ya ndako ya courant", "Home appliances", "Maison", "🔌"),
    (
        "service_montage_et_petites_reparations", "Montage et petites réparations",
        "Kotonga mpe kobongisa biloko ya mike", "Assembly and small repairs", "Maison", "🔨",
    ),
    ("service_bureautique", "Bureautique", "Bureautique", "Office documents", "Digital", "📄"),
    ("service_redaction_et_correction", "Rédaction et correction", "Kokoma mpe kobongisa makomi", "Writing and proofreading", "Digital", "✍️"),
    ("service_creation_web", "Création web", "Kosala ba site internet", "Web design", "Digital", "🌐"),
    (
        "service_montage_et_sous_titrage", "Montage vidéo et sous-titrage",
        "Montage ya video mpe ba sous-titre", "Video editing and subtitling", "Digital", "🎬",
    ),
)
CLES = tuple(service[0] for service in SERVICES)

_DECALAGE = 1000


def appliquer(connection) -> None:
    """Ajoute les 8 services avant « Autre service ». Rejouable : une
    deuxième fois ne change rien. Refuse un service déjà présent avec
    d'autres valeurs plutôt que de l'écraser."""
    ajouter_avant_autre(connection, SERVICES)


def revenir(connection) -> None:
    """Retire les 8 services. Refuse si l'un d'eux sert déjà (spécialité,
    prestataire, demande, mission…) : rien n'est perdu en silence."""
    retirer(connection, SERVICES)


def ajouter_avant_autre(connection, services) -> None:
    """Ajoute `services` (même forme que SERVICES) juste avant « Autre
    service », dans leur ordre. Sert aussi aux ajouts suivants du catalogue."""
    cles = tuple(service[0] for service in services)
    for key, name_fr, name_ln, name_en, category, icon in services:
        existing = connection.execute(
            sa.text(
                "SELECT name_fr, name_ln, name_en, category, icon_emoji, module FROM services WHERE key = :key"
            ),
            {"key": key},
        ).one_or_none()
        if existing is not None and tuple(existing) != (name_fr, name_ln, name_en, category, icon, "A"):
            raise RuntimeError(f"service {key} déjà présent avec d'autres valeurs")
    ordre = _ordre_actuel(connection)
    if AUTRE not in ordre:
        raise RuntimeError(f"{AUTRE} absent du catalogue")
    nouveaux = [key for key in cles if key not in ordre]
    sans_autre = [key for key in ordre if key != AUTRE and key not in cles]
    final = sans_autre + list(cles) + [AUTRE]
    # Positions uniques : on décale d'abord, puis on écrit l'ordre final.
    connection.execute(sa.text("UPDATE services SET position = position + :d"), {"d": _DECALAGE})
    for key, name_fr, name_ln, name_en, category, icon in services:
        if key not in nouveaux:
            continue
        connection.execute(
            sa.text(
                "INSERT INTO services (key, name_fr, name_ln, name_en, category, icon_emoji, module,"
                " requires_inspection, visit_fee_usd, position, is_active)"
                " VALUES (:key, :name_fr, :name_ln, :name_en, :category, :icon, 'A', :inspection, 0, :position, :active)"
            ),
            {
                "key": key, "name_fr": name_fr, "name_ln": name_ln, "name_en": name_en,
                "category": category, "icon": icon, "inspection": False,
                "position": _DECALAGE * 2 + final.index(key), "active": True,
            },
        )
    _ranger(connection, final)


def retirer(connection, services) -> None:
    """Retire `services`. Refuse si l'un d'eux sert déjà (spécialité,
    prestataire, demande, mission…) : rien n'est perdu en silence."""
    cles = [service[0] for service in services]
    inspector = sa.inspect(connection)
    for table in inspector.get_table_names():
        for column in inspector.get_columns(table):
            if column["name"] != "service_key" and not (table == "bot_missions" and column["name"] == "service"):
                continue
            if table == "services":
                continue
            used = connection.execute(
                sa.text(f'SELECT COUNT(*) FROM "{table}" WHERE "{column["name"]}" IN :keys').bindparams(
                    sa.bindparam("keys", expanding=True)
                ),
                {"keys": cles},
            ).scalar_one()
            if used:
                raise RuntimeError(f"retour impossible : {used} ligne(s) de {table} utilisent un service ajouté")
    connection.execute(
        sa.text("DELETE FROM services WHERE key IN :keys").bindparams(sa.bindparam("keys", expanding=True)),
        {"keys": cles},
    )
    _ranger(connection, _ordre_actuel(connection))


def _ordre_actuel(connection) -> list[str]:
    return list(connection.execute(sa.text("SELECT key FROM services ORDER BY position")).scalars())


def _ranger(connection, ordre) -> None:
    connection.execute(sa.text("UPDATE services SET position = position + :d"), {"d": _DECALAGE * 3})
    for position, key in enumerate(ordre, 1):
        connection.execute(sa.text("UPDATE services SET position = :p WHERE key = :key"), {"p": position, "key": key})
