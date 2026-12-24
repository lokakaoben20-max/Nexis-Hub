"""Les 24 communes de Kinshasa, et rien d'autre (décisions de Ben du
2026-12-04 : la même liste pour l'app, Telegram, WhatsApp et la Mini App ;
« Autre commune » est supprimée, inutile avec les 24 communes).

Ni le bot ni l'app n'ont encore servi en vrai : aucune donnée réelle ne vise
« Autre commune ». Une base d'essai qui l'aurait gardée chez un prestataire
la perd ; une ancienne demande d'essai garde son texte (`bot_missions.commune`
n'est pas une clé étrangère).

Figé : c'est exactement ce que la migration `5e1c0a9d7b21` écrit dans une
vraie base, et ce que `database.init_db()` écrit dans une base de test, après
le catalogue initial. Ne jamais modifier ces listes : un autre changement
passe par une nouvelle migration.
"""

import sqlalchemy as sa

# Dans l'ordre d'affichage (alphabétique).
COMMUNES = (
    "Bandalungwa",
    "Barumbu",
    "Bumbu",
    "Gombe",
    "Kalamu",
    "Kasa-Vubu",
    "Kimbanseke",
    "Kinshasa",
    "Kintambo",
    "Kisenso",
    "Lemba",
    "Limete",
    "Lingwala",
    "Makala",
    "Maluku",
    "Masina",
    "Matete",
    "Mont-Ngafula",
    "N'djili",
    "Ngaba",
    "Ngaliema",
    "Ngiri-Ngiri",
    "N'sele",
    "Selembao",
)
SUPPRIMEE = "Autre commune"

# Les communes du catalogue initial, dans leur ordre (pour revenir en arrière).
ANCIENNES = ("Gombe", "Kinshasa", "Limete", "Ngaliema", "Lemba", "Kalamu", "Barumbu", "Lingwala", SUPPRIMEE)

_DECALAGE = 1000


def appliquer(connection) -> None:
    """Supprime « Autre commune », ajoute les communes manquantes et range
    les 24 dans l'ordre de `COMMUNES`. Rejouable : une deuxième fois ne
    change rien."""
    connection.execute(sa.text("DELETE FROM provider_communes WHERE commune = :name"), {"name": SUPPRIMEE})
    connection.execute(sa.text("DELETE FROM communes WHERE name = :name"), {"name": SUPPRIMEE})
    existantes = set(connection.execute(sa.text("SELECT name FROM communes")).scalars())
    inconnues = existantes - set(COMMUNES)
    if inconnues:
        raise RuntimeError(f"communes inattendues dans la base : {sorted(inconnues)}")
    _ranger(connection, COMMUNES, ajouter=[name for name in COMMUNES if name not in existantes])


def revenir(connection) -> None:
    """Retour au catalogue initial. Refuse si une commune ajoutée sert déjà
    (prestataire, profil client, mission) : rien n'est perdu en silence."""
    ajoutees = [name for name in COMMUNES if name not in ANCIENNES]
    for table, column in (("provider_communes", "commune"), ("client_profiles", "commune"), ("bot_missions", "commune")):
        used = connection.execute(
            sa.text(f"SELECT COUNT(*) FROM {table} WHERE {column} IN :names").bindparams(
                sa.bindparam("names", expanding=True)
            ),
            {"names": ajoutees},
        ).scalar_one()
        if used:
            raise RuntimeError(f"retour impossible : {used} ligne(s) de {table} utilisent une commune ajoutée")
    connection.execute(
        sa.text("DELETE FROM communes WHERE name IN :names").bindparams(sa.bindparam("names", expanding=True)),
        {"names": ajoutees},
    )
    _ranger(connection, ANCIENNES, ajouter=[SUPPRIMEE])


def _ranger(connection, ordre, *, ajouter) -> None:
    # Positions uniques : on décale d'abord, puis on écrit l'ordre final.
    connection.execute(sa.text("UPDATE communes SET position = position + :d"), {"d": _DECALAGE})
    for name in ajouter:
        connection.execute(
            sa.text("INSERT INTO communes (name, position) VALUES (:name, :position)"),
            {"name": name, "position": _DECALAGE * 2 + ordre.index(name)},
        )
    for position, name in enumerate(ordre, 1):
        connection.execute(sa.text("UPDATE communes SET position = :p WHERE name = :name"), {"p": position, "name": name})
