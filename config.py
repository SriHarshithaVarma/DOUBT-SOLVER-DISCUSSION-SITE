import os
class Config:
    SECRET_KEY = "write_secret_key"

 
    SQLALCHEMY_DATABASE_URI = "mysql+pymysql://host:password@localhost/dbname"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
 
    MAIL_SERVER = "smtp.gmail.com"
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = "example@gmail.com"
    MAIL_PASSWORD = "password"
    MAIL_DEFAULT_SENDER = "example@gmail.com"
 
    UPLOAD_FOLDER = "static/uploads"
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)  