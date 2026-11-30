from __future__ import annotations

from typing import Any

import flet as ft

from components.feed import Feed
from components.layout import bottom_nav, volver_atras
from components.settings_row import screen_header
from context.app_state import AppState
from pages.search_page import plural
from services import feed_service
from style.responsive import pantalla
from style.theme import Colors, Fonts, TextSizes

async def view(page: ft.Page, state: AppState, tag_id: int) -> ft.View:
    ruta = f"/tag/{tag_id}"

    if not state.user:
        await page.push_route("/login")
        return ft.View(route=ruta, controls=[])

    anterior = state.feeds.get(ruta)

    if anterior is None:
        async def cargar() -> dict[str, Any]:
            datos = await feed_service.por_tag(tag_id)
            if datos.get("tag"):
                feed.extra["tag"] = datos["tag"]
            return datos

        feed = Feed(
            page,
            cargar,
            vacio_icono=ft.Icons.TAG,
            vacio_titulo="Todavía no hay publicaciones con este #",
            vacio_detalle="Cuando alguien publique algo con este #, va a aparecer aquí.",
        )
        state.feeds[ruta] = feed
        await feed.iniciar()
    else:
        feed = anterior.copia()
        state.feeds[ruta] = feed
        page.run_task(feed.restaurar_posicion)

    datos_tag: dict[str, Any] = feed.extra.get("tag") or {}

    if not datos_tag:
        datos_tag = next((tag for tag in state.tags if tag.get("id") == tag_id), {})

    nombre = datos_tag.get("name") or "Especialidad"
    titulo = f"#{plural(nombre)}"

    async def volver(e: ft.ControlEvent) -> None:
        await volver_atras(page, "/search")

    encabezado = screen_header(
        titulo,
        volver,
        principal=ft.Text(
            titulo,
            size=pantalla().texto(TextSizes.SUBTITLE + 2),
            color=datos_tag.get("color") or Colors.TEXT_PRIMARY,
            font_family=Fonts.HEADING,
            text_align=ft.TextAlign.CENTER,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        ),
    )

    return ft.View(
        route=ruta,
        padding=0,
        spacing=0,
        bgcolor=Colors.BACKGROUND,
        navigation_bar=bottom_nav(page, selected=1, sin_leer=state.chats_sin_leer),
        controls=[
            ft.Column(
                spacing=0,
                expand=True,
                controls=[
                    encabezado,
                    ft.Container(
                        expand=True,
                        padding=ft.Padding.only(
                            left=pantalla().padding,
                            right=pantalla().padding,
                            top=pantalla().padding // 2,
                        ),
                        content=feed.control,
                    ),
                ],
            )
        ],
    )
