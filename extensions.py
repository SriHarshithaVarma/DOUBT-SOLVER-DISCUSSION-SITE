from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail
from flask_login import LoginManager
from itsdangerous import URLSafeTimedSerializer

db = SQLAlchemy()
mail = Mail()
login_manager = LoginManager()
login_manager.login_view = "login"
serializer = None   

def init_extensions(app):
    global serializer
    
    db.init_app(app)
    mail.init_app(app)
    login_manager.init_app(app)
    serializer = URLSafeTimedSerializer(app.config["SECRET_KEY"])