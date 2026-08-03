from database import db
from models.constants import DEFAULT_PRIORITY, DEFAULT_STATUS, TERMINAL_STATUSES, now_utc


class Task(db.Model):
    __tablename__ = 'tasks'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(50), default=DEFAULT_STATUS)
    priority = db.Column(db.Integer, default=DEFAULT_PRIORITY)
    # SET NULL: apagar uma categoria não pode deixar a task apontando para uma
    # linha inexistente, mas também não deve destruir a task.
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=True)
    category_id = db.Column(
        db.Integer, db.ForeignKey('categories.id', ondelete='SET NULL'), nullable=True
    )
    created_at = db.Column(db.DateTime, default=now_utc)
    updated_at = db.Column(db.DateTime, default=now_utc, onupdate=now_utc)
    due_date = db.Column(db.DateTime, nullable=True)
    tags = db.Column(db.String(500), nullable=True)

    user = db.relationship('User', backref='tasks')
    category = db.relationship('Category', backref='tasks')

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'status': self.status,
            'priority': self.priority,
            'user_id': self.user_id,
            'category_id': self.category_id,
            'created_at': str(self.created_at),
            'updated_at': str(self.updated_at),
            'due_date': str(self.due_date) if self.due_date else None,
            'tags': self.tags.split(',') if self.tags else [],
        }

    def is_overdue(self, now=None) -> bool:
        """Única implementação da regra de atraso.

        A mesma regra estava reescrita em seis lugares nos blueprints, sempre
        com quatro níveis de `if` — e este método, que já existia, nunca era
        chamado por ninguém.
        """
        if self.due_date is None or self.status in TERMINAL_STATUSES:
            return False
        return self.due_date < (now or now_utc())

    def to_dict_with_overdue(self, now=None) -> dict:
        data = self.to_dict()
        data['overdue'] = self.is_overdue(now)
        return data
