from __future__ import annotations

import flet as ft

from components.brand_header import brand_header, screen_title
from components.buttons import loading_button
from components.feedback import show_error
from components.fields import clear_errors, mark_error, underline_field
from components.layout import full_width, safe_update, screen, volver_a, volver_atras, vspace
from context.app_state import AppState
from services import auth_service
from services.api_client import ApiError
from style.responsive import pantalla
from style.theme import Colors, Fonts, Radius, Sizes, Space, TextSizes

RUTA = "/forgot-password"

async def view(page: ft.Page, state: AppState) -> ft.View:
    email_field = underline_field(
        "Correo electrónico", keyboard_type=ft.KeyboardType.EMAIL
    )

    contenido = ft.Container()

    async def volver(e: ft.ControlEvent) -> None:
        await volver_atras(page, "/login")

    async def ir_al_login(e: ft.ControlEvent) -> None:
        await volver_a(page, "/login")

    async def enviar(e: ft.ControlEvent | None = None) -> None:
        clear_errors(email_field)

        correo = (email_field.value or "").strip()

        if not correo:
            mark_error(email_field, "Escribe el correo de tu cuenta")
            return
        if "@" not in correo or "." not in correo.split("@")[-1]:
            mark_error(email_field, "Ese correo no parece válido")
            return

        set_loading(True)
        try:
            respuesta = await auth_service.forgot_password(correo)
        except ApiError as error:
            if error.field == "email" or error.status in (404, 422):
                mark_error(email_field, error.message)
            else:
                show_error(page, error.message)
            return
        finally:
            set_loading(False)

        contenido.content = aviso_enviado(respuesta.get("detail") or "")
        safe_update(contenido)

    email_field.on_submit = enviar
    boton_enviar, set_loading = loading_button("Enviar contraseña provisional", enviar)

    def formulario() -> ft.Column:
        return ft.Column(
            spacing=0,
            tight=True,
            controls=[
                screen_title(
                    "Recuperar contraseña",
                    "Escribe el correo ligado a tu cuenta. Te enviaremos una "
                    "contraseña provisional para que puedas volver a entrar.",
                ),
                vspace(34),
                email_field,
                vspace(30),
                full_width(boton_enviar),
            ],
        )

    def aviso_enviado(detalle: str) -> ft.Column:
        medidas = pantalla()
        boton_volver, _ = loading_button("Volver a iniciar sesión", ir_al_login)

        return ft.Column(
            spacing=0,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(
                    width=medidas.avatar(84),
                    height=medidas.avatar(84),
                    bgcolor=Colors.PEACH_SOFT,
                    border_radius=Radius.PILL,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Icon(
                        ft.Icons.MARK_EMAIL_READ_OUTLINED,
                        size=medidas.avatar(42),
                        color=Colors.TEXT_PRIMARY,
                    ),
                ),
                vspace(Space.LG),
                ft.Text(
                    "Revisa tu correo",
                    size=medidas.texto(TextSizes.HEADING),
                    color=Colors.TEXT_PRIMARY,
                    font_family=Fonts.HEADING,
                    text_align=ft.TextAlign.CENTER,
                ),
                vspace(Space.SM),
                ft.Text(
                    f"{detalle}. Úsala para iniciar sesión y después cámbiala "
                    "por una que recuerdes en Configuración.",
                    size=medidas.texto(TextSizes.BODY),
                    color=Colors.TEXT_BODY,
                    text_align=ft.TextAlign.CENTER,
                ),
                vspace(Space.XS),
                ft.Text(
                    "Si no lo ves, revisa también la carpeta de spam.",
                    size=medidas.texto(TextSizes.SMALL),
                    color=Colors.TEXT_MUTED,
                    text_align=ft.TextAlign.CENTER,
                ),
                vspace(Space.XXL),
                full_width(boton_volver),
            ],
        )

    contenido.content = formulario()

    return ft.View(
        route=RUTA,
        padding=0,
        controls=[
            screen(
                vspace(Space.SM),
                ft.Row(
                    controls=[
                        ft.IconButton(
                            icon=ft.Icons.ARROW_BACK_IOS_NEW,
                            icon_size=Sizes.ICON_SM,
                            icon_color=Colors.TEXT_PRIMARY,
                            tooltip="Volver",
                            on_click=volver,
                        ),
                        ft.Container(expand=True),
                        brand_header(),
                    ],
                ),
                vspace(48),
                contenido,
                vspace(24),
            )
        ],
    )
