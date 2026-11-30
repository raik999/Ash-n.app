from __future__ import annotations

import secrets

from functools import lru_cache
from pathlib import Path
from config.settings import settings
from middleware.error_middleware import ValidationError

THUMB_LADO = 480
THUMB_SUFIJO = "_thumb"
THUMB_CALIDAD = 82

ALLOWED_IMAGE_TYPES: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}

MAGIC_NUMBERS: list[tuple[bytes, str]] = [
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
]

def _detect_image_type(content: bytes) -> str | None:
    for signature, mime in MAGIC_NUMBERS:
        if content.startswith(signature):
            return mime

    if content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return "image/webp"

    return None

EXTENSIONES_DE_VIDEO = {".mp4", ".webm", ".avi", ".mov", ".mkv"}

SEGUNDO_DE_VISTA_PREVIA = 1.0

def ruta_de_miniatura(original: Path) -> Path:
    if original.suffix.lower() in EXTENSIONES_DE_VIDEO:
        return original.with_name(original.stem + THUMB_SUFIJO + ".jpg")
    return original.with_stem(original.stem + THUMB_SUFIJO)

def crear_miniatura(original: Path) -> Path | None:
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return None

    destino = ruta_de_miniatura(original)

    try:
        with Image.open(original) as imagen:
            imagen = ImageOps.exif_transpose(imagen)
            imagen.thumbnail((THUMB_LADO, THUMB_LADO), Image.Resampling.LANCZOS)

            if imagen.mode in ("RGBA", "LA", "P"):
                fondo = Image.new("RGB", imagen.size, (255, 255, 255))
                convertida = imagen.convert("RGBA")
                fondo.paste(convertida, mask=convertida.split()[-1])
                imagen = fondo
            elif imagen.mode != "RGB":
                imagen = imagen.convert("RGB")

            imagen.save(destino, "JPEG", quality=THUMB_CALIDAD, optimize=True)
    except Exception:
        destino.unlink(missing_ok=True)
        return None

    return destino

def crear_miniatura_de_video(original: Path) -> Path | None:
    try:
        import av
        from PIL import Image
    except ImportError:
        return None

    destino = ruta_de_miniatura(original)

    try:
        with av.open(str(original)) as contenedor:
            pista = contenedor.streams.video[0]

            duracion = float(pista.duration * pista.time_base) if pista.duration else 0.0
            segundo = min(SEGUNDO_DE_VISTA_PREVIA, duracion / 2) if duracion else 0.0
            if segundo > 0:
                contenedor.seek(int(segundo / pista.time_base), stream=pista)

            cuadro = next(contenedor.decode(pista))
            imagen = cuadro.to_image()

            giro = getattr(cuadro, "rotation", 0) or 0
            if giro:
                imagen = imagen.rotate(giro, expand=True)

        imagen.thumbnail((THUMB_LADO, THUMB_LADO), Image.Resampling.LANCZOS)
        imagen.convert("RGB").save(destino, "JPEG", quality=THUMB_CALIDAD, optimize=True)
    except Exception:
        destino.unlink(missing_ok=True)
        return None

    return destino

def url_de_miniatura(url: str | None) -> str | None:
    if not url:
        return None

    nombre = Path(url).name
    carpeta = settings.posts_dir if "/posts/" in url else settings.upload_dir

    ruta = ruta_de_miniatura(carpeta / nombre)
    if not ruta.is_file():
        return None

    return url.rsplit("/", 1)[0] + "/" + ruta.name

ORIENTACIONES_DE_LADO = {5, 6, 7, 8}

@lru_cache(maxsize=4096)
def _medir(ruta: str) -> tuple[int, int] | None:
    try:
        from PIL import Image
    except ImportError:
        return None

    try:
        with Image.open(ruta) as imagen:
            ancho, alto = imagen.size
            orientacion = imagen.getexif().get(0x0112)
    except Exception:
        return None

    if orientacion in ORIENTACIONES_DE_LADO:
        ancho, alto = alto, ancho

    if ancho <= 0 or alto <= 0:
        return None
    return ancho, alto

def proporcion_de_imagen(url: str | None) -> float | None:
    if not url:
        return None

    nombre = Path(url).name
    carpeta = settings.posts_dir if "/posts/" in url else settings.upload_dir

    medidas = _medir(str(carpeta / nombre))
    if medidas is None:
        return None

    ancho, alto = medidas
    return round(ancho / alto, 4)

def borrar_miniatura(url: str | None) -> None:
    if not url:
        return

    nombre = Path(url).name
    carpeta = settings.posts_dir if "/posts/" in url else settings.upload_dir
    ruta_de_miniatura(carpeta / nombre).unlink(missing_ok=True)

