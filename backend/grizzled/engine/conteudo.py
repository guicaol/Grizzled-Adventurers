"""Schema e carregamento do conteúdo do livro (content/grizzled.json).

O motor de regras só interpreta efeitos; nenhuma regra de tabela fica no código.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

TIPOS_EFEITO = {
    "attr", "xp", "class", "skill", "skill_mod", "tactic", "save_bonus", "allies", "item",
    "luck", "note", "equipment_package", "spells", "permission",
    # estruturais / de entrada
    "choose", "free_text", "group", "choose_weapon", "choose_armor", "choose_spell", "weapon",
}
TIPOS_COM_ENTRADA = {"choose", "free_text", "choose_weapon", "choose_armor", "choose_spell"}
ATRIBUTOS = ["FOR", "DES", "CON", "INT", "SAB", "CAR"]

CAMINHO_PADRAO = Path(__file__).resolve().parents[2] / "content" / "grizzled.json"


class Efeito(BaseModel):
    model_config = ConfigDict(extra="allow")
    type: str
    id: Optional[str] = None  # preenchido ao carregar, só nos efeitos que pedem entrada

    @model_validator(mode="after")
    def _checa(self) -> "Efeito":
        if self.type not in TIPOS_EFEITO:
            raise ValueError(f"tipo de efeito desconhecido: {self.type}")
        extra = self.model_extra or {}
        if self.type == "attr":
            if extra.get("attr") not in ATRIBUTOS or not isinstance(extra.get("value"), int):
                raise ValueError("efeito attr inválido")
        if self.type == "class" and extra.get("value") not in ("guerreiro", "ladino", "mago"):
            raise ValueError("efeito class inválido")
        if self.type == "choose":
            if not isinstance(extra.get("count"), int) or not extra.get("options"):
                raise ValueError("choose precisa de count e options")
            extra["options"] = [Efeito.model_validate(o) if isinstance(o, dict) else o for o in extra["options"]]
            self.__pydantic_extra__["options"] = extra["options"]
        if self.type == "group":
            self.__pydantic_extra__["effects"] = [
                Efeito.model_validate(o) if isinstance(o, dict) else o for o in extra.get("effects", [])
            ]
        return self

    def get(self, chave: str, padrao: Any = None) -> Any:
        if chave in ("type", "id"):
            return getattr(self, chave)
        return (self.model_extra or {}).get(chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        v = self.get(chave, KeyError)
        if v is KeyError:
            raise KeyError(chave)
        return v


class Variante(BaseModel):
    id: str
    rotulo: Optional[str] = None
    effects: list[Efeito] = []


class Linha(BaseModel):
    roll: int
    title: str
    text: str
    variants: list[Variante]
    cross_effects: list[Efeito] = []


class Ficha(BaseModel):
    id: str
    nome: str
    dado: Literal["d6", "d8", "nenhum"]
    compartilhada_com: Optional[Literal["esquerda", "direita", "qualquer_outro"]] = None
    exclusiva: bool = False
    apenas_magos: bool = False
    pergunta_mestre: Optional[str] = None
    subtitulo: str = ""
    ordem: int
    linhas: list[Linha]

    def linha(self, roll: int) -> Optional[Linha]:
        return next((l for l in self.linhas if l.roll == roll), None)


class NivelClasse(BaseModel):
    nivel: int
    xp: int
    bba: int
    salv: dict[str, int]


class Classe(BaseModel):
    nome: str
    dado_vida: int
    iniciativa: int
    sorte: int
    armadura_max: int
    niveis: list[NivelClasse]
    habilidades: list[str] = []


class Faixa(BaseModel):
    min: int
    max: Optional[int] = None
    mod: int


class Arma(BaseModel):
    nome: str
    dado: str
    tipo: Literal["corpo", "distancia"]
    duas_maos: bool = False


class Conteudo(BaseModel):
    model_config = ConfigDict(extra="ignore")
    versao: int
    modificadores: list[Faixa]
    atributo_base: int
    atributo_aviso_acima: int
    atributos: list[dict[str, str]]
    fichas: list[Ficha]
    classes: dict[str, Classe]
    taticas: dict[str, dict[str, Any]]
    taticas_nivel: list[int]
    pericias_ladino_nivel: list[int]
    armaduras: dict[str, dict[str, Any]]
    escudos: dict[str, dict[str, Any]]
    armas: dict[str, Arma]
    familiar: dict[str, str] = {}

    @model_validator(mode="after")
    def _valida(self) -> "Conteudo":
        for f in self.fichas:
            esperado = {"d8": 8, "d6": 6}.get(f.dado)
            if esperado and len(f.linhas) != esperado:
                raise ValueError(f"ficha {f.id}: esperado {esperado} linhas, há {len(f.linhas)}")
            rolls = [l.roll for l in f.linhas]
            if len(set(rolls)) != len(rolls):
                raise ValueError(f"ficha {f.id}: rolls repetidos")
        pa = self.ficha("primeira_aventura")
        for l in pa.linhas:
            for v in l.variants:
                if not any(e.type == "class" for e in v.effects):
                    raise ValueError(f"primeira aventura {l.roll}/{v.id} não dá classe")
        _atribui_ids(self)
        return self

    def ficha(self, ficha_id: str) -> Ficha:
        for f in self.fichas:
            if f.id == ficha_id:
                return f
        raise KeyError(ficha_id)

    def lista_magias(self, tipo: str) -> list[str]:
        """Feitiços ("feitico") ou rituais ("ritual") de todos os guias de magia, sem repetir, em ordem alfabética."""
        chave = {"feitico": "spells", "ritual": "rituals"}[tipo]
        achados: set[str] = set()
        for f in self.fichas:
            for l in f.linhas:
                for v in l.variants:
                    for e in v.effects:
                        if e.type == "spells":
                            achados.update(e.get(chave, []))
        return sorted(achados)

    def tem_ficha(self, ficha_id: str) -> bool:
        return any(f.id == ficha_id for f in self.fichas)

    @property
    def fichas_mesa(self) -> list[Ficha]:
        return sorted((f for f in self.fichas if not f.exclusiva), key=lambda f: f.ordem)

    @property
    def fichas_exclusivas(self) -> list[Ficha]:
        return sorted((f for f in self.fichas if f.exclusiva), key=lambda f: f.ordem)

    def modificador(self, valor: int) -> int:
        for f in self.modificadores:
            if valor >= f.min and (f.max is None or valor <= f.max):
                return f.mod
        return self.modificadores[0].mod if valor < 1 else self.modificadores[-1].mod


def _atribui_ids(cont: Conteudo) -> None:
    def visita(efeitos: list[Efeito], prefixo: str) -> None:
        for i, e in enumerate(efeitos):
            caminho = f"{prefixo}.{i}"
            if e.type in TIPOS_COM_ENTRADA:
                e.id = caminho
            if e.type == "choose":
                visita(e.get("options"), caminho + "o")
            elif e.type == "group":
                visita(e.get("effects"), caminho + "g")

    for f in cont.fichas:
        for l in f.linhas:
            for v in l.variants:
                visita(v.effects, f"{f.id}.{l.roll}.{v.id}")
            visita(l.cross_effects, f"{f.id}.{l.roll}.x")


_cache: dict[str, Conteudo] = {}


def carregar_conteudo(caminho: Path | str | None = None) -> Conteudo:
    p = Path(caminho or CAMINHO_PADRAO)
    chave = str(p)
    if chave not in _cache:
        _cache[chave] = Conteudo.model_validate(json.loads(p.read_text(encoding="utf-8")))
    return _cache[chave]
