def _token(api, persona: dict) -> str:
    respuesta = api.post(
        "/api/auth/login",
        json={"identifier": persona["username"], "password": persona["password"]},
    )
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["access_token"]

def test_la_conversacion_desde_el_perfil_funciona(recorrido):
    resultado = recorrido("chat")

    pasos = [paso["nombre"] for paso in resultado["pasos"]]
    assert pasos == [
        "Ana y Beto crean sus cuentas",
        "Beto abre el chat desde el perfil de Ana",
        "Un mensaje vacio no se envia",
        "Beto le escribe a Ana",
        "Ana ve el mensaje sin leer en Mensajes",
        "Ana abre el chat y responde",
        "Al volver a Mensajes ya no hay nada sin leer",
        "Beto ve la respuesta y borra el chat desde el perfil de Ana",
    ]
    assert all(paso["estado"] == "ok" for paso in resultado["pasos"])

def test_el_chat_quedo_borrado_para_los_dos(recorrido, api):
    datos = recorrido("chat")["datos"]

    for persona in (datos["ana"], datos["beto"]):
        api.headers["Authorization"] = f"Bearer {_token(api, persona)}"

        assert api.get("/api/chats").json() == []
        assert api.get(f"/api/chats/{datos['chat_id']}").status_code == 404

def test_despues_de_borrar_volvio_al_perfil_y_no_a_mensajes(recorrido):
    resultado = recorrido("chat")
    rutas = resultado["rutas"]
    ana = resultado["datos"]["ana"]["username"]

    assert rutas[-1] == f"/user/{ana}", f"Fui por {rutas}"
