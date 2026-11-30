from __future__ import annotations

import asyncio

from typing import Any

import flet as ft
import flet_audio as fa
import flet_video as fv

from services.api_client import api
from style.responsive import pantalla
from style.theme import Colors, Radius, TextSizes

PROPORCION_MIN = 0.8
PROPORCION_MAX = 1.91
_REPRODUCTORES: list[Any] = []
ESPERA_MAXIMA_AL_PAUSAR = 0.8

def _anotar(reproductor: Any) -> Any:
    _REPRODUCTORES.append(reproductor)
    return reproductor

async def _pausar(reproductor: Any) -> None:
    try:
        await reproductor.pause()
    except Exception:
        pass

def tomar_reproductores() -> list[Any]:
    activos = list(_REPRODUCTORES)
    _REPRODUCTORES.clear()
    return activos

async def pausar(reproductores: list[Any]) -> None:
    if not reproductores:
        return
    try:
        await asyncio.wait_for(
            asyncio.gather(*(_pausar(r) for r in reproductores)),
            timeout=ESPERA_MAXIMA_AL_PAUSAR,
        )
    except asyncio.TimeoutError:
        pass

async def detener_reproductores() -> None:
    await pausar(tomar_reproductores())

KIND_IMAGE = "image"
KIND_VIDEO = "video"
KIND_AUDIO = "audio"

EXTENSIONES = {
    KIND_IMAGE: {".jpg", ".jpeg", ".png", ".webp", ".gif"},
    KIND_VIDEO: {".mp4", ".webm", ".avi", ".mov", ".mkv"},
    KIND_AUDIO: {".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac"},
}

def kind_from_name(filename: str) -> str:
    punto = filename.rfind(".")
    extension = filename[punto:].lower() if punto >= 0 else ""
    for kind, extensiones in EXTENSIONES.items():
        if extension in extensiones:
            return kind
    return KIND_IMAGE

def _tarjeta(icono: str, texto: str, color_fondo: str, pequena: bool) -> ft.Container:
    return ft.Container(
        bgcolor=color_fondo,
        alignment=ft.Alignment.CENTER,
        expand=True,
        content=ft.Column(
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=6,
            tight=True,
            controls=[
                ft.Icon(icono, size=28 if pequena else 54, color=Colors.TEXT_ON_DARK),
                ft.Text(
                    texto,
                    size=TextSizes.SMALL if pequena else TextSizes.BODY,
                    color=Colors.TEXT_ON_DARK,
                ),
            ],
        ),
    )

