"""Notificações por e-mail.

Este serviço existia com 48 linhas e **nunca era importado por ninguém**. Além
disso construía sua própria conexão SMTP com host, usuário e senha literais no
construtor — não havia costura para um dublê, então testar `send_email` abria
uma conexão real com o Gmail.

Agora as credenciais vêm da configuração e o cliente SMTP é injetado. Quando o
SMTP não está configurado, o serviço registra a notificação e não tenta enviar
— comportamento adequado para desenvolvimento.
"""
import smtplib

from models.constants import now_utc


class SmtpClient:
    """Adaptador fino sobre smtplib — o ponto de substituição em testes."""

    def __init__(self, host: str, port: int, user: str, password: str):
        self._host = host
        self._port = port
        self._user = user
        self._password = password

    def send(self, to: str, subject: str, body: str) -> None:
        with smtplib.SMTP(self._host, self._port) as server:
            server.starttls()
            server.login(self._user, self._password)
            server.sendmail(self._user, to, f"Subject: {subject}\n\n{body}")


class NotificationService:
    def __init__(self, client: SmtpClient | None, logger):
        self._client = client
        self._logger = logger
        self._notifications: list[dict] = []

    def notify_task_assigned(self, user, task) -> None:
        self._send(
            user,
            subject=f"Nova task atribuída: {task.title}",
            body=(
                f"Olá {user.name},\n\nA task '{task.title}' foi atribuída a você.\n\n"
                f"Prioridade: {task.priority}\nStatus: {task.status}"
            ),
            kind="task_assigned",
            task=task,
        )

    def notify_task_overdue(self, user, task) -> None:
        self._send(
            user,
            subject=f"Task atrasada: {task.title}",
            body=(
                f"Olá {user.name},\n\nA task '{task.title}' está atrasada!\n\n"
                f"Data limite: {task.due_date}"
            ),
            kind="task_overdue",
            task=task,
        )

    def get_notifications(self, user_id: int) -> list[dict]:
        return [n for n in self._notifications if n["user_id"] == user_id]

    def _send(self, user, subject: str, body: str, kind: str, task) -> None:
        self._notifications.append(
            {
                "type": kind,
                "user_id": user.id,
                "task_id": task.id,
                "timestamp": now_utc(),
            }
        )

        if self._client is None:
            self._logger.info(
                "notificação registrada (SMTP não configurado)",
                extra={"type": kind, "user_id": user.id, "task_id": task.id},
            )
            return

        try:
            self._client.send(user.email, subject, body)
            self._logger.info("e-mail enviado", extra={"type": kind, "user_id": user.id})
        except OSError as exc:
            # Falha de envio não pode derrubar a operação de negócio, mas
            # precisa ser registrada com o motivo — antes virava um print.
            self._logger.error("falha ao enviar e-mail: %s", exc, exc_info=True)
