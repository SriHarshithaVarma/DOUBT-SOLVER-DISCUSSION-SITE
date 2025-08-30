from flask import Blueprint, render_template, request, redirect, url_for ,send_file ,current_app
from flask_login import login_required, current_user
from sqlalchemy import text
from werkzeug.utils import secure_filename
from extensions import db
from datatyp  import allowed_file 
import os ,io ,zipfile



main_bp = Blueprint("main", __name__)

@main_bp.route("/")
def index():
    if not current_user.is_authenticated:
        return render_template("login.html") 
    
    page = int(request.args.get("page", 1))
    per_page = 20   
    offset = (page - 1) * per_page

    with db.engine.connect() as conn:
        posts = conn.execute(text("""
            SELECT p.id, p.title, p.content, p.timestamp, p.positivevotes,p.negativevotes, u.username,v.vote_type AS user_vote ,v.saved ,
            (SELECT COUNT(*)  FROM post_files pf WHERE pf.post_id = p.id) AS file_count
            FROM posts p JOIN users u ON p.user_id = u.id 
            LEFT JOIN post_votes v ON p.id = v.post_id AND v.user_id = :uid WHERE p.parent_id IS NULL
            ORDER BY p.timestamp DESC  LIMIT :limit OFFSET :offset"""),
              {"limit": per_page, "offset": offset ,"uid" : current_user.id} ).fetchall()
        
        total_posts = conn.execute(
            text("SELECT COUNT(*) FROM posts WHERE parent_id IS NULL")
        ).scalar()
        
        

    total_pages = (total_posts + per_page - 1) // per_page
    start_item = offset + 1
    end_item = min(offset + per_page, total_posts)
    return render_template("index.html", posts=posts ,page=page, total_pages=total_pages ,
                        start_item=start_item , end_item=end_item ,  total_posts=total_posts )


@main_bp.route("/search")
def search():
    page = int(request.args.get("page", 1))
    per_page = 20
    offset = (page - 1) * per_page
    search_query = request.args.get("q", "").strip()

    if not search_query:
        return redirect(url_for("main.index"))

    with db.engine.connect() as conn:
        posts = conn.execute(
            text("""
                SELECT p.id, p.title, p.content, p.timestamp,p.positivevotes, p.negativevotes, u.username, v.vote_type AS user_vote ,v.saved ,
                       (SELECT COUNT(*) FROM post_files pf WHERE pf.post_id = p.id) AS file_count
                FROM posts p JOIN users u ON p.user_id = u.id
                LEFT JOIN post_votes v ON p.id = v.post_id AND v.user_id = :uid   
                WHERE p.parent_id IS NULL AND p.title LIKE :q OR p.content LIKE :q OR u.username LIKE :q
                ORDER BY p.timestamp DESC LIMIT :limit OFFSET :offset"""),
            {"q": f"%{search_query}%", "limit": per_page, "offset": offset ,"uid":current_user.id }
        ).fetchall()

        total_posts = conn.execute(
            text(""" 
                SELECT COUNT(*)
                FROM posts p
                JOIN users u ON p.user_id = u.id
                WHERE p.parent_id IS NULL AND p.title LIKE :q OR p.content LIKE :q OR u.username LIKE :q
            """),
            {"q": f"%{search_query}%"}
        ).scalar()

    total_pages = (total_posts + per_page - 1) // per_page
     
    start_item = offset + 1
    end_item = min(offset + per_page, total_posts)

    return render_template(
        "search.html",
        posts=posts,
        page=page,
        total_pages=total_pages,
        q=search_query,
        total_posts=total_posts,
        start_item=start_item,
        end_item=end_item
    )



