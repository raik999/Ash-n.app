def _token(api, persona: dict) -> str:
    respuesta = api.post(
        "/api/auth/login",
        json={"identifier": persona["username"], "password": persona["password"]},
    )
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["access_token"]

def test_el_recorrido_del_inicio_completo_funciona(recorrido):
    resultado = recorrido("inicio")

    assert resultado["ok"] is True

    pasos = [paso["nombre"] for paso in resultado["pasos"]]
    assert pasos == [
        "Ana crea su cuenta y publica con #Pintor",
        "Ana cierra sesion y entra Beto",
        "Beto ve la obra de Ana en su inicio",
        "Beto entra a la pantalla de #Pintores desde el buscador",
        "Beto marca a Ana como usuario de su agrado",
        "Ana aparece en la lista de usuarios de su agrado",
        "Beto la quita desde la lista",
        "Beto la vuelve a marcar",
        "Ana entra y ve el aviso de agrado",
    ]
    assert all(paso["estado"] == "ok" for paso in resultado["pasos"])

def test_beto_llego_al_tag_desde_el_buscador(recorrido):
    rutas = recorrido("inicio")["rutas"]

    rutas_de_tag = [ruta for ruta in rutas if ruta.startswith("/tag/")]

    assert "/home" in rutas
    assert rutas_de_tag, f"Nunca se abrio la pantalla de un #.\nFui por {rutas}"
    assert rutas.index("/search") < rutas.index(rutas_de_tag[0])

def test_ana_quedo_como_usuario_del_agrado_de_beto(recorrido, api):
    datos = recorrido("inicio")["datos"]

    api.headers["Authorization"] = f"Bearer {_token(api, datos['beto'])}"
    agrados = api.get("/api/users/me/agrados").json()

    assert [persona["username"] for persona in agrados] == [datos["ana"]["username"]]

def test_marcarla_dos_veces_no_duplico_los_puntos(recorrido, api):
    datos = recorrido("inicio")["datos"]

    api.headers["Authorization"] = f"Bearer {_token(api, datos['beto'])}"
    intereses = {
        fila["tag"]["name"]: fila["puntos"]
        for fila in api.get("/api/feed/intereses").json()
    }

    assert intereses == {datos["especialidad"]: 1}

def test_ana_tiene_un_solo_aviso_de_agrado(recorrido, api):
    datos = recorrido("inicio")["datos"]

    api.headers["Authorization"] = f"Bearer {_token(api, datos['ana'])}"
    avisos = api.get("/api/notifications").json()["items"]
    de_agrado = [aviso for aviso in avisos if aviso["kind"] == "agrado"]

    assert len(de_agrado) == 1
    assert de_agrado[0]["user"]["username"] == datos["beto"]["username"]
