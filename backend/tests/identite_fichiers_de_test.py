"""Fichiers de test d'une vérification d'identité : JPEG et MP4 construits
octet par octet, avec ce qu'un vrai téléphone y met (EXIF avec position GPS,
lieu de la prise dans la vidéo), pour vérifier que le serveur le retire."""

import struct

GPS_MARK = b"GPS+48.8566+002.3522"
VIDEO_PLACE = b"+04.3217+015.3125/"


def _segment(marker: int, payload: bytes) -> bytes:
    return b"\xff" + bytes([marker]) + struct.pack(">H", len(payload) + 2) + payload


def jpeg(width: int = 1600, height: int = 1000, *, trailing: bytes = b"") -> bytes:
    """JPEG avec JFIF, EXIF (GPS), XMP, commentaire, profil de couleur, puis
    l'image, et éventuellement des octets cachés après la fin."""
    sof = bytes([8]) + struct.pack(">HH", height, width) + b"\x03" + b"\x01\x22\x00\x02\x11\x01\x03\x11\x01"
    return (
        b"\xff\xd8"
        + _segment(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
        + _segment(0xE1, b"Exif\x00\x00" + GPS_MARK)
        + _segment(0xE1, b"http://ns.adobe.com/xap/1.0/\x00<x:xmpmeta>" + GPS_MARK + b"</x:xmpmeta>")
        + _segment(0xE2, b"ICC_PROFILE\x00\x01\x01profil-couleur")
        + _segment(0xFE, b"commentaire " + GPS_MARK)
        + _segment(0xDB, b"\x00" + bytes(range(64)))
        + _segment(0xC0, sof)
        + _segment(0xC4, b"\x00" + bytes(16) + b"\x00")
        + _segment(0xDA, b"\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00")
        + b"\x12\x34\xff\x00\x56\xff\xd0\x78"  # données de l'image (FF 00, reprise)
        + b"\xff\xd9"
        + trailing
    )


def _box(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body) + 8) + kind + body


def _mvhd(duration_ms: int) -> bytes:
    body = b"\x00\x00\x00\x00" + struct.pack(">IIII", 0, 0, 1000, duration_ms) + bytes(80)
    return _box(b"mvhd", body)


def _tkhd(width: int, height: int) -> bytes:
    body = b"\x00\x00\x00\x07" + bytes(72) + struct.pack(">II", width << 16, height << 16)
    return _box(b"tkhd", body)


def _trak(handler: bytes, width: int = 720, height: int = 1280, *, place: bool = True) -> bytes:
    hdlr = _box(b"hdlr", b"\x00\x00\x00\x00" + b"\x00\x00\x00\x00" + handler + bytes(12) + b"Core Media\x00")
    mdia = _box(b"mdia", _box(b"mdhd", bytes(24)) + hdlr)
    extra = _box(b"udta", _box(b"\xa9xyz", VIDEO_PLACE)) if place else b""
    return _box(b"trak", _tkhd(width, height) + mdia + extra)


def mp4(
    duration_ms: int = 8_000,
    *,
    sound: bool = False,
    width: int = 720,
    height: int = 1280,
    fragmented: bool = False,
    videos: int = 1,
) -> bytes:
    """MP4 : ftyp, moov (mvhd, pistes, udta avec le lieu, meta), mdat."""
    traks = b"".join(_trak(b"vide", width, height) for _ in range(videos))
    if sound:
        traks += _trak(b"soun", place=False)
    moov_body = (
        _mvhd(duration_ms)
        + traks
        + _box(b"udta", _box(b"\xa9xyz", VIDEO_PLACE) + _box(b"\xa9too", b"iPhone 15"))
        + _box(b"meta", bytes(4) + _box(b"keys", b"com.apple.quicktime.location.ISO6709" + VIDEO_PLACE))
        + (_box(b"mvex", _box(b"trex", bytes(24))) if fragmented else b"")
    )
    return (
        _box(b"ftyp", b"mp42\x00\x00\x00\x00mp42isom")
        + _box(b"moov", moov_body)
        + _box(b"mdat", b"\x00\x00\x00\x10images-de-la-video" * 4)
    )
