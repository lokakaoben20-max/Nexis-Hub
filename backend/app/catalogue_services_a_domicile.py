"""Les 9 services à domicile ajoutés au catalogue (choix de Ben du
2027-01-02), avec leurs spécialités dans
`docs/catalogue_specialites_proposition.json`. La maçonnerie, la menuiserie
et la couture viendront plus tard (Ben, même jour).

Tous en module A : le diagnostic, offert ou payant, se règle par spécialité.
Ils se placent après les services à distance, juste avant « Autre service ».

Figé : c'est exactement ce que la migration `b7c8d9e0a1f2` écrit dans une
vraie base, et ce que `database.init_db()` écrit dans une base de test. Ne
jamais modifier ces listes : un autre changement passe par une nouvelle
migration.
"""

from backend.app.catalogue_services_complementaires import ajouter_avant_autre, retirer

# (clé, nom fr, nom ln, nom en, catégorie, icône), dans l'ordre d'affichage.
SERVICES = (
    (
        "service_solaire_et_groupes", "Énergie solaire et groupes électrogènes",
        "Courant ya moi mpe ba groupe électrogène", "Solar power and generators", "Maison", "☀️",
    ),
    ("service_soudure_et_ferronnerie", "Soudure et ferronnerie", "Soudure mpe misala ya ebende", "Welding and metalwork", "Maison", "⚒️"),
    (
        "service_desinsectisation", "Désinsectisation et dératisation",
        "Koboma ba nyama ya mike mpe ba mpuku", "Pest control", "Maison", "🐜",
    ),
    ("service_tv_antennes_cameras", "TV, antennes et caméras", "TV, ba antenne mpe ba caméra", "TV, antennas and cameras", "Maison", "📺"),
    ("service_vitrerie_et_aluminium", "Vitrerie et aluminium", "Ba vitre mpe aluminium", "Glazing and aluminium", "Maison", "🪟"),
    (
        "service_reparation_telephones", "Réparation de téléphones et tablettes",
        "Kobongisa ba telefone mpe ba tablette", "Phone and tablet repair", "Maison", "📱",
    ),
    ("service_mecanique_auto_moto", "Mécanique auto et moto", "Kobongisa ba motuka mpe ba moto", "Car and motorbike mechanics", "Maison", "🔧"),
    ("service_esthetique_et_ongles", "Esthétique et ongles", "Kobongisa nzoto mpe manzaka", "Beauty care and nails", "Beauté", "💅"),
    ("service_cuisine_a_domicile", "Cuisine à domicile", "Kolamba na ndako", "Home cooking", "Maison", "🍲"),
)
CLES = tuple(service[0] for service in SERVICES)


def appliquer(connection) -> None:
    """Ajoute les 9 services avant « Autre service ». Rejouable, et refuse un
    service déjà présent avec d'autres valeurs."""
    ajouter_avant_autre(connection, SERVICES)


def revenir(connection) -> None:
    """Retire les 9 services, sauf si l'un d'eux sert déjà."""
    retirer(connection, SERVICES)
