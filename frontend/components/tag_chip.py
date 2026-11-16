from __future__ import annotations
from typing import Any, Callable

import flet as ft

from style.responsive import duracion, pantalla
from style.theme import Colors, Motion, Radius, Space, TextSizes

def _chip_label(name: str, size: int = TextSizes.LABEL) -> ft.Text:
    return ft.Text(
        f"#{name}",
        size=pantalla().texto(size),
        color=Colors.TEXT_ON_DARK,
        weight=ft.FontWeight.W_500,
    )

def selectable_chip(
    tag: dict[str, Any],
    *,
    selected: bool,
    on_toggle: Callable[[dict[str, Any]], None],
) -> ft.Container:
    color = tag.get("color") or Colors.CHIP_FALLBACK

    return ft.Container(
        content=_chip_label(tag["name"]),
        bgcolor=color,
        opacity=0.45 if selected else 1.0,
        padding=ft.Padding.symmetric(horizontal=Space.MD, vertical=Space.XS + 2),
        border_radius=Radius.PILL,
        on_click=lambda e: on_toggle(tag),
        ink=True,
        tooltip=f"Tocar para {'quitar' if selected else 'agregar'}",
        animate_opacity=duracion(Motion.FAST),
    )

CIRCULO_LADO = 30
EQUIS_LADO = 14
SOLAPE = 6

def removable_chip(
    tag: dict[str, Any],
    *,
    on_remove: Callable[[dict[str, Any]], None],
) -> ft.Container:
    color = tag.get("color") or Colors.CHIP_FALLBACK

    return ft.Container(
        content=ft.Row(
            tight=True,
            spacing=0,
            controls=[
                ft.Container(
                    content=ft.Icon(
                        ft.Icons.CLOSE,
                        size=EQUIS_LADO,
                        color=Colors.BRAND_DARK,
                    ),
                    bgcolor=Colors.CHIP_FALLBACK,
                    width=CIRCULO_LADO,
                    height=CIRCULO_LADO,
                    border_radius=Radius.PILL,
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Container(
                    content=_chip_label(tag["name"]),
                    bgcolor=color,
                    padding=ft.Padding.symmetric(
                        horizontal=Space.MD, vertical=Space.XS + 2
                    ),
                    border_radius=Radius.PILL,
                    margin=ft.Margin.only(left=-SOLAPE),
                ),
            ],
        ),
        on_click=lambda e: on_remove(tag),
        ink=False,
        tooltip="Quitar esta especialidad",
    )

def display_chip(tag: dict[str, Any]) -> ft.Container:
    return ft.Container(
        content=_chip_label(tag["name"], size=TextSizes.SMALL + 1),
        bgcolor=tag.get("color") or Colors.CHIP_FALLBACK,
        padding=ft.Padding.symmetric(horizontal=Space.SM + 2, vertical=Space.XXS + 2),
        border_radius=Radius.PILL,
    )
