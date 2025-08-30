# flask/routes/auth.py
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask_mail import Message
from sqlalchemy import text
from models.user import User
from extensions import db, mail, serializer  
from itsdangerous import URLSafeTimedSerializer


auth_bp = Blueprint("auth", __name__)

@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form["email"].strip()
 
        with db.engine.connect() as conn:
            in_users = conn.execute(
                text("SELECT id FROM users WHERE email=:e"),
                {"e": email}
            ).fetchone()

            if in_users:
                flash("This email is already registered. Please login.", "danger")
                return redirect(url_for("auth.login"))
            
            exists = conn.execute(
                text("SELECT id, is_verified FROM pending_registrations WHERE email=:e"),
                {"e": email}
            ).fetchone()

        if exists:  
            flash("This email is already registered but not verified. Check your email.", "warning")
            return redirect(url_for("auth.check_email", email=email))

         
        token = serializer.dumps(email, salt="email-confirm")

        with db.engine.begin() as conn:
            conn.execute(
                text("INSERT INTO pending_registrations (email, token) VALUES (:e, :t )"),
                {"e": email, "t": token}
            )

         
        link = url_for("auth.verify_email", token=token, _external=True)
        msg = Message(
            subject="Confirm your email",
            recipients=[email]
        )
        msg.body = f"Click to verify your email: {link}"
        mail.send(msg)

        flash("We sent you a confirmation link. Please check your email.", "success")
        return redirect(url_for("auth.check_email", email=email))

    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identifier = request.form["username"]   
        password = request.form["password"]

        with db.engine.connect() as conn:
            user = conn.execute(
                text("SELECT id, username, email, password_hash FROM users WHERE username=:i OR email=:i"),
                {"i": identifier}
            ).fetchone()

        if user and check_password_hash(user.password_hash, password):
            login_user(User(user.id, user.username))
            flash("Logged in successfully.", "success")
            return redirect(url_for("main.index"))
        else:
            flash("Invalid username/email or password.", "danger")

    return render_template("login.html")

@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out.")
    return redirect(url_for("auth.login"))



@auth_bp.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        with db.engine.connect() as conn:
            user = conn.execute(
                text("SELECT id, email FROM users WHERE email=:e"),
                {"e": email}
            ).fetchone()

        if user:
            
            token = serializer.dumps(email, salt="password-reset")
            link = url_for("auth.reset_password", token=token, _external=True)
            msg = Message("Reset your password", recipients=[email])
            msg.body = f"Click this link to reset your password: {link}"
            mail.send(msg)

         
        flash("If an account with that email exists, a reset link has been sent.", "info")
        return redirect(url_for("auth.login"))

    return render_template("forgot_password.html")

@auth_bp.route("/reset_password/<token>", methods=["GET", "POST"])
def reset_password(token):
    try:
        email = serializer.loads(token, salt="password-reset", max_age=3600)
    except:
        flash("The reset link is invalid or expired.", "danger")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password")
        pw_hash = generate_password_hash(password)

        with db.engine.connect() as conn:
            conn.execute(
                text("UPDATE users SET password_hash=:p WHERE email=:e"),
                {"p": pw_hash, "e": email}
            )
            conn.commit()

        flash("Your password has been reset. Please login.", "success")
        return redirect(url_for("auth.login"))

    return render_template("reset_password.html", email=email)

@auth_bp.route("/check_email")
def check_email():
    email = request.args.get("email") 
    return render_template("check_email.html",email=email)

@auth_bp.route("/resend_verification/<email>")
def resend_verification(email):
    with db.engine.connect() as conn:
        user = conn.execute(
            text("SELECT id, is_verified FROM pending_registrations WHERE email=:e"),
            {"e": email}
        ).fetchone()

    if not user:
        flash("Email not found. Please register again.", "danger")
        return redirect(url_for("auth.register"))

    if user.is_verified:
        flash("This email is already verified. Please login.", "info")
        return redirect(url_for("auth.login"))

     
    token = serializer.dumps(email, salt="email-confirm")
    link = url_for("auth.verify_email", token=token, _external=True)
    msg = Message("Confirm your email", recipients=[email])
    msg.body = f"Click to verify your email: {link}"
    mail.send(msg)

    flash("A new verification link has been sent.", "success")
    return redirect(url_for("auth.check_email", email=email))



@auth_bp.route("/verify/<token>", methods=["GET", "POST"])
def verify_email(token):
    try:
        email = serializer.loads(token, salt="email-confirm", max_age=3600)
    except:
        flash("The confirmation link is invalid or has expired.", "danger")
        return redirect(url_for("auth.register"))

    with db.engine.connect() as conn:
        
        user = conn.execute(
            text("SELECT id, username FROM users WHERE email=:e"),
            {"e": email}
        ).fetchone()

        if user:
            flash("Your account is already verified. Please login.", "info")
            return redirect(url_for("auth.login"))
        
        user = conn.execute(
            text("SELECT id, is_verified FROM pending_registrations WHERE email=:e"),
            {"e": email}
        ).fetchone()

    if not user:
        flash("Email not registered , Please register!", "danger")
        return redirect(url_for("auth.register"))

    if user.is_verified  :
        
        flash("Your account is already verified. Please login.", "info")
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        pw_hash = generate_password_hash(password)

        with db.engine.begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO users (email, username, password_hash, is_verified)
                    VALUES (:e, :u, :p, 1)
                """),
                {"e": email, "u": username, "p": pw_hash}
            )
            conn.execute(
                text("""DELETE FROM pending_registrations WHERE email=:e"""),
                {"e": email}
            )


        flash("Your account has been created! Please login.")
        return redirect(url_for("auth.login"))

    return render_template("set_credentials.html", email=email)

