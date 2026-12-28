package com.nexishub.app.data

import android.content.Context
import org.json.JSONObject

/**
 * Les contours des 24 communes de Kinshasa (OpenStreetMap, ODbL), rangés
 * dans l'app par outils/communes_kinshasa.py. La commune se cherche ici, sur le
 * téléphone : la position n'est envoyée à personne.
 */
object CommuneMap {
    private class Commune(val name: String, val rings: List<DoubleArray>)

    @Volatile private var loaded: List<Commune>? = null

    private fun communes(context: Context): List<Commune> = loaded ?: synchronized(this) {
        loaded ?: run {
            val text = context.assets.open("communes_kinshasa.json").bufferedReader().use { it.readText() }
            val list = JSONObject(text).getJSONArray("communes")
            List(list.length()) { i ->
                val item = list.getJSONObject(i)
                val rings = item.getJSONArray("anneaux")
                Commune(
                    item.getString("nom"),
                    List(rings.length()) { r ->
                        val flat = rings.getJSONArray(r)
                        DoubleArray(flat.length()) { flat.getDouble(it) }
                    },
                )
            }.also { loaded = it }
        }
    }

    /** La commune qui contient ce point, ou `null` hors de Kinshasa (ou entre
     * deux contours, à la limite). */
    fun communeAt(context: Context, latitude: Double, longitude: Double): String? =
        communes(context).firstOrNull { inside(longitude, latitude, it.rings) }?.name

    /** Pair-impair sur tous les anneaux : les trous comptent d'eux-mêmes. */
    private fun inside(x: Double, y: Double, rings: List<DoubleArray>): Boolean {
        var inside = false
        for (ring in rings) {
            val n = ring.size / 2
            var j = n - 1
            for (i in 0 until n) {
                val xi = ring[2 * i]
                val yi = ring[2 * i + 1]
                val xj = ring[2 * j]
                val yj = ring[2 * j + 1]
                if ((yi > y) != (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) inside = !inside
                j = i
            }
        }
        return inside
    }
}