@main_bp.route("/profile")
@login_required
def profile():
    page = int(request.args.get("page", 1))
    per_page = 20
    offset = (page - 1) * per_page
    search_query = request.args.get("q", "").strip()
    with db.engine.connect() as conn:
 
        user = conn.execute(
            text("SELECT id, username, email FROM users WHERE id=:uid"),
            {"uid": current_user.id}
        ).fetchone()


 
        saved_posts = conn.execute(
            text("""
                SELECT p.id, p.title, p.content, p.timestamp,p.positivevotes, p.negativevotes, u.username, v.vote_type AS user_vote ,v.saved ,
                       (SELECT COUNT(*) FROM post_files pf WHERE pf.post_id = p.id) AS file_count
                FROM posts p JOIN users u ON p.user_id = u.id
                LEFT JOIN post_votes v ON p.id = v.post_id AND v.user_id = :uid   
                WHERE v.user_id=:uid AND v.saved=1
                ORDER BY p.timestamp DESC LIMIT :limit OFFSET :offset"""),
            {  "limit": per_page, "offset": offset ,"uid":current_user.id }
        ).fetchall()

        total_posts = conn.execute(
    text("""
        SELECT COUNT(*) AS saved_count
        FROM post_votes
        WHERE user_id = :uid AND saved = 1"""),
        {"uid": current_user.id}).scalar()

    total_pages = (total_posts + per_page - 1) // per_page
     
    start_item = offset + 1
    end_item = min(offset + per_page, total_posts)
    return render_template("profile.html", user=user  , saved_posts=saved_posts , total_pages=total_pages ,start_item=start_item ,end_item=end_item)


# vote
@main_bp.route("/vote/<int:post_id>/<action>")
@login_required
def vote(post_id, action):
    uid = current_user.id
    next_page = request.args.get("next") or url_for("main.index")   

    with db.engine.connect() as conn:
 
        existing = conn.execute(
            text("SELECT vote_type FROM post_votes WHERE post_id=:pid AND user_id=:uid"),
            {"pid": post_id, "uid": uid}
        ).scalar()

        if existing == action:
             
            conn.execute(
                text("DELETE FROM post_votes WHERE post_id=:pid AND user_id=:uid"),
                {"pid": post_id, "uid": uid}
            )
        elif existing and existing != action:
 
            conn.execute(
                text("UPDATE post_votes SET vote_type=:new_vote WHERE post_id=:pid AND user_id=:uid"),
                {"new_vote": action, "pid": post_id, "uid": uid}
            )
        else:
 
            conn.execute(
                text("INSERT INTO post_votes (post_id, user_id, vote_type) VALUES (:pid, :uid, :vote)"),
                {"pid": post_id, "uid": uid, "vote": action}
            )

        conn.commit()
 
        upvotes = conn.execute(
            text("SELECT COUNT(*) FROM post_votes WHERE post_id=:pid AND vote_type='up'"),
            {"pid": post_id}
        ).scalar()
        downvotes = conn.execute(
            text("SELECT COUNT(*) FROM post_votes WHERE post_id=:pid AND vote_type='down'"),
            {"pid": post_id}
        ).scalar()

        conn.execute(
            text("UPDATE posts SET positivevotes=:up, negativevotes=:down WHERE id=:pid"),
            {"up": upvotes, "down": downvotes, "pid": post_id}
        )
        conn.commit()
    return redirect(next_page)
 

# new_post
@main_bp.route("/post", methods=["GET", "POST"])
@login_required
def new_post():
    if request.method == "POST":
        title = request.form["title"]
        content = request.form["content"]
        files = request.files.getlist("files")

        with db.engine.connect() as conn:
            conn.execute(
                text("INSERT INTO posts (user_id, title, content, timestamp, positivevotes,negativevotes) VALUES (:uid, :t, :c, NOW(), 0,0)"),
                {"uid": int(current_user.id), "t": title, "c": content})
            post_id = conn.execute(text("SELECT LAST_INSERT_ID()")).scalar()
            conn.commit()
             
        for f in files:
            if f and allowed_file(f.filename):
                filename = secure_filename(f.filename)
                filepath = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
                f.save(filepath)
                file_type = f.mimetype
                file_url = f"/{current_app.config['UPLOAD_FOLDER']}/{filename}"

                with db.engine.connect() as conn:
                    conn.execute(
                        text("""INSERT INTO post_files (post_id, filename, file_type, file_url)
                                VALUES (:pid, :fname, :ftype, :furl)"""),
                        {"pid": post_id, "fname": filename, "ftype": file_type, "furl": file_url}
                    )
                    conn.commit()
             

        return redirect(url_for("main.index"))

    return render_template("new_post.html")