def save_avatar(user_id: int, filename: str, content_type: str, content: bytes) -> str:
    if len(content) == 0:
        raise ValidationError("El archivo esta vacio", field="file")

    if len(content) > settings.max_upload_size:
        max_mb = settings.max_upload_size // (1024 * 1024)
        raise ValidationError(f"La imagen no puede pesar mas de {max_mb} MB", field="file")

    detected = _detect_image_type(content)
    if detected is None:
        raise ValidationError(
            "El archivo no es una imagen valida (solo JPG, PNG, WEBP o GIF)",
            field="file",
        )

    if detected not in ALLOWED_IMAGE_TYPES:
        raise ValidationError(f"Tipo de imagen no permitido: {detected}", field="file")

    extension = ALLOWED_IMAGE_TYPES[detected]

    random_part = secrets.token_hex(8)
    safe_filename = f"{user_id}_{random_part}{extension}"

    destination: Path = settings.upload_dir / safe_filename

    for old_file in settings.upload_dir.glob(f"{user_id}_*"):
        if old_file.is_file():
            old_file.unlink(missing_ok=True)

    with open(destination, "wb") as file_handle:
        file_handle.write(content)

    crear_miniatura(destination)

    return f"/uploads/{safe_filename}"

def delete_avatar(avatar_url: str) -> None:
    if not avatar_url:
        return

    filename = Path(avatar_url).name
    file_path = settings.upload_dir / filename

    if file_path.is_file():
        file_path.unlink(missing_ok=True)

    borrar_miniatura(avatar_url)

from entities.post_file import KIND_AUDIO, KIND_IMAGE, KIND_VIDEO

MEDIA_EXTENSIONS: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "video/mp4": ".mp4",
    "video/webm": ".webm",
    "video/x-msvideo": ".avi",
    "audio/mpeg": ".mp3",
    "audio/wav": ".wav",
    "audio/ogg": ".ogg",
    "audio/flac": ".flac",
    "audio/mp4": ".m4a",
}

def _detect_media(content: bytes) -> tuple[str | None, str | None]:
    image_mime = _detect_image_type(content)
    if image_mime is not None:
        return image_mime, KIND_IMAGE

    if len(content) >= 12 and content[4:8] == b"ftyp":
        brand = content[8:12]
        if brand[:3] == b"M4A":
            return "audio/mp4", KIND_AUDIO
        return "video/mp4", KIND_VIDEO

    if content.startswith(b"RIFF") and len(content) >= 12:
        subtype = content[8:12]
        if subtype == b"WEBP":
            return "image/webp", KIND_IMAGE
        if subtype == b"WAVE":
            return "audio/wav", KIND_AUDIO
        if subtype == b"AVI ":
            return "video/x-msvideo", KIND_VIDEO

    if content.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm", KIND_VIDEO

    if content.startswith(b"ID3"):
        return "audio/mpeg", KIND_AUDIO
    if len(content) >= 2 and content[0] == 0xFF and (content[1] & 0xE0) == 0xE0:
        return "audio/mpeg", KIND_AUDIO

    if content.startswith(b"OggS"):
        return "audio/ogg", KIND_AUDIO
    if content.startswith(b"fLaC"):
        return "audio/flac", KIND_AUDIO

    return None, None

def _size_limit_for(kind: str) -> int:
    if kind == KIND_VIDEO:
        return settings.max_video_size
    if kind == KIND_AUDIO:
        return settings.max_audio_size
    return settings.max_upload_size

def save_post_file(post_id: int, content: bytes) -> tuple[str, str]:
    if len(content) == 0:
        raise ValidationError("El archivo esta vacio", field="file")

    mime, kind = _detect_media(content)

    if mime is None or kind is None:
        raise ValidationError(
            "Formato no reconocido. Se aceptan imagenes (JPG, PNG, WEBP, GIF), "
            "videos (MP4, WEBM, AVI) y audio (MP3, WAV, OGG, FLAC, M4A)",
            field="file",
        )

    limit = _size_limit_for(kind)
    if len(content) > limit:
        nombre = {KIND_IMAGE: "La imagen", KIND_VIDEO: "El video", KIND_AUDIO: "El audio"}[kind]
        raise ValidationError(
            f"{nombre} no puede pesar mas de {limit // (1024 * 1024)} MB", field="file"
        )

    extension = MEDIA_EXTENSIONS.get(mime, ".bin")

    safe_filename = f"{post_id}_{secrets.token_hex(8)}{extension}"
    destination: Path = settings.posts_dir / safe_filename

    with open(destination, "wb") as file_handle:
        file_handle.write(content)

    if kind == KIND_IMAGE:
        crear_miniatura(destination)
    elif kind == KIND_VIDEO:
        crear_miniatura_de_video(destination)

    return f"/uploads/posts/{safe_filename}", kind

def delete_post_file(url: str) -> None:
    if not url:
        return

    file_path = settings.posts_dir / Path(url).name

    if file_path.is_file():
        file_path.unlink(missing_ok=True)

    borrar_miniatura(url)
