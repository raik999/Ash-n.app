from __future__ import annotations

from functools import partial
from typing import Any

import flet as ft

from components.feedback import avatar_view, foto_de, show_error, show_success
from components.layout import estado_vacio, safe_update, tarjeta, volver_atras
from components.settings_row import screen_header
from context.app_state import AppState
from services import user_service
from services.api_client import ApiError
from style.responsive import pantalla
from style.theme import Colors, Fonts, Sizes, Space, TextSizes

RUTA = "/settings/agrados"

async def view(page: ft.Page, state: AppState) -> ft.View:
    if not state.user:
        await page.push_route("/login")
        return ft.View(route=RUTA, controls=[])

    medidas = pantalla()
    lista = ft.Column(spacing=Space.XS, scroll=ft.ScrollMode.AUTO, expand=True)

    def vacio() -> ft.Control:
        return estado_vacio(
            ft.Icons.FAVORITE_BORDER,
            "Todavía no tienes usuarios de tu agrado",
            "Toca el corazón en el perfil de un artista para agregarlo. "
            "Sus publicaciones van a aparecer antes en tu inicio.",
        )

    async def volver(e: ft.ControlEvent) -> None:
        await volver_atras(page, "/settings")

    async def abrir_perfil(username: str, e: ft.ControlEvent | None = None) -> None:
        await page.push_route(f"/user/{username}")

    async def quitar(persona: dict[str, Any], fila_: ft.Control, e: ft.ControlEvent) -> None:
        username = persona["username"]

        try:
            await user_service.quitar_agrado(username)
        except ApiError as error:
            show_error(page, error.message)
            return

        if fila_ in lista.controls:
            lista.controls.remove(fila_)
        if not lista.controls:
            lista.controls.append(vacio())
        safe_update(lista)

        state.feeds.pop("/home", None)

        show_success(page, f"@{username} ya no es de tu agrado")

    def fila(persona: dict[str, Any]) -> ft.Control:
        username = persona["username"]

        boton_quitar = ft.IconButton(
            icon=ft.Icons.FAVORITE,
            icon_color=Colors.BRAND_RED,
            icon_size=Sizes.ICON_MD,
            tooltip=f"Quitar a {username} de tu agrado",
            width=Sizes.TOUCH_MIN,
            height=Sizes.TOUCH_MIN,
        )

        contenedor = tarjeta(
            on_click=partial(abrir_perfil, username),
            tooltip=f"Ver el perfil de {username}",
            contenido=ft.Row(
                spacing=Space.SM,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    avatar_view(foto_de(persona), 44),
                    ft.Column(
                        spacing=0,
                        tight=True,
                        expand=True,
                        controls=[
                            ft.Text(
                                persona.get("name") or username,
                                size=medidas.texto(TextSizes.BODY),
                                color=Colors.TEXT_PRIMARY,
                                font_family=Fonts.MEDIUM,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                            ft.Text(
                                f"@{username}",
                                size=medidas.texto(TextSizes.SMALL),
                                color=Colors.TEXT_MUTED,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                        ],
                    ),
                    boton_quitar,
                ],
            ),
        )

        boton_quitar.on_click = partial(quitar, persona, contenedor)
        return contenedor

    try:
        personas = await user_service.mis_agrados()
    except ApiError as error:
        show_error(page, error.message)
        personas = []

    lista.controls = [fila(p) for p in personas] if personas else [vacio()]

    return ft.View(
        route=RUTA,
        padding=0,
        spacing=0,
        bgcolor=Colors.BACKGROUND,
        controls=[
            ft.Column(
                spacing=0,
                expand=True,
                controls=[
                    screen_header("Usuarios de tu agrado", volver),
                    ft.Container(
                        expand=True,
                        padding=ft.Padding.symmetric(
                            horizontal=medidas.padding, vertical=Space.SM
                        ),
                        content=lista,
                    ),
                ],
            )
        ],
    )