# new_post_mini
@main_bp.route("/new_post_mini/<int:parentpost_id>", methods=["GET", "POST"])
@login_required
def new_post_mini(parentpost_id):
    if request.method == "POST":
        title = request.form["title"]
        content = request.form["content"]
        files = request.files.getlist("files")

        with db.engine.connect() as conn:
            conn.execute(
                text("INSERT INTO posts (user_id, title, content, timestamp, positivevotes,negativevotes, parent_id )" \
                " VALUES (:uid, :t, :c, NOW(), 0,0,:par_id)"),
                {"uid": int(current_user.id), "t": title, "c": content ,"par_id": parentpost_id })
            post_id = conn.execute(text("SELECT LAST_INSERT_ID()")).scalar()
            conn.commit()
             
        for f in files:
            if f and allowed_file(f.filename):
                filename = secure_filename(f.filename)
                filepath = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
                f.save(filepath)
                file_type = f.mimetype
                file_url = f"/{current_app.config['UPLOAD_FOLDER']}/{filename}"

                with db.engine.connect() as conn:
                    conn.execute(
                        text("""INSERT INTO post_files (post_id, filename, file_type, file_url)
                                VALUES (:pid, :fname, :ftype, :furl)"""),
                        {"pid": post_id, "fname": filename, "ftype": file_type, "furl": file_url}
                    )
                    conn.commit()

        return redirect(url_for("main.view_post", parentpost_id=parentpost_id))

    return render_template("new_post_mini.html", parentpost_id=parentpost_id)


#view_post
@main_bp.route("/post/<int:parentpost_id>", methods=["GET", "POST"])
@login_required
def view_post(parentpost_id):
    uid = int(current_user.id)
    page = int(request.args.get("page", 1))
    per_page = 20  
    offset = (page - 1) * per_page

    with db.engine.connect() as conn:
        
        post = conn.execute(
            text("""SELECT p.*, u.username ,v.vote_type AS user_vote ,v.saved
                    FROM posts p 
                    JOIN users u ON p.user_id = u.id 
                    LEFT JOIN post_votes v ON p.id = v.post_id AND v.user_id = :uid
                    WHERE p.id=:pid"""),
            {"pid": parentpost_id ,"uid":uid}
        ).fetchone()

        comments = []
         
        comments = conn.execute(text("""
            SELECT p.*, u.username ,v.vote_type AS user_vote , v.saved ,
            (SELECT COUNT(*) FROM post_files pf WHERE pf.post_id = p.id) AS file_count
            FROM posts p
            JOIN users u ON p.user_id = u.id
            LEFT JOIN post_votes v ON p.id = v.post_id AND v.user_id = :uid
            WHERE p.parent_id = :pid
            ORDER BY p.timestamp DESC
            LIMIT :limit OFFSET :offset """),
            {"pid": parentpost_id , "limit": per_page, "offset": offset , "uid":uid }
            ).fetchall()
        
        files = conn.execute(
            text("SELECT filename, file_type, file_url FROM post_files WHERE post_id=:pid"),
            {"pid": parentpost_id}
        ).fetchall()

        total_comments = conn.execute(
            text("SELECT COUNT(*) FROM posts WHERE parent_id = :pid"),
            {"pid": parentpost_id}
        ).scalar()

    if bool(files):files=1
    else:files=0

    total_pages = (total_comments + per_page - 1) // per_page
    start_item = offset + 1
    end_item = min(offset + per_page, total_comments)

    return render_template("view_post.html", post=post, comments=comments  ,files=files, page=page,
            total_pages=total_pages, start_item=start_item, end_item=end_item, total_comments=total_comments)
 

@main_bp.route("/download_all/<int:post_id>")
@login_required
def download_all(post_id):
    with db.engine.connect() as conn:
        files = conn.execute(
            text("SELECT filename, file_url FROM post_files WHERE post_id=:pid"),
            {"pid": post_id}).fetchall()
        title = conn.execute(
            text("SELECT p.title ,  u.username FROM posts p JOIN users u ON p.user_id = u.id  WHERE p.id=:pid"),
            {"pid": post_id}).fetchone()
    if not files:
        return "No files to download.", 404

    memory_file = io.BytesIO()
    with zipfile.ZipFile(memory_file, 'w') as zf:
        for f in files:
            filepath = f.file_url.lstrip('/')   
            if os.path.exists(filepath):
                zf.write(filepath, arcname=f.filename)
    memory_file.seek(0)


    return send_file(
        memory_file,
        download_name=f'{title[0]} _files_by_{title[1]}.zip',
        as_attachment=True)