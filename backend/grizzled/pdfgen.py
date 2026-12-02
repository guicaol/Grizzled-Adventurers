"""PDF das fichas: um template Jinja2 (A4 por personagem) convertido pelo WeasyPrint na hora do download."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

PASTA = Path(__file__).parent / "templates"
_env = Environment(loader=FileSystemLoader(PASTA), autoescape=select_autoescape(["html"]))
MODOS = ("completo", "resumido")  # nunca diminui a letra: só corta o texto da história


def _html(paginas: list[tuple[dict[str, Any], str]], titulo: str) -> str:
    css = (PASTA / "ficha.css").read_text(encoding="utf-8")
    return _env.get_template("documento.html").render(paginas=paginas, titulo=titulo, css=css)


def _renderizar(html: str):  # noqa: ANN202
    from weasyprint import HTML
    return HTML(string=html).render()


def escolher_modo(p: dict[str, Any]) -> str:
    """Usa a história completa se couber numa página; senão só títulos e respostas."""
    for modo in MODOS:
        if len(_renderizar(_html([(p, modo)], p["nome_personagem"])).pages) <= 1:
            return modo
    return MODOS[-1]


def gerar_pdf(personagens: list[dict[str, Any]], titulo: str) -> bytes:
    paginas = [(p, escolher_modo(p)) for p in personagens]
    return _renderizar(_html(paginas, titulo)).write_pdf()


def nome_arquivo(texto: str, padrao: str = "personagem") -> str:
    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    return s or padrao
