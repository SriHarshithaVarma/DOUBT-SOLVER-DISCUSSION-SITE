import os
from flask import Flask
from config import Config
from extensions import db, mail, login_manager, serializer,init_extensions
from itsdangerous import URLSafeTimedSerializer

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    init_extensions(app)
 
    from routes.auth import auth_bp
    from routes.main import main_bp
    from routes.posts import posts_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(posts_bp)

    return app

 
app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

 