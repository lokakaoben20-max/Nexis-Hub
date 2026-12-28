package com.nexishub.app.screens

import android.Manifest
import android.content.pm.PackageManager
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.PhotoCamera
import androidx.compose.material.icons.rounded.PhotoLibrary
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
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
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import com.nexishub.app.LocalApp
import com.nexishub.app.data.OrgRole
import com.nexishub.app.ui.FlowScaffold
import com.nexishub.app.ui.InfoNote
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.NoteKind
import com.nexishub.app.ui.OutlineButton
import com.nexishub.app.ui.PrimaryButton
import com.nexishub.app.ui.body
import com.nexishub.app.ui.title
import java.io.File
import kotlinx.coroutines.launch

internal class OrgPhotoFileProvider : FileProvider()

@Composable
fun OrgPhotoScreen(orgId: Int) {
    val flow = LocalFlow.current
    OrgLoader(orgId) { org ->
        if (org.myRole == OrgRole.REPRESENTATIVE && org.isOpen) {
            OrgPhotoEditor(org.id, org.name)
        } else {
            FlowScaffold(LocalApp.current.t("orgPhotoRow"), onBack = flow::back) {}
        }
    }
}

/** L'appareil photo et la galerie du téléphone, pour une photo de profil
 * (personne ou entreprise). `onPicked` reçoit la photo choisie et, pour une
 * photo prise, son fichier temporaire, à effacer après lecture. */
internal class PhotoSources(val hasCamera: Boolean, val takePhoto: () -> Unit, val choosePhoto: () -> Unit)

@Composable
internal fun rememberPhotoSources(onPicked: (Uri, File?) -> Unit, onError: (String) -> Unit): PhotoSources {
    val context = LocalContext.current
    var pendingCapture by remember { mutableStateOf<File?>(null) }
    val hasCamera = context.packageManager.hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY)
    val gallery = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri != null) onPicked(uri, null)
    }
    val camera = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { saved ->
        val file = pendingCapture
        pendingCapture = null
        if (saved && file != null) onPicked(Uri.fromFile(file), file) else file?.delete()
    }

    fun launchCamera() {
        try {
            val folder = File(context.cacheDir, "org-photos")
            folder.mkdirs()
            // Une seule capture à la fois. Élimine aussi le fichier d'une session interrompue.
            val file = File(folder, "capture.jpg")
            file.outputStream().use {}
            pendingCapture = file
            val uri = FileProvider.getUriForFile(context, "${context.packageName}.org-photo", file)
            camera.launch(uri)
        } catch (_: Exception) {
            pendingCapture?.delete()
            pendingCapture = null
            onError("cameraMissing")
        }
    }

    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) launchCamera() else onError("cameraDenied")
    }
    DisposableEffect(Unit) {
        onDispose { pendingCapture?.delete() }
    }
    return PhotoSources(
        hasCamera = hasCamera,
        takePhoto = {
            if (ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
                launchCamera()
            } else {
                permission.launch(Manifest.permission.CAMERA)
            }
        },
        choosePhoto = {
            try {
                gallery.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
            } catch (_: Exception) {
                onError("photoSendFailed")
            }
        },
    )
}

@Composable
private fun OrgPhotoEditor(orgId: Int, name: String) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    val photo = app.orgPhoto(orgId)

    val sources = rememberPhotoSources(
        onPicked = { uri, temporaryFile ->
            busy = true
            error = null
            scope.launch {
                try {
                    val image = readPickedPhoto(context, uri, maxSide = 600)
                    if (image == null) {
                        error = "orgFailed"
                    } else {
                        app.setOrgPhoto(orgId, image.asImageBitmap())
                    }
                } finally {
                    temporaryFile?.delete()
                    busy = false
                }
            }
        },
        onError = { error = it },
    )

    FlowScaffold(
        app.t("orgPhotoRow"),
        onBack = flow::back,
        bottom = {
            if (sources.hasCamera) {
                PrimaryButton(app.t("photoTake"), { error = null; sources.takePhoto() }, icon = Icons.Rounded.PhotoCamera, enabled = !busy)
            }
            OutlineButton(app.t("photoChoose"), { error = null; sources.choosePhoto() }, enabled = !busy, icon = Icons.Rounded.PhotoLibrary)
            if (photo != null) {
                OutlineButton(app.t("photoDelete"), {
                    app.setOrgPhoto(orgId, null)
                    error = null
                }, enabled = !busy, icon = Icons.Rounded.Delete)
            }
        },
    ) {
        Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
            OrgMark(name, 132.dp, photo)
        }
        Text(name, style = title(18, color = p.ink), modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Center)
        InfoNote(app.t("photoDemo"), NoteKind.VIOLET)
        error?.let {
            Text(app.t(it), style = body(14, color = Nexis.danger),
                modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        }
    }
}
