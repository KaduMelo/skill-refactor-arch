"""Entidades do domínio e as regras que pertencem a elas.

Cada `from_row` é o único mapeamento linha→objeto do sistema — antes existiam
três cópias do mapeamento de produto e duas do de usuário.
"""
import sqlite3
from dataclasses import dataclass, field

CATEGORIAS_VALIDAS: tuple[str, ...] = (
    "informatica",
    "moveis",
    "vestuario",
    "geral",
    "eletronicos",
    "livros",
)

STATUS_PEDIDO: tuple[str, ...] = (
    "pendente",
    "aprovado",
    "enviado",
    "entregue",
    "cancelado",
)

CATEGORIA_PADRAO = "geral"
STATUS_PEDIDO_INICIAL = "pendente"

NOME_PRODUTO_MIN = 2
NOME_PRODUTO_MAX = 200


@dataclass(frozen=True)
class Produto:
    id: int
    nome: str
    descricao: str | None
    preco: float
    estoque: int
    categoria: str | None
    ativo: int
    criado_em: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Produto":
        return cls(
            id=row["id"],
            nome=row["nome"],
            descricao=row["descricao"],
            preco=row["preco"],
            estoque=row["estoque"],
            categoria=row["categoria"],
            ativo=row["ativo"],
            criado_em=row["criado_em"],
        )

    def tem_estoque_para(self, quantidade: int) -> bool:
        return self.estoque >= quantidade

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "nome": self.nome,
            "descricao": self.descricao,
            "preco": self.preco,
            "estoque": self.estoque,
            "categoria": self.categoria,
            "ativo": self.ativo,
            "criado_em": self.criado_em,
        }


@dataclass(frozen=True)
class Usuario:
    id: int
    nome: str
    email: str
    tipo: str
    criado_em: str
    senha_hash: str = field(default="", repr=False)

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Usuario":
        return cls(
            id=row["id"],
            nome=row["nome"],
            email=row["email"],
            tipo=row["tipo"],
            criado_em=row["criado_em"],
            senha_hash=row["senha"],
        )

    @property
    def is_admin(self) -> bool:
        return self.tipo == "admin"

    def to_dict(self) -> dict:
        """Allowlist de campos públicos.

        `senha_hash` fica deliberadamente de fora: uma coluna nova só vira
        pública se alguém a acrescentar aqui de propósito.
        """
        return {
            "id": self.id,
            "nome": self.nome,
            "email": self.email,
            "tipo": self.tipo,
            "criado_em": self.criado_em,
        }

    def to_session_dict(self) -> dict:
        """Corpo devolvido no login — subconjunto do público, sem `criado_em`."""
        return {"id": self.id, "nome": self.nome, "email": self.email, "tipo": self.tipo}


@dataclass(frozen=True)
class ItemPedido:
    produto_id: int
    quantidade: int
    preco_unitario: float
    produto_nome: str | None = None

    def to_dict(self) -> dict:
        return {
            "produto_id": self.produto_id,
            "produto_nome": self.produto_nome,
            "quantidade": self.quantidade,
            "preco_unitario": self.preco_unitario,
        }

    @property
    def subtotal(self) -> float:
        return self.preco_unitario * self.quantidade


@dataclass(frozen=True)
class Pedido:
    id: int
    usuario_id: int
    status: str
    total: float
    criado_em: str
    itens: tuple[ItemPedido, ...] = ()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "usuario_id": self.usuario_id,
            "status": self.status,
            "total": self.total,
            "criado_em": self.criado_em,
            "itens": [item.to_dict() for item in self.itens],
        }
