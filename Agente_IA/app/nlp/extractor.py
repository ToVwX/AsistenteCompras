"""Extraccion de requisitos de compra con expresiones regulares y listas de terminos.

No usa el LLM: todo se resuelve con reglas para que el resultado sea explicable y
reproducible. Las claves canonicas (categoria, conexion, plataforma, caracteristicas)
son las mismas que usa el contrato de tools acordado con el servidor MCP.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field


def normalizar(texto: str) -> str:
    """Minusculas y sin acentos, para comparar contra las listas."""
    descompuesto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


# Cada entrada: valor canonico -> patrones (regex sobre texto normalizado).
CATEGORIAS: dict[str, tuple[str, ...]] = {
    "audifonos": (r"audifonos?", r"auriculares?", r"headsets?", r"diademas?", r"cascos?",
                  r"headphones", r"earbuds"),
    "teclado": (r"teclados?", r"keyboards?"),
    "mouse": (r"mouses?", r"ratone?s?", r"ratones"),
    "monitor": (r"monitore?s?", r"pantallas?", r"displays?"),
    "webcam": (r"webcams?", r"camaras? web", r"camaras? para (?:pc|computadora|laptop)"),
    "microfono": (r"microfonos?", r"mic"),
    "control": (r"controle?s?(?! de volumen)", r"gamepads?", r"mandos?", r"joysticks?"),
    "bocinas": (r"bocinas?", r"altavoz", r"altavoces", r"parlantes?", r"speakers?",
                r"barras? de sonido"),
}

MARCAS = (
    "logitech", "razer", "hyperx", "corsair", "steelseries", "redragon", "asus", "msi",
    "samsung", "lg", "sony", "microsoft", "jbl", "keychron", "dell", "acer", "shure",
    "fifine", "8bitdo", "nintendo", "xiaomi", "lenovo", "hp", "apple",
)

CONEXIONES: dict[str, tuple[str, ...]] = {
    "bluetooth": (r"bluetooth", r"\bbt\b"),
    "inalambrico": (r"inalambric[oa]s?", r"wireless", r"sin cables?", r"2[.,]4\s*ghz",
                    r"dongle", r"receptor usb"),
    "cable": (r"con cable", r"\balambric[oa]s?",r"cableado", r"\bcableada\b"),
    "usb": (r"usb(?:[- ]?[ac])?",),
    "3.5mm": (r"3[.,]5\s*mm", r"\bjack\b", r"\baux\b"),
}

USOS: dict[str, tuple[str, ...]] = {
    "gaming": (r"jugar", r"gam(?:er|ing)", r"videojuegos?", r"\bjuegos?\b", r"\bfps\b",
               r"competitiv[oa]", r"esports?"),
    "oficina": (r"oficina", r"trabaj(?:ar|o)", r"home office"),
    "programacion": (r"programa(?:r|cion|dor)", r"codigo", r"desarroll(?:o|ar)"),
    "streaming": (r"stream(?:ing|er|ear)?", r"twitch", r"transmitir", r"podcast"),
    "musica": (r"musica", r"canciones", r"spotify"),
    "estudio": (r"estudi(?:ar|o|ante)", r"clases", r"escuela", r"universidad", r"tareas"),
    "diseno": (r"diseno", r"edicion", r"editar", r"fotografia", r"dibujo"),
    "videollamadas": (r"videollamadas?", r"zoom", r"reuniones", r"\bmeet\b", r"\bteams\b"),
}

PLATAFORMAS: dict[str, tuple[str, ...]] = {
    "xbox": (r"xbox(?: one| series [sx])?",),
    "playstation": (r"playstation(?: [45])?", r"\bps[45]\b"),
    "switch": (r"nintendo(?: switch)?", r"\bswitch(?: oled| 2)?\b(?!es)"),
    "pc": (r"\bpc\b", r"computadora", r"laptop", r"portatil", r"windows", r"ordenador"),
    "mac": (r"\bmac(?:book)?\b", r"macos"),
    "celular": (r"celular", r"telefono", r"\bmovil\b", r"android", r"iphone", r"tablet"),
}

CARACTERISTICAS: dict[str, tuple[str, ...]] = {
    "rgb": (r"\brgb\b", r"retroilumina(?:do|da|cion)", r"luces"),
    "mecanico": (r"mecanic[oa]s?",),
    "silencioso": (r"silencios[oa]s?", r"que no haga ruido", r"sin ruido"),
    "ergonomico": (r"ergonomic[oa]s?", r"ergonomia"),
    "ligero": (r"liger[oa]s?", r"livian[oa]s?", r"poco peso"),
    "comodo": (r"comod[oa]s?", r"comodidad"),
    "cancelacion_ruido": (r"cancelacion (?:activa )?de ruido", r"\banc\b"),
    "microfono": (r"con microfono", r"con mic\b", r"microfono integrado"),
    "alta_tasa_refresco": (r"\b(?:120|144|165|170|180|240|360)\s*hz\b", r"alta tasa de refresco"),
    "4k": (r"\b4k\b", r"\buhd\b"),
    "1440p": (r"\b1440p\b", r"\b2k\b", r"\bqhd\b"),
    "1080p": (r"\b1080p\b", r"full ?hd"),
    "programable": (r"programables?", r"macros?"),
    "compacto": (r"compact[oa]s?", r"\btkl\b", r"\b6[05]\s*%"),
    "bateria_larga": (r"bateria (?:larga|que dure|duradera)", r"mucha bateria"),
}

# Palabras que, justo antes de una caracteristica, la convierten en exclusion o la anulan.
_EXCLUSION = re.compile(
    r"(?:\bsin\b|\bno (?:quiero|necesito|me gusta|me gustan)\b|\bque no tenga\b|\bnada de\b)"
    r"[\w\s]{0,15}$"
)
_INDIFERENCIA = re.compile(r"no me importa[\w\s]{0,25}$")

_NUM = r"(\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?)\s*(k\b|mil\b)?"
_NO_ES_DINERO = r"(?!\s*(?:hz|ghz|mm|p\b|dpi|%|pulgadas|\"|gb|tb|ms|w\b|horas|anos|meses))"
_PREFIJO_MAX = (
    r"(?:menos de|maximo(?: de)?|max\.?|hasta|no mas de|que no pase de|no pase de|tope de|"
    r"presupuesto(?: maximo)?(?: es)?(?: de)?(?: unos)?|tengo(?: unos)?|por debajo de|"
    r"alrededor de|como de|unos|a lo mucho|limite de|gastar)"
)
_PREFIJO_MIN = r"(?:mas de|minimo(?: de)?|desde|arriba de|por encima de)"
_RANGO = re.compile(rf"entre\s*\$?\s*{_NUM}{_NO_ES_DINERO}\s*(?:y|a|-)\s*\$?\s*{_NUM}")
_MAXIMO = re.compile(rf"{_PREFIJO_MAX}\s*\$?\s*{_NUM}{_NO_ES_DINERO}")
_MINIMO = re.compile(rf"{_PREFIJO_MIN}\s*\$?\s*{_NUM}{_NO_ES_DINERO}")
_MONEDA = re.compile(rf"(?:\$\s*{_NUM})|(?:{_NUM}\s*(?:pesos|mxn|varos|baros))")

_VERBO_COMPARAR = re.compile(
    r"(?:compar(?:a|ar|ame|en)|diferencias? entre|que es mejor|cual es mejor)\s+(?:el |la |los |las )?"
)
_SEPARADOR_NOMBRES = re.compile(
    r"\s+(?:vs\.?|versus|contra|con|y|o)\s+(?:el |la |los |las )?", re.IGNORECASE
)
_FIN_NOMBRE = re.compile(r"[?¿!,;:]|(?<!vs)\.(?:\s|$)|\s(?:cual|para|que|en|por favor)\b")


@dataclass
class Requisitos:
    categoria: str | None = None
    presupuesto_min: float | None = None
    presupuesto_max: float | None = None
    # True cuando el tope no admite margen (p. ej. "uno mas barato que esos").
    presupuesto_estricto: bool = False
    marcas: list[str] = field(default_factory=list)
    conexion: list[str] = field(default_factory=list)
    plataforma: str | None = None
    usos: list[str] = field(default_factory=list)
    caracteristicas: list[str] = field(default_factory=list)
    caracteristicas_excluidas: list[str] = field(default_factory=list)
    productos_mencionados: list[str] = field(default_factory=list)

    def a_dict(self) -> dict:
        return asdict(self)

    def vacio(self) -> bool:
        return not any(self.a_dict().values())

    def combinar_con(self, anterior: "Requisitos") -> "Requisitos":
        """Completa los campos que faltan con los de la peticion anterior (seguimientos)."""
        combinado = Requisitos(**self.a_dict())
        for campo, valor in anterior.a_dict().items():
            if campo in ("productos_mencionados", "presupuesto_estricto"):
                continue
            if not getattr(combinado, campo):
                setattr(combinado, campo, valor)
        return combinado


def _primer_match(texto: str, patrones: tuple[str, ...]) -> re.Match | None:
    encontrados = [m for p in patrones if (m := re.search(p, texto))]
    return min(encontrados, key=lambda m: m.start()) if encontrados else None


def _a_numero(cifra: str, multiplicador: str | None) -> float:
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", cifra):
        valor = float(re.sub(r"[.,]", "", cifra))
    else:
        valor = float(cifra.replace(",", "."))
    if multiplicador in ("k", "mil"):
        valor *= 1000
    return valor


def extraer_categoria(texto: str) -> str | None:
    """La categoria mencionada primero gana: 'audifonos con microfono' -> audifonos."""
    mejor: tuple[int, str] | None = None
    for categoria, patrones in CATEGORIAS.items():
        match = _primer_match(texto, tuple(rf"\b{p}\b" for p in patrones))
        if match and (mejor is None or match.start() < mejor[0]):
            mejor = (match.start(), categoria)
    return mejor[1] if mejor else None


def extraer_presupuesto(texto: str) -> tuple[float | None, float | None]:
    if match := _RANGO.search(texto):
        bajo = _a_numero(match.group(1), match.group(2))
        alto = _a_numero(match.group(3), match.group(4) or match.group(2))
        return min(bajo, alto), max(bajo, alto)

    minimo = maximo = None
    if match := _MAXIMO.search(texto):
        maximo = _a_numero(match.group(1), match.group(2))
    if match := _MINIMO.search(texto):
        minimo = _a_numero(match.group(1), match.group(2))
    if maximo is None and minimo is None and (match := _MONEDA.search(texto)):
        cifra, mult = (match.group(1), match.group(2)) if match.group(1) else match.group(3, 4)
        maximo = _a_numero(cifra, mult)
    return minimo, maximo


def extraer_marcas(texto: str) -> list[str]:
    return [marca for marca in MARCAS if re.search(rf"\b{re.escape(marca)}\b", texto)]


def _valores_presentes(texto: str, tabla: dict[str, tuple[str, ...]]) -> list[str]:
    return [valor for valor, patrones in tabla.items() if _primer_match(texto, patrones)]


def extraer_conexion(texto: str) -> list[str]:
    conexiones = _valores_presentes(texto, CONEXIONES)
    if "bluetooth" in conexiones and "inalambrico" not in conexiones:
        conexiones.append("inalambrico")
    return conexiones


def extraer_plataforma(texto: str, categoria: str | None) -> str | None:
    """Devuelve la plataforma mencionada primero.

    'switch' en un teclado casi siempre es el interruptor de la tecla, no la consola.
    """
    mejor: tuple[int, str] | None = None
    for plataforma, patrones in PLATAFORMAS.items():
        match = _primer_match(texto, patrones)
        if not match:
            continue
        if plataforma == "switch" and categoria == "teclado" and "nintendo" not in texto:
            continue
        if mejor is None or match.start() < mejor[0]:
            mejor = (match.start(), plataforma)
    return mejor[1] if mejor else None


def extraer_caracteristicas(texto: str, categoria: str | None) -> tuple[list[str], list[str]]:
    deseadas: list[str] = []
    excluidas: list[str] = []
    for caracteristica, patrones in CARACTERISTICAS.items():
        if caracteristica == "microfono" and categoria == "microfono":
            continue
        for patron in patrones:
            for match in re.finditer(patron, texto):
                contexto = texto[max(0, match.start() - 40):match.start()]
                if _INDIFERENCIA.search(contexto):
                    continue
                destino = excluidas if _EXCLUSION.search(contexto) else deseadas
                if caracteristica not in destino:
                    destino.append(caracteristica)
    deseadas = [c for c in deseadas if c not in excluidas]
    return deseadas, excluidas


def extraer_productos_mencionados(texto_original: str) -> list[str]:
    """Nombres de modelos a comparar: 'compara el G305 con el G203' -> ['G305', 'G203']."""
    texto = texto_original.strip()
    match = _VERBO_COMPARAR.search(normalizar(texto))
    if match:
        texto = texto[match.end():]
    elif not re.search(r"\s(?:vs\.?|versus|contra)\s", texto, re.IGNORECASE):
        return []
    fin = _FIN_NOMBRE.search(normalizar(texto))
    if fin:
        texto = texto[:fin.start()]
    nombres = [n.strip(" \"'") for n in _SEPARADOR_NOMBRES.split(texto)]
    nombres = [n for n in nombres if n and len(n) > 1]
    # Solo tiene sentido comparar si hay al menos dos nombres.
    return nombres if len(nombres) >= 2 else []


def extraer_requisitos(peticion: str) -> Requisitos:
    texto = normalizar(peticion)
    categoria = extraer_categoria(texto)
    minimo, maximo = extraer_presupuesto(texto)
    deseadas, excluidas = extraer_caracteristicas(texto, categoria)
    return Requisitos(
        categoria=categoria,
        presupuesto_min=minimo,
        presupuesto_max=maximo,
        marcas=extraer_marcas(texto),
        conexion=extraer_conexion(texto),
        plataforma=extraer_plataforma(texto, categoria),
        usos=_valores_presentes(texto, USOS),
        caracteristicas=deseadas,
        caracteristicas_excluidas=excluidas,
        productos_mencionados=extraer_productos_mencionados(peticion),
    )
