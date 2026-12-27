package com.nexishub.app.screens

import android.graphics.Bitmap
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.ErrorOutline
import androidx.compose.material.icons.rounded.PhotoCamera
import androidx.compose.material.icons.rounded.PhotoLibrary
import androidx.compose.material.icons.rounded.Schedule
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.nexishub.app.LocalApp
import com.nexishub.app.data.NexisRefusal
import com.nexishub.app.data.Profile
import com.nexishub.app.data.ProfilePhotoState
import com.nexishub.app.ui.FlowScaffold
import com.nexishub.app.ui.InfoNote
import com.nexishub.app.ui.InitialsAvatar
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.NoteKind
import com.nexishub.app.ui.OutlineButton
import com.nexishub.app.ui.PrimaryButton
import com.nexishub.app.ui.body
import com.nexishub.app.ui.title
import java.io.ByteArrayOutputStream
import kotlin.math.min
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** Plus petit côté accepté par le serveur, en pixels. */
private const val PROFILE_MIN_SIDE = 200

/** La photo recadrée en carré au centre (elle s'affiche dans un rond),
 * réduite à 800 px au plus et compressée en JPEG ; nul si elle est trop
 * petite pour le serveur. Le JPEG écrit ne garde aucune métadonnée. */
internal suspend fun profileJpeg(photo: Bitmap): ByteArray? = withContext(Dispatchers.Default) {
    val side = min(photo.width, photo.height)
    if (side < PROFILE_MIN_SIDE) return@withContext null
    val cropped = Bitmap.createBitmap(photo, (photo.width - side) / 2, (photo.height - side) / 2, side, side)
    val target = min(800, side)
    val square = if (target == side) cropped else Bitmap.createScaledBitmap(cropped, target, target, true)
    ByteArrayOutputStream().use { out ->
        square.compress(Bitmap.CompressFormat.JPEG, 85, out)
        out.toByteArray()
    }
}

/** Photo de profil de la personne : ajouter, remplacer, ou supprimer (sauf
 * pour un prestataire, qui la remplace). Gardée par le serveur ; celle d'un
 * prestataire est comparée à sa pièce d'identité par l'équipe avant d'être
 * montrée à ses clients. Elle peut venir de la galerie (décision de Ben du
 * 2026-12-27). */
@Composable
fun ProfilePhotoScreen() {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var profile by remember { mutableStateOf<Profile?>(null) }
    var busy by remember { mutableStateOf(false) }
    var problem by remember { mutableStateOf<String?>(null) }
    val photo = app.myPhoto
    val state = app.myPhotoState
    LaunchedEffect(Unit) {
        profile = attempt { app.repository.profile() }
        app.loadMyPhoto()
    }

    fun refusalText(error: Exception): String = when ((error as? NexisRefusal)?.code) {
        "provider_photo_required" -> "photoProviderKeep"
        "image_size_invalid" -> "photoTooSmall"
        else -> "photoSendFailed"
    }

    val sources = rememberPhotoSources(
        onPicked = { uri, temporaryFile ->
            busy = true
            problem = null
            scope.launch {
                try {
                    val image = readPickedPhoto(context, uri, maxSide = 1600)
                    val jpeg = image?.let { profileJpeg(it) }
                    if (image == null) {
                        problem = "photoSendFailed"
                    } else if (jpeg == null) {
                        problem = "photoTooSmall"
                    } else {
                        val sent = app.repository.setProfilePhoto(jpeg)
                        app.showMyPhoto(image.asImageBitmap(), sent)
                        // L'image affichée est celle gardée par le serveur (recadrée).
                        app.loadMyPhoto()
                    }
                } catch (cancel: CancellationException) {
                    throw cancel
                } catch (error: Exception) {
                    problem = refusalText(error)
                } finally {
                    temporaryFile?.delete()
                    busy = false
                }
            }
        },
        onError = { problem = it },
    )

    FlowScaffold(
        app.t("photoProfileTitle"),
        onBack = flow::back,
        bottom = {
            if (sources.hasCamera) {
                PrimaryButton(app.t("photoTake"), { problem = null; sources.takePhoto() }, icon = Icons.Rounded.PhotoCamera, enabled = !busy)
            }
            OutlineButton(app.t("photoChoose"), { problem = null; sources.choosePhoto() }, enabled = !busy, icon = Icons.Rounded.PhotoLibrary)
            if (photo != null && state.canDelete) {
                OutlineButton(app.t("photoDelete"), {
                    busy = true
                    problem = null
                    scope.launch {
                        try {
                            app.showMyPhoto(null, app.repository.removeProfilePhoto())
                        } catch (cancel: CancellationException) {
                            throw cancel
                        } catch (error: Exception) {
                            problem = refusalText(error)
                        } finally {
                            busy = false
                        }
                    }
                }, enabled = !busy, icon = Icons.Rounded.Delete)
            }
        },
    ) {
        Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
            InitialsAvatar(profile?.initials.orEmpty(), 132.dp, photo)
        }
        profile?.let {
            Text("${it.firstName} ${it.lastName}", style = title(18, color = p.ink),
                modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Center)
        }
        val keeps = photo != null && !state.canDelete
        Text(app.t(if (keeps) "photoProviderKeep" else "photoHint"), style = body(15, color = p.muted),
            modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Center)
        if (busy) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
                verticalAlignment = Alignment.CenterVertically) {
                CircularProgressIndicator(Modifier.size(18.dp), color = Nexis.brand, strokeWidth = 2.dp)
                Text(app.t("photoSending"), style = body(14, color = p.muted))
            }
        }
        problem?.let {
            Text(app.t(it), style = body(14, color = Nexis.danger), textAlign = TextAlign.Center,
                modifier = Modifier.fillMaxWidth().semantics { liveRegion = LiveRegionMode.Polite })
        }
        PhotoStatusNote(state)
    }
}

/** Où en est la photo : en vérification, acceptée, ou refusée (avec la
 * raison donnée par l'équipe). */
@Composable
private fun PhotoStatusNote(state: ProfilePhotoState) {
    val app = LocalApp.current
    val refusal = state.refusal
    if (refusal != null) {
        val text = when (refusal) {
            ProfilePhotoState.Refusal.FACE_MISMATCH -> "photoRejectedFace"
            ProfilePhotoState.Refusal.NOT_A_FACE -> "photoRejectedNoFace"
            ProfilePhotoState.Refusal.UNCLEAR -> "photoRejectedUnclear"
            ProfilePhotoState.Refusal.OTHER -> "photoRejectedOther"
        }
        InfoNote(app.t(text), NoteKind.DANGER, Icons.Rounded.ErrorOutline)
        return
    }
    when (state.status) {
        ProfilePhotoState.Status.PENDING -> InfoNote(app.t("photoPending"), NoteKind.VIOLET, Icons.Rounded.Schedule)
        ProfilePhotoState.Status.APPROVED -> InfoNote(app.t("photoApproved"), NoteKind.INFO, Icons.Rounded.VerifiedUser)
        ProfilePhotoState.Status.UNCHECKED, null -> Unit
    }
}