def _tarjeta_texto(description: str | None, title: str | None, pequena: bool) -> ft.Container:
    cuerpo = (description or title or "Sin texto").strip()

    return ft.Container(
        bgcolor=Colors.PEACH_SOFT,
        padding=10,
        expand=True,
        content=ft.Column(
            spacing=4,
            tight=True,
            controls=[
                ft.Text(
                    cuerpo,
                    size=TextSizes.SMALL if pequena else TextSizes.BODY,
                    color=Colors.TEXT_BODY,
                    max_lines=5 if pequena else 12,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
        ),
    )

def grid_cell(post: dict[str, Any], on_click) -> ft.Container:
    preview = post.get("preview")

    if preview is None:
        contenido: ft.Control = _tarjeta_texto(
            post.get("description"), post.get("title"), pequena=True
        )
    elif preview["kind"] == KIND_IMAGE:
        lado = pantalla().pixeles_para(int(pantalla().ancho / pantalla().columnas))
        contenido = ft.Image(
            src=api.absolute_url(preview.get("thumb_url") or preview["url"]),
            fit=ft.BoxFit.COVER,
            expand=True,
            cache_width=lado,
            error_content=ft.Container(bgcolor=Colors.SURFACE, expand=True),
        )
    elif preview["kind"] == KIND_VIDEO and preview.get("thumb_url"):
        lado = pantalla().pixeles_para(int(pantalla().ancho / pantalla().columnas))
        contenido = ft.Stack(
            fit=ft.StackFit.EXPAND,
            controls=[
                ft.Image(
                    src=api.absolute_url(preview["thumb_url"]),
                    fit=ft.BoxFit.COVER,
                    cache_width=lado,
                    error_content=_tarjeta(
                        ft.Icons.PLAY_CIRCLE_OUTLINE, "Video", Colors.MEDIA_VIDEO, pequena=True
                    ),
                ),
                ft.Container(
                    alignment=ft.Alignment.CENTER,
                    content=ft.Container(
                        width=40,
                        height=40,
                        bgcolor="#00000066",
                        border_radius=Radius.PILL,
                        alignment=ft.Alignment.CENTER,
                        content=ft.Icon(ft.Icons.PLAY_ARROW_ROUNDED, size=28, color=Colors.TEXT_ON_DARK),
                    ),
                ),
            ],
        )
    elif preview["kind"] == KIND_VIDEO:
        contenido = _tarjeta(ft.Icons.PLAY_CIRCLE_OUTLINE, "Video", Colors.MEDIA_VIDEO, pequena=True)
    else:
        contenido = _tarjeta(ft.Icons.MUSIC_NOTE, "Audio", Colors.MEDIA_AUDIO, pequena=True)

    capas: list[ft.Control] = [ft.Container(content=contenido, expand=True)]

    if post.get("is_private"):
        capas.append(
            ft.Container(
                left=6,
                top=6,
                width=24,
                height=24,
                bgcolor=Colors.BRAND_DARK,
                border_radius=Radius.PILL,
                alignment=ft.Alignment.CENTER,
                tooltip="Privada: solo la ves vos",
                content=ft.Icon(ft.Icons.LOCK, size=13, color=Colors.TEXT_ON_DARK),
            )
        )

    if (post.get("files_count") or 0) > 1:
        capas.append(
            ft.Container(
                right=6,
                top=6,
                bgcolor="#000000AA",
                border_radius=10,
                padding=ft.Padding.symmetric(horizontal=7, vertical=2),
                content=ft.Text(
                    f"{post['files_count']}",
                    size=TextSizes.SMALL,
                    color=Colors.TEXT_ON_DARK,
                ),
            )
        )

    return ft.Container(
        bgcolor=Colors.SURFACE,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        on_click=on_click,
        ink=True,
        content=ft.Stack(controls=capas, expand=True, fit=ft.StackFit.EXPAND),
    )

def new_post_cell(on_click) -> ft.Container:
    return ft.Container(
        bgcolor=Colors.SURFACE,
        alignment=ft.Alignment.CENTER,
        on_click=on_click,
        ink=True,
        tooltip="Crear una publicacion",
        content=ft.Icon(ft.Icons.ADD, size=44, color=Colors.TEXT_PRIMARY),
    )

def audio_player(src: str, texto: str = "Cancion") -> ft.Control:
    estado = {"sonando": False, "empezado": False}

    boton = ft.IconButton(
        icon=ft.Icons.PLAY_ARROW,
        icon_size=40,
        icon_color=Colors.TEXT_ON_DARK,
    )

    def on_state_change(e) -> None:
        terminada = str(getattr(e, "state", "")).upper().endswith("COMPLETED")
        if terminada:
            estado["sonando"] = False
            estado["empezado"] = False
            boton.icon = ft.Icons.PLAY_ARROW
            try:
                boton.update()
            except Exception:
                pass

    audio = _anotar(fa.Audio(src=src, autoplay=False, on_state_change=on_state_change))

    async def alternar(e) -> None:
        if estado["sonando"]:
            await audio.pause()
            estado["sonando"] = False
            boton.icon = ft.Icons.PLAY_ARROW
        else:
            if estado["empezado"]:
                await audio.resume()
            else:
                await audio.play()
                estado["empezado"] = True
            estado["sonando"] = True
            boton.icon = ft.Icons.PAUSE
        boton.update()

    boton.on_click = alternar

    return ft.Container(
        bgcolor=Colors.MEDIA_AUDIO,
        alignment=ft.Alignment.CENTER,
        expand=True,
        content=ft.Column(
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=4,
            tight=True,
            controls=[
                ft.Icon(ft.Icons.MUSIC_NOTE, size=44, color="#FFFFFF88"),
                boton,
                ft.Text(texto, size=TextSizes.SMALL, color=Colors.TEXT_ON_DARK),
            ],
        ),
    )

def text_panel(texto: str | None, alto: int = 200) -> ft.Container:
    return ft.Container(
        bgcolor=Colors.PEACH_SOFT,
        padding=ft.Padding.symmetric(horizontal=18, vertical=20),
        alignment=ft.Alignment.CENTER,
        height=alto,
        content=ft.Column(
            alignment=ft.MainAxisAlignment.CENTER,
            scroll=ft.ScrollMode.AUTO,
            tight=True,
            controls=[
                ft.Text(
                    (texto or "").strip(),
                    size=TextSizes.SUBTITLE,
                    color=Colors.TEXT_BODY,
                    text_align=ft.TextAlign.CENTER,
                )
            ],
        ),
    )

def media_item(archivo: dict[str, Any]) -> ft.Control:
    es_local = bool(archivo.get("local"))
    url = archivo["url"] if es_local else api.absolute_url(archivo["url"])
    kind = archivo.get("kind")

    if kind == KIND_VIDEO:
        return ft.Container(
            bgcolor=ft.Colors.BLACK,
            expand=True,
            content=_anotar(
                fv.Video(
                    playlist=[fv.VideoMedia(resource=url)],
                    autoplay=False,
                    muted=False,
                    fit=ft.BoxFit.CONTAIN,
                    fill_color=ft.Colors.BLACK,
                    expand=True,
                )
            ),
        )

    if kind == KIND_AUDIO:
        return audio_player(url, "Cancion lista para subir" if es_local else "Cancion")

    return ft.Image(
        src=url,
        fit=ft.BoxFit.COVER,
        expand=True,
        cache_width=pantalla().pixeles_para(int(pantalla().ancho)),
        error_content=ft.Container(
            bgcolor=Colors.SURFACE,
            alignment=ft.Alignment.CENTER,
            content=ft.Text("No se pudo cargar", color=Colors.TEXT_MUTED),
        ),
    )

def alto_para(archivos: list[dict[str, Any]], ancho: float, respaldo: int) -> int:
    if not archivos:
        return respaldo

    proporcion = archivos[0].get("aspect_ratio")
    if archivos[0].get("kind") not in (KIND_IMAGE, KIND_VIDEO) or not proporcion:
        return respaldo

    proporcion = min(max(float(proporcion), PROPORCION_MIN), PROPORCION_MAX)
    return round(ancho / proporcion)

def media_carousel(
    archivos: list[dict[str, Any]],
    alto: int = 300,
    *,
    inicial: int = 0,
    al_cambiar=None,
) -> ft.Control:
    if not archivos:
        return ft.Container(height=0)

    inicial = min(max(inicial, 0), len(archivos) - 1)

    puntos = ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=6, controls=[])

    def pintar_puntos(actual: int) -> None:
        puntos.controls = [
            ft.Container(
                width=7,
                height=7,
                border_radius=4,
                bgcolor=Colors.BRAND_DARK if i == actual else Colors.SURFACE_STRONG,
            )
            for i in range(len(archivos))
        ]

    pintar_puntos(inicial)

    def on_change(e) -> None:
        try:
            actual = int(e.data)
        except (TypeError, ValueError):
            actual = e.control.selected_index or 0
        pintar_puntos(actual)
        try:
            puntos.update()
        except Exception:
            pass
        if al_cambiar is not None:
            al_cambiar(actual)

    vista = ft.PageView(
        controls=[media_item(a) for a in archivos],
        selected_index=inicial,
        on_change=on_change,
        expand=True,
    )

    hijos: list[ft.Control] = [ft.Container(content=vista, height=alto, bgcolor=Colors.SURFACE)]
    if len(archivos) > 1:
        hijos.append(ft.Container(content=puntos, padding=ft.Padding.only(top=8)))

    return ft.Column(spacing=0, tight=True, controls=hijos)
