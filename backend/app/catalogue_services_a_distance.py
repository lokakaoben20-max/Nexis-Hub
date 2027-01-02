"""Les 6 services à distance ajoutés au catalogue (choix de Ben du
2027-01-02, inspirés des grandes catégories d'Upwork), avec leurs
spécialités dans `docs/catalogue_specialites_proposition.json`.

Tous en module A, catégorie « Digital » : les spécialités se font à distance
et sans diagnostic. Ils se placent après les services complémentaires, juste
avant « Autre service ».

Figé : c'est exactement ce que la migration `d1e2f3a4b5c6` écrit dans une
vraie base, et ce que `database.init_db()` écrit dans une base de test. Ne
jamais modifier ces listes : un autre changement passe par une nouvelle
migration.
"""

from backend.app.catalogue_services_complementaires import ajouter_avant_autre, retirer

# (clé, nom fr, nom ln, nom en, catégorie, icône), dans l'ordre d'affichage.
SERVICES = (
    (
        "service_reseaux_sociaux", "Réseaux sociaux et publicité en ligne",
        "Ba réseau social mpe publicité na Internet", "Social media and online advertising", "Digital", "📣",
    ),
    (
        "service_assistance_virtuelle", "Assistance virtuelle et saisie de données",
        "Lisalisi na mosika mpe kokoma ba donnée", "Virtual assistance and data entry", "Digital", "🗂️",
    ),
    ("service_traduction", "Traduction", "Kobongola minoko", "Translation", "Digital", "🗣️"),
    (
        "service_comptabilite", "Comptabilité et tenue de comptes",
        "Comptabilité mpe kobatela ba compte", "Accounting and bookkeeping", "Digital", "📊",
    ),
    ("service_cours_en_ligne", "Cours en ligne", "Koteya na Internet", "Online lessons", "Digital", "🎓"),
    (
        "service_plans_et_dessin_technique", "Plans et dessin technique",
        "Ba plan mpe dessin technique", "Plans and technical drawing", "Digital", "📐",
    ),
)
CLES = tuple(service[0] for service in SERVICES)


def appliquer(connection) -> None:
    """Ajoute les 6 services avant « Autre service ». Rejouable, et refuse un
    service déjà présent avec d'autres valeurs."""
    ajouter_avant_autre(connection, SERVICES)


def revenir(connection) -> None:
    """Retire les 6 services, sauf si l'un d'eux sert déjà."""
    retirer(connection, SERVICES)
