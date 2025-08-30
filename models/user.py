from flask_login import UserMixin
from sqlalchemy import text
from extensions import db, login_manager


class User(UserMixin):
    def __init__(self, id, username):
        self.id = id
        self.username = username


@login_manager.user_loader
def load_user(user_id):
    with db.engine.connect() as conn:
        result = conn.execute(
            text("SELECT id, username FROM users WHERE id=:id"),
            {"id": user_id}
        ).fetchone()
        if result:
            return User(result[0], result[1])
        return None
