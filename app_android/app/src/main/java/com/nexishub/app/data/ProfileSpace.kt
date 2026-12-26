package com.nexishub.app.data

/** Un profil de la personne : son compte client, son espace prestataire,
 * une de ses entreprises (choix de Ben du 2026-12-23, « Changer de profil »). */
sealed interface ProfileSpace {
    data object Client : ProfileSpace
    data object Provider : ProfileSpace
    data class Org(val id: Int) : ProfileSpace

    val kindKey: String
        get() = when (this) {
            Client -> "profileKindClient"
            Provider -> "profileKindProvider"
            is Org -> "profileKindOrg"
        }
}

/** Une ligne de la fenêtre « Changer de profil ». */
data class ProfileSpaceItem(
    val space: ProfileSpace,
    val title: String,
    val kind: String,
    val detail: String,
    val initials: String,
    /** Nouveautés de ce profil (demandes de mission pour le prestataire). */
    val newCount: Int = 0,
)
