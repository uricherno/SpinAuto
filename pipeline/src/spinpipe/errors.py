"""Stable error codes with user-facing messages in Rioplatense Spanish."""
from __future__ import annotations


class SpinError(Exception):
    """A pipeline failure the end user can act on (re-record, etc.)."""

    def __init__(self, code: str, message: str, tips: list[str] | None = None):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.tips = tips or []

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "tips": self.tips}


GENERIC_TIPS = [
    "Grabá con el celular en horizontal o vertical, pero sin cambiar de orientación a mitad de camino.",
    "Caminá despacio y parejo, con el celular a la altura del pecho.",
    "Dale la vuelta completa al auto y volvé al punto de partida.",
]


def video_unreadable() -> SpinError:
    return SpinError(
        "VIDEO_UNREADABLE",
        "No pudimos leer el video. Puede estar dañado o en un formato que no soportamos.",
        ["Probá grabarlo de nuevo con la cámara del celular y subilo en MP4 o MOV."],
    )


def video_too_short(seconds: float, minimum: float) -> SpinError:
    return SpinError(
        "VIDEO_TOO_SHORT",
        f"El video dura {seconds:.0f} segundos y necesitamos al menos {minimum:.0f}.",
        ["Caminá más despacio para que la vuelta completa lleve entre 1 y 2 minutos."] + GENERIC_TIPS[2:],
    )


def video_too_long(seconds: float, maximum: float) -> SpinError:
    return SpinError(
        "VIDEO_TOO_LONG",
        f"El video dura {seconds:.0f} segundos y el máximo es {maximum:.0f}.",
        ["Grabá solo la vuelta alrededor del auto, sin partes de más al principio o al final."],
    )


def resolution_too_low(width: int, height: int, minimum: int) -> SpinError:
    return SpinError(
        "RESOLUTION_TOO_LOW",
        f"El video es de {width}x{height}, muy chico para generar un buen resultado.",
        [f"Grabá con una resolución de al menos {minimum}p (Full HD es lo ideal)."],
    )
