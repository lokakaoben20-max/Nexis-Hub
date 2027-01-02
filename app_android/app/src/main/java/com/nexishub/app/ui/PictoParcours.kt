package com.nexishub.app.ui

import androidx.annotation.DrawableRes
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.nexishub.app.R

enum class PictoParcours(@DrawableRes val image: Int) {
    SUR_PLACE(R.drawable.parcours_3d_sur_place),
    A_DISTANCE(R.drawable.parcours_3d_a_distance),
    MAISON(R.drawable.parcours_3d_maison),
    APPARTEMENT(R.drawable.parcours_3d_appartement),
    BUREAU(R.drawable.parcours_3d_bureau),
    COMMERCE(R.drawable.parcours_3d_commerce),
    SITE_INDUSTRIEL(R.drawable.parcours_3d_site_industriel),
    ADRESSE(R.drawable.parcours_3d_adresse),
    DECRIRE(R.drawable.parcours_3d_decrire),
    PHOTOS(R.drawable.parcours_3d_photos),
    RECAPITULATIF(R.drawable.parcours_3d_recapitulatif),
    AUTRE_SPECIALITE(R.drawable.parcours_3d_autre_specialite),
}

/** Décoratif : le libellé du contrôle est lu par TalkBack. */
@Composable
fun PictoParcoursIcon(picto: PictoParcours, size: Dp = 32.dp) {
    Image(painterResource(picto.image), contentDescription = null, modifier = Modifier.size(size))
}
