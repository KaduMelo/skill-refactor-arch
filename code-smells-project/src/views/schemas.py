"""Validação declarativa de payload.

Uma declaração por recurso, reutilizada em create e update — antes as mesmas
regras estavam escritas duas vezes por recurso, e já haviam divergido
(a validação de categoria existia no POST e não no PUT).
"""
from ..errors import ValidationError
from ..models.entities import (
    CATEGORIAS_VALIDAS,
    CATEGORIA_PADRAO,
    NOME_PRODUTO_MAX,
    NOME_PRODUTO_MIN,
)


def _payload(dados) -> dict:
    if not isinstance(dados, dict) or not dados:
        raise ValidationError("Dados inválidos")
    return dados


def produto_schema(dados) -> dict:
    """Valida um produto na mesma ordem e com as mesmas mensagens do código legado."""
    dados = _payload(dados)

    for campo, mensagem in (
        ("nome", "Nome é obrigatório"),
        ("preco", "Preço é obrigatório"),
        ("estoque", "Estoque é obrigatório"),
    ):
        if campo not in dados:
            raise ValidationError(mensagem)

    nome = dados["nome"]
    descricao = dados.get("descricao", "")
    categoria = dados.get("categoria", CATEGORIA_PADRAO)

    try:
        preco = float(dados["preco"])
        estoque = int(dados["estoque"])
    except (TypeError, ValueError) as exc:
        raise ValidationError("Preço e estoque devem ser numéricos") from exc

    if preco < 0:
        raise ValidationError("Preço não pode ser negativo")
    if estoque < 0:
        raise ValidationError("Estoque não pode ser negativo")
    if not isinstance(nome, str) or len(nome) < NOME_PRODUTO_MIN:
        raise ValidationError("Nome muito curto")
    if len(nome) > NOME_PRODUTO_MAX:
        raise ValidationError("Nome muito longo")
    if categoria not in CATEGORIAS_VALIDAS:
        raise ValidationError(f"Categoria inválida. Válidas: {list(CATEGORIAS_VALIDAS)}")

    return {
        "nome": nome,
        "descricao": descricao,
        "preco": preco,
        "estoque": estoque,
        "categoria": categoria,
    }


def usuario_schema(dados) -> dict:
    dados = _payload(dados)

    nome = dados.get("nome", "")
    email = dados.get("email", "")
    senha = dados.get("senha", "")

    if not nome or not email or not senha:
        raise ValidationError("Nome, email e senha são obrigatórios")
    if "@" not in email or "." not in email.split("@")[-1]:
        raise ValidationError("E-mail inválido")

    return {"nome": nome, "email": email, "senha": senha}


def login_schema(dados) -> dict:
    dados = _payload(dados)
    email = dados.get("email", "")
    senha = dados.get("senha", "")
    if not email or not senha:
        raise ValidationError("Email e senha são obrigatórios")
    return {"email": email, "senha": senha}


def pedido_schema(dados) -> dict:
    dados = _payload(dados)

    usuario_id = dados.get("usuario_id")
    itens = dados.get("itens", [])

    if not usuario_id:
        raise ValidationError("Usuario ID é obrigatório")
    if not itens:
        raise ValidationError("Pedido deve ter pelo menos 1 item")
    if not isinstance(itens, list):
        raise ValidationError("Itens deve ser uma lista")

    itens_validados = []
    for item in itens:
        if not isinstance(item, dict) or "produto_id" not in item or "quantidade" not in item:
            raise ValidationError("Cada item precisa de produto_id e quantidade")
        try:
            produto_id = int(item["produto_id"])
            quantidade = int(item["quantidade"])
        except (TypeError, ValueError) as exc:
            raise ValidationError("produto_id e quantidade devem ser numéricos") from exc
        if quantidade < 1:
            raise ValidationError("Quantidade deve ser maior que zero")
        itens_validados.append({"produto_id": produto_id, "quantidade": quantidade})

    return {"usuario_id": usuario_id, "itens": itens_validados}


def status_pedido_schema(dados) -> str:
    dados = _payload(dados)
    return dados.get("status", "")


def parse_preco(valor: str | None, campo: str) -> float | None:
    if valor in (None, ""):
        return None
    try:
        return float(valor)
    except ValueError as exc:
        raise ValidationError(f"{campo} deve ser numérico") from exc
