"""Tratamento das fotos enviadas: confere o formato, reduz o tamanho e limpa os metadados.

Toda foto é reaberta e salva de novo pelo Pillow. Assim só entra imagem de verdade (um
arquivo disfarçado de .jpg é recusado), o GPS e outros dados EXIF do celular não vão para
o site e uma foto de 12 MB vira algumas centenas de KB.
"""

import io
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from PIL import Image as PILImage
from PIL import ImageOps

MAX_SIDE = 1920  # lado maior, em pixels: nítido em telas grandes, leve no celular
QUALITY = 82
ALLOWED_FORMATS = ("JPEG", "PNG", "WEBP")
# Recusa "bombas" de descompressão antes de abrir os pixels. O JPEG já abre reduzido; os outros
# formatos ocupam a memória inteira.
MAX_JPEG_PIXELS = 60_000_000
MAX_PIXELS = 20_000_000

# Uma imagem por vez, fora da fila de pedidos: o site não trava nem soma gigabytes de memória.
worker = ThreadPoolExecutor(1, thread_name_prefix="imagem")


class InvalidImage(ValueError):
    pass


@dataclass(frozen=True)
class ProcessedImage:
    data: bytes
    content_type: str
    width: int
    height: int


def process_upload(raw: bytes) -> ProcessedImage:
    try:
        with PILImage.open(io.BytesIO(raw), formats=ALLOWED_FORMATS) as source:
            is_jpeg = source.format in ("JPEG", "MPO")  # MPO: o JPEG duplo de alguns celulares
            if source.width * source.height > (MAX_JPEG_PIXELS if is_jpeg else MAX_PIXELS):
                raise InvalidImage("Esta foto tem resolução alta demais. Envie uma versão menor.")
            source.thumbnail((MAX_SIDE, MAX_SIDE), PILImage.Resampling.LANCZOS)
            image = ImageOps.exif_transpose(source)  # foto de celular "deitada" fica em pé
            keeps_transparency = image.mode in ("RGBA", "LA") or "transparency" in image.info
            output = io.BytesIO()
            if keeps_transparency:
                image = image.convert("RGBA")
                image.save(output, "WEBP", quality=QUALITY, method=4)
                content_type = "image/webp"
            else:
                image = image.convert("RGB")
                image.save(output, "JPEG", quality=QUALITY, optimize=True, progressive=True)
                content_type = "image/jpeg"
    except InvalidImage:
        raise
    except Exception as exc:  # arquivo adulterado faz o Pillow lançar qualquer tipo de erro
        raise InvalidImage("Não foi possível ler esta imagem. Envie um JPG, PNG ou WebP.") from exc
    return ProcessedImage(output.getvalue(), content_type, image.width, image.height)
