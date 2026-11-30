from __future__ import annotations

import flet as ft

from components.feed import Feed
from components.layout import bottom_nav
from components.settings_row import boton_barra, encabezado_principal
from context.app_state import AppState
from services import feed_service
from style.responsive import pantalla
from style.theme import Colors

RUTA = "/home"

async def view(page: ft.Page, state: AppState) -> ft.View:
    if not state.user:
        await page.push_route("/login")
        return ft.View(route=RUTA, controls=[])

    anterior = state.feeds.get(RUTA)

    if anterior is None:
        feed = Feed(
            page,
            feed_service.inicio,
            vacio_icono=ft.Icons.DYNAMIC_FEED,
            vacio_titulo="Todavía no hay publicaciones",
            vacio_detalle=(
                "Cuando otros artistas publiquen sus obras, "
                "las vas a ver aquí."
            ),
        )
        state.feeds[RUTA] = feed
        await feed.iniciar()
    else:
        feed = anterior.copia()
        state.feeds[RUTA] = feed
        page.run_task(feed.restaurar_posicion)

    async def actualizar(e: ft.ControlEvent) -> None:
        await feed.reiniciar()

    return ft.View(
        route=RUTA,
        padding=0,
        spacing=0,
        bgcolor=Colors.BACKGROUND,
        navigation_bar=bottom_nav(page, selected=0, sin_leer=state.chats_sin_leer),
        controls=[
            ft.Column(
                spacing=0,
                expand=True,
                controls=[
                    encabezado_principal(
                        "Inicio",
                        acciones=[
                            boton_barra(ft.Icons.REFRESH, "Actualizar", actualizar),
                        ],
                    ),
                    ft.Container(
                        expand=True,
                        padding=ft.Padding.symmetric(horizontal=pantalla().padding),
                        content=feed.control,
                    ),
                ],
            )
        ],
    )
