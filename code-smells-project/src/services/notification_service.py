"""Notificações de pedido.

Antes eram três `print` dentro do controller, que davam a impressão de que
e-mail/SMS/push eram enviados. Aqui o efeito continua sendo apenas log — mas
agora é log estruturado, isolado atrás de uma interface que pode ser trocada
por um provedor real sem tocar em controller nem em serviço de pedido.
"""
import logging


class NotificationService:
    def __init__(self, logger: logging.Logger):
        self._logger = logger

    def pedido_criado(self, pedido_id: int, usuario_id: int) -> None:
        self._logger.info(
            "notificação de pedido criado enfileirada",
            extra={"pedido_id": pedido_id, "usuario_id": usuario_id},
        )

    def status_alterado(self, pedido_id: int, status: str) -> None:
        self._logger.info(
            "notificação de mudança de status enfileirada",
            extra={"pedido_id": pedido_id, "status": status},
        )
