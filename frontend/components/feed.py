from __future__ import annotations

import asyncio
from functools import partial
from typing import Any, Awaitable, Callable

import flet as ft

from components.feedback import avatar_view, foto_de, show_error
from components.layout import estado_vacio, safe_update
from components.post_media import grid_cell
from services.api_client import ApiError
from style.responsive import pantalla
from style.theme import Colors, Fonts, Radius, Sizes, Space, TextSizes

PROPORCIONES = (1.25, 1.0, 1.4, 1.1, 1.3, 0.95)
ALTO_MIN_FOTO = 0.7
ALTO_MAX_FOTO = 1.6
ALTO_PIE = 30
DISTANCIA_PARA_CARGAR = 400

Cargador = Callable[[], Awaitable[dict[str, Any]]]

class Feed:
    def __init__(
        self,
        page: ft.Page,
        cargar: Cargador,
        *,
        vacio_icono: str,
        vacio_titulo: str,
        vacio_detalle: str,
    ) -> None:
        self.page = page
        self.cargar = cargar
        self.vacio = (vacio_icono, vacio_titulo, vacio_detalle)

        self.extra: dict[str, Any] = {}

        self.mostradas: set[int] = set()

        self.historial: list[dict[str, Any]] = []

        self.cargando = False
        self.sin_mas = False
        self.aviso_puesto = False
        self.contador = 0
        self.posicion = 0.0

        medidas = pantalla()
        self.espacio = Space.XS
        ancho_util = min(medidas.ancho, Sizes.CONTENT_MAX_WIDTH) - medidas.padding * 2
        self.ancho_columna = max(80.0, (ancho_util - self.espacio) / 2)

        self.bloques = ft.Column(spacing=Space.MD)
        self.columnas: list[ft.Column] = []
        self.alturas: list[float] = []

        self.pie = ft.Container(alignment=ft.Alignment.CENTER, padding=Space.MD)

        self.control = ft.Column(
            expand=True,
            spacing=Space.SM,
            scroll=ft.ScrollMode.AUTO,
            scroll_interval=150,
            on_scroll=self._al_desplazar,
            controls=[self.bloques, self.pie],
        )

    def _nuevo_bloque(self) -> None:
        izquierda = ft.Column(spacing=self.espacio, width=self.ancho_columna)
        derecha = ft.Column(spacing=self.espacio, width=self.ancho_columna)
        self.columnas = [izquierda, derecha]
        self.alturas = [0.0, 0.0]
        self.bloques.controls.append(
            ft.Row(
                spacing=self.espacio,
                vertical_alignment=ft.CrossAxisAlignment.START,
                controls=[izquierda, derecha],
            )
        )

    def _aviso_al_dia(self) -> ft.Container:
        return ft.Container(
            bgcolor=Colors.PEACH_SOFT,
            border_radius=Radius.MD,
            padding=ft.Padding.symmetric(horizontal=Space.SM, vertical=Space.SM),
            content=ft.Row(
                spacing=Space.SM,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE, color=Colors.SUCCESS, size=Sizes.ICON_LG),
                    ft.Column(
                        spacing=2,
                        tight=True,
                        expand=True,
                        controls=[
                            ft.Text(
                                "Estás al día",
                                size=TextSizes.BODY,
                                color=Colors.TEXT_PRIMARY,
                                font_family=Fonts.HEADING,
                            ),
                            ft.Text(
                                "Ya viste todo lo nuevo. Aquí abajo vuelven las "
                                "publicaciones que viste hace más tiempo.",
                                size=TextSizes.SMALL,
                                color=Colors.TEXT_MUTED,
                            ),
                        ],
                    ),
                ],
            ),
        )

    def _alto_de(self, post: dict[str, Any]) -> int:
        vista = post.get("preview") or {}
        forma = vista.get("aspect_ratio")

        if vista.get("kind") in ("image", "video") and forma:
            multiplo = min(max(1 / float(forma), ALTO_MIN_FOTO), ALTO_MAX_FOTO)
        else:
            multiplo = PROPORCIONES[self.contador % len(PROPORCIONES)]
            self.contador += 1

        return round(self.ancho_columna * multiplo)

    def _celda(self, post: dict[str, Any]) -> tuple[ft.Control, float]:
        alto = self._alto_de(post)

        autor = post.get("author") or {}
        usuario = autor.get("username", "")

        imagen = ft.Container(
            width=self.ancho_columna,
            height=alto,
            border_radius=Radius.SM,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=grid_cell(post, partial(self._abrir_publicacion, post["id"])),
        )

        pie = ft.Container(
            ink=True,
            border_radius=Radius.XS,
            padding=ft.Padding.symmetric(horizontal=2, vertical=2),
            on_click=partial(self._abrir_autor, usuario),
            tooltip=f"Ver el perfil de {usuario}",
            content=ft.Row(
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    avatar_view(foto_de(autor), 22),
                    ft.Text(
                        f"@{usuario}",
                        size=TextSizes.SMALL,
                        color=Colors.TEXT_MUTED,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                        expand=True,
                    ),
                ],
            ),
        )

        return ft.Column(spacing=4, controls=[imagen, pie]), alto + ALTO_PIE

    def _agregar(self, post: dict[str, Any]) -> None:
        celda, alto = self._celda(post)
        indice = 0 if self.alturas[0] <= self.alturas[1] else 1
        self.columnas[indice].controls.append(celda)
        self.alturas[indice] += alto + self.espacio

    def _pie_cargando(self) -> None:
        self.pie.content = ft.ProgressRing(width=26, height=26, color=Colors.BRAND_DARK)

    def _pie_boton(self) -> None:
        self.pie.content = ft.TextButton(
            content=ft.Text("Ver más publicaciones", color=Colors.TEXT_BODY),
            on_click=self._ver_mas,
        )

    def _pie_fin(self) -> None:
        if self.aviso_puesto:
            self.pie.content = ft.Text(
                "No hay más publicaciones por ahora",
                size=TextSizes.SMALL,
                color=Colors.TEXT_MUTED,
                text_align=ft.TextAlign.CENTER,
            )
        else:
            self.aviso_puesto = True
            self.pie.content = self._aviso_al_dia()

    async def iniciar(self) -> None:
        if not self.columnas:
            self._nuevo_bloque()
        await self.cargar_mas()

    async def reiniciar(self) -> None:
        self.mostradas.clear()
        self.historial.clear()
        self.sin_mas = False
        self.aviso_puesto = False
        self.contador = 0
        self.posicion = 0.0
        self.bloques.controls.clear()
        self._nuevo_bloque()
        await self.cargar_mas()

    async def cargar_mas(self) -> None:
        if self.cargando or self.sin_mas:
            return

        self.cargando = True
        self._pie_cargando()
        safe_update(self.pie)

        try:
            datos = await self.cargar()
        except ApiError as error:
            show_error(self.page, error.message)
            self.cargando = False
            self._pie_boton()
            safe_update(self.pie)
            return

        nuevas = [
            item for item in (datos.get("items") or []) if item["id"] not in self.mostradas
        ]

        if not nuevas:
            self.sin_mas = True
        self._pintar(nuevas)

        self.cargando = False
        safe_update(self.control)

    def _pintar(self, nuevas: list[dict[str, Any]]) -> None:
        for item in nuevas:
            if item.get("ya_vista") and not self.aviso_puesto:
                self.aviso_puesto = True
                if not self.mostradas:
                    self.bloques.controls.clear()
                self.bloques.controls.append(self._aviso_al_dia())
                self._nuevo_bloque()

            self.mostradas.add(item["id"])
            self.historial.append(item)
            self._agregar(item)

        if not self.sin_mas:
            self._pie_boton()
        elif self.mostradas:
            self._pie_fin()
        else:
            self.bloques.controls = [estado_vacio(*self.vacio)]
            self.pie.content = None

    def copia(self) -> Feed:
        otra = Feed(
            self.page,
            self.cargar,
            vacio_icono=self.vacio[0],
            vacio_titulo=self.vacio[1],
            vacio_detalle=self.vacio[2],
        )
        otra.extra = self.extra
        otra.posicion = self.posicion
        otra.sin_mas = self.sin_mas
        otra._nuevo_bloque()
        otra._pintar(list(self.historial))
        return otra

    def olvidar(self, post_id: int) -> None:
        self.historial = [item for item in self.historial if item["id"] != post_id]

    async def _ver_mas(self, e: ft.ControlEvent) -> None:
        await self.cargar_mas()

    async def _al_desplazar(self, e: ft.OnScrollEvent) -> None:
        self.posicion = e.pixels or 0.0
        if e.max_scroll_extent and e.pixels >= e.max_scroll_extent - DISTANCIA_PARA_CARGAR:
            await self.cargar_mas()

    async def restaurar_posicion(self) -> None:
        if self.posicion <= 0:
            return
        try:
            await asyncio.sleep(0.15)
            await self.control.scroll_to(offset=self.posicion, duration=0)
        except Exception:
            pass

    async def _abrir_publicacion(self, post_id: int, e: ft.ControlEvent | None = None) -> None:
        await self.page.push_route(f"/post/{post_id}")

    async def _abrir_autor(self, username: str, e: ft.ControlEvent | None = None) -> None:
        await self.page.push_route(f"/user/{username}")
