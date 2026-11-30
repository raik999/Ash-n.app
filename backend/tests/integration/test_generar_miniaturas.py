import importlib.util
import io

from pathlib import Path

import av
import pytest

from PIL import Image

from config.settings import settings
from services import storage_service

RUTA_DEL_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "generar_miniaturas.py"

def _cargar_script():
    spec = importlib.util.spec_from_file_location("generar_miniaturas", RUTA_DEL_SCRIPT)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo

def _foto(ancho: int = 600, alto: int = 400) -> bytes:
    salida = io.BytesIO()
    Image.new("RGB", (ancho, alto), (90, 140, 200)).save(salida, "PNG")
    return salida.getvalue()

def _video(ancho: int = 320, alto: int = 180) -> bytes:
    salida = io.BytesIO()
    with av.open(salida, mode="w", format="mp4") as contenedor:
        pista = contenedor.add_stream("mpeg4", rate=10)
        pista.width, pista.height, pista.pix_fmt = ancho, alto, "yuv420p"
        foto = Image.new("RGB", (ancho, alto), (30, 160, 90))
        for _ in range(20):
            for paquete in pista.encode(av.VideoFrame.from_image(foto)):
                contenedor.mux(paquete)
        for paquete in pista.encode():
            contenedor.mux(paquete)
    return salida.getvalue()

@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    settings.posts_dir.mkdir(parents=True, exist_ok=True)
    return settings.posts_dir

def test_crea_las_miniaturas_que_faltan(carpeta):
    script = _cargar_script()
    (carpeta / "1_foto.png").write_bytes(_foto())
    (carpeta / "2_clip.mp4").write_bytes(_video())

    creadas, ya_estaban, fallaron = script.procesar(carpeta, "publicaciones")

    assert (creadas, ya_estaban, fallaron) == (2, 0, 0)
    assert (carpeta / "1_foto_thumb.png").is_file()
    assert (carpeta / "2_clip_thumb.jpg").is_file()
    assert Image.open(carpeta / "2_clip_thumb.jpg").size == (320, 180)

def test_si_se_corre_otra_vez_no_repite_nada(carpeta):
    script = _cargar_script()
    (carpeta / "1_foto.png").write_bytes(_foto())
    (carpeta / "2_clip.mp4").write_bytes(_video())

    script.procesar(carpeta, "publicaciones")
    segunda = script.procesar(carpeta, "publicaciones")

    assert segunda == (0, 2, 0)
    assert not list(carpeta.glob("*_thumb_thumb*"))

def test_un_archivo_danado_se_cuenta_como_fallido_sin_dejar_basura(carpeta):
    script = _cargar_script()
    (carpeta / "3_roto.mp4").write_bytes(b"esto no es un video")
    (carpeta / "4_roto.jpg").write_bytes(b"esto tampoco es una foto")

    creadas, _, fallaron = script.procesar(carpeta, "publicaciones")

    assert creadas == 0
    assert fallaron == 2
    assert not list(carpeta.glob("*_thumb*"))

def test_ignora_los_archivos_que_no_son_fotos_ni_videos(carpeta):
    script = _cargar_script()
    (carpeta / "5_cancion.mp3").write_bytes(b"ID3 audio")
    (carpeta / "notas.txt").write_text("hola")

    assert script.procesar(carpeta, "publicaciones") == (0, 0, 0)

def test_una_carpeta_que_no_existe_se_salta(tmp_path, capsys):
    script = _cargar_script()

    resultado = script.procesar(tmp_path / "no_existe", "avatares")

    assert resultado == (0, 0, 0)
    assert "la carpeta no existe" in capsys.readouterr().out

def test_despues_del_script_la_api_entrega_la_vista_previa(autenticado, crear_borrador):
    script = _cargar_script()
    borrador = crear_borrador(autenticado, title="Video de antes")
    subido = autenticado.post(
        f"/api/posts/{borrador['id']}/files",
        files={"file": ("clip.mp4", _video(), "video/mp4")},
    ).json()

    original = settings.posts_dir / Path(subido["url"]).name
    storage_service.ruta_de_miniatura(original).unlink()

    antes = autenticado.get(f"/api/posts/{borrador['id']}").json()["files"][0]
    assert antes["thumb_url"] is None

    script.procesar(settings.posts_dir, "publicaciones")

    despues = autenticado.get(f"/api/posts/{borrador['id']}").json()["files"][0]
    assert despues["thumb_url"] == subido["thumb_url"]
    assert despues["aspect_ratio"] == round(320 / 180, 4)
