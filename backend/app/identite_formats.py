"""Contrôle et nettoyage des fichiers d'une vérification d'identité, lus
dans leur contenu, jamais dans leur nom ni dans l'en-tête annoncé.

- **Photo de la pièce** : JPEG seulement. Le serveur relit sa structure et
  retire tout ce qui n'est pas l'image : EXIF (dont la position GPS), XMP,
  commentaires, images cachées après la fin (MPF), segments inconnus.
  L'image elle-même n'est pas réencodée : ses octets restent ceux de l'app.
- **Vidéo du visage** : MP4 non fragmenté, une piste vidéo au moins,
  **aucune piste de son** (la règle « sans son » ne dépend pas de l'app).
  Les boîtes de métadonnées (`udta`, `meta`, `uuid`), où se trouve le lieu
  de la prise, sont remplacées par des boîtes vides (`free`) de même taille :
  les positions des images dans le fichier ne bougent pas. La durée est lue
  dans la boîte `mvhd`.

Tout fichier mal formé est refusé (`FormatRefused`), jamais « réparé ».
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

# --- JPEG --------------------------------------------------------------------------

SOI, EOI, SOS, COM = 0xD8, 0xD9, 0xDA, 0xFE
APP0, APP2, APP14 = 0xE0, 0xE2, 0xEE
# Débuts de trame (dimensions de l'image) ; C4 (DHT), C8 (JPG) et CC (DAC)
# n'en sont pas.
SOF_MARKERS = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
MIN_SIDE = 200
MAX_SIDE = 4096


class FormatRefused(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _keep_jpeg_segment(marker: int, payload: bytes) -> bool:
    """Segments d'avant l'image gardés : tables et trame, JFIF, profil de
    couleur et marque Adobe (utiles au rendu des couleurs). Tout le reste
    (EXIF, XMP, MPF, commentaires, segments d'applications) est retiré."""
    if 0xE0 <= marker <= 0xEF:
        if marker == APP0:
            return payload.startswith((b"JFIF\x00", b"JFXX\x00"))
        if marker == APP2:
            return payload.startswith(b"ICC_PROFILE\x00")
        if marker == APP14:
            return payload.startswith(b"Adobe")
        return False
    return marker != COM


def clean_jpeg(data: bytes) -> bytes:
    """JPEG sans métadonnées, ou `FormatRefused`."""
    if not data.startswith(b"\xff\xd8"):
        raise FormatRefused("unsupported_file_type")
    out = bytearray(b"\xff\xd8")
    position, size, frame = 2, len(data), None
    while True:
        if position >= size or data[position] != 0xFF:
            raise FormatRefused("invalid_image")
        while position < size and data[position] == 0xFF:  # octets de remplissage
            position += 1
        if position >= size:
            raise FormatRefused("invalid_image")
        marker = data[position]
        position += 1
        if marker in (SOI, EOI) or 0xD0 <= marker <= 0xD7 or marker in (0x00, 0x01):
            # Pas de marqueur sans longueur avant le début de l'image.
            raise FormatRefused("invalid_image")
        if position + 2 > size:
            raise FormatRefused("invalid_image")
        (length,) = struct.unpack(">H", data[position:position + 2])
        if length < 2 or position + length > size:
            raise FormatRefused("invalid_image")
        payload = data[position + 2:position + length]
        segment_end = position + length
        if marker in SOF_MARKERS:
            if len(payload) < 6:
                raise FormatRefused("invalid_image")
            height, width = struct.unpack(">HH", payload[1:5])
            frame = (width, height)
        if marker == SOS:
            if frame is None:
                raise FormatRefused("invalid_image")
            # Données de l'image : un octet FF y est toujours suivi de 00 ou
            # d'un marqueur de reprise, donc le premier FF D9 est la fin.
            end = data.find(b"\xff\xd9", segment_end)
            if end < 0:
                raise FormatRefused("invalid_image")
            out += b"\xff" + bytes([marker]) + data[position:end + 2]
            break
        if _keep_jpeg_segment(marker, payload):
            out += b"\xff" + bytes([marker]) + data[position:segment_end]
        position = segment_end
    width, height = frame
    if min(width, height) < MIN_SIDE or max(width, height) > MAX_SIDE:
        raise FormatRefused("image_size_invalid")
    return bytes(out)


# --- MP4 ---------------------------------------------------------------------------

MIN_VIDEO_MS = 1_000
# 25 s demandées par l'app ; une demi-seconde de marge pour l'arrondi de
# l'enregistreur.
MAX_VIDEO_MS = 25_500
MAX_VIDEO_SIDE = 1920
# Boîtes de métadonnées : lieu de la prise, appareil, logiciel.
METADATA_BOXES = frozenset({b"udta", b"meta", b"uuid"})


@dataclass(frozen=True)
class Video:
    data: bytes
    duration_ms: int


@dataclass(frozen=True)
class _Box:
    kind: bytes
    start: int  # début de l'en-tête
    body: int  # début du contenu
    end: int


def _boxes(data: bytes | bytearray, start: int, end: int) -> list[_Box]:
    boxes, position = [], start
    while position < end:
        if position + 8 > end:
            raise FormatRefused("invalid_video")
        size, kind = struct.unpack(">I4s", data[position:position + 8])
        body = position + 8
        if size == 1:
            if position + 16 > end:
                raise FormatRefused("invalid_video")
            (size,) = struct.unpack(">Q", data[position + 8:position + 16])
            body = position + 16
        elif size == 0:
            size = end - position
        if size < body - position or position + size > end:
            raise FormatRefused("invalid_video")
        boxes.append(_Box(kind, position, body, position + size))
        position += size
    return boxes


def _blank(data: bytearray, box: _Box) -> None:
    """Remplace une boîte par une boîte `free` de même taille, vidée."""
    data[box.start + 4:box.start + 8] = b"free"
    data[box.body:box.end] = bytes(box.end - box.body)


def _child(data, box: _Box, kind: bytes) -> list[_Box]:
    return [child for child in _boxes(data, box.body, box.end) if child.kind == kind]


def _one(data, box: _Box, kind: bytes) -> _Box:
    found = _child(data, box, kind)
    if len(found) != 1:
        raise FormatRefused("invalid_video")
    return found[0]


def _duration_ms(data, mvhd: _Box) -> int:
    body = bytes(data[mvhd.body:mvhd.end])
    if not body:
        raise FormatRefused("invalid_video")
    if body[0] == 1:
        if len(body) < 32:
            raise FormatRefused("invalid_video")
        timescale, duration = struct.unpack(">IQ", body[20:32])
    elif body[0] == 0:
        if len(body) < 20:
            raise FormatRefused("invalid_video")
        timescale, duration = struct.unpack(">II", body[12:20])
    else:
        raise FormatRefused("invalid_video")
    if timescale == 0:
        raise FormatRefused("invalid_video")
    return duration * 1000 // timescale


def _handler(data, trak: _Box) -> bytes:
    hdlr = _one(data, _one(data, trak, b"mdia"), b"hdlr")
    if hdlr.end - hdlr.body < 12:
        raise FormatRefused("invalid_video")
    return bytes(data[hdlr.body + 8:hdlr.body + 12])


def _track_size(data, trak: _Box) -> tuple[int, int]:
    tkhd = _one(data, trak, b"tkhd")
    body = bytes(data[tkhd.body:tkhd.end])
    offset = {0: 76, 1: 88}.get(body[0] if body else -1)
    if offset is None or len(body) < offset + 8:
        raise FormatRefused("invalid_video")
    width, height = struct.unpack(">II", body[offset:offset + 8])
    return width >> 16, height >> 16


def inspect_mp4(data: bytes) -> Video:
    """Vidéo sans son et sans métadonnées, avec sa durée, ou `FormatRefused`."""
    if len(data) < 16 or data[4:8] != b"ftyp":
        raise FormatRefused("unsupported_file_type")
    work = bytearray(data)
    top = _boxes(work, 0, len(work))
    if top[0].kind != b"ftyp":
        raise FormatRefused("unsupported_file_type")
    moovs = [box for box in top if box.kind == b"moov"]
    if len(moovs) != 1 or not any(box.kind == b"mdat" for box in top):
        raise FormatRefused("invalid_video")
    if any(box.kind == b"moof" for box in top):
        raise FormatRefused("invalid_video")  # vidéo fragmentée : pas de durée fiable
    moov = moovs[0]
    children = _boxes(work, moov.body, moov.end)
    if any(child.kind == b"mvex" for child in children):
        raise FormatRefused("invalid_video")
    duration_ms = _duration_ms(work, _one(work, moov, b"mvhd"))
    traks = [child for child in children if child.kind == b"trak"]
    handlers = [_handler(work, trak) for trak in traks]
    if b"soun" in handlers:
        raise FormatRefused("video_has_sound")
    videos = [trak for trak, handler in zip(traks, handlers) if handler == b"vide"]
    if len(videos) != 1:
        raise FormatRefused("invalid_video")
    width, height = _track_size(work, videos[0])
    if not (0 < width <= MAX_VIDEO_SIDE and 0 < height <= MAX_VIDEO_SIDE):
        raise FormatRefused("video_size_invalid")
    if not MIN_VIDEO_MS <= duration_ms <= MAX_VIDEO_MS:
        raise FormatRefused("video_duration_invalid")
    # Les métadonnées s'effacent en dernier : un fichier refusé n'est jamais
    # touché, un fichier accepté ne garde aucune boîte de métadonnées.
    for box in top:
        if box.kind in METADATA_BOXES:
            _blank(work, box)
    for child in children:
        if child.kind in METADATA_BOXES:
            _blank(work, child)
    for trak in traks:
        for child in _boxes(work, trak.body, trak.end):
            if child.kind in METADATA_BOXES:
                _blank(work, child)
    return Video(bytes(work), duration_ms)
