import os, sqlite3, json
from functools import wraps
from flask import Flask, render_template, request, jsonify, session, g
from werkzeug.security import generate_password_hash, check_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get('DATABASE_PATH', os.path.join(BASE, 'chess_machine.db'))
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'change-this-secret-before-production')
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'


def db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_=None):
    conn = g.pop('db', None)
    if conn is not None: conn.close()

with app.app_context():
    db().executescript('''
    CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
      password_hash TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS stats (
      user_id INTEGER PRIMARY KEY, games_played INTEGER DEFAULT 0,
      games_won INTEGER DEFAULT 0, puzzles_solved INTEGER DEFAULT 0,
      puzzle_streak INTEGER DEFAULT 0, best_streak INTEGER DEFAULT 0,
      FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS settings (
      user_id INTEGER PRIMARY KEY, theme TEXT DEFAULT 'classic',
      FOREIGN KEY(user_id) REFERENCES users(id)
    );
    ''')


def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get('user_id'): return jsonify({'error':'Please log in first.'}), 401
        return fn(*args, **kwargs)
    return wrapped

@app.get('/')
def home(): return render_template('index.html')

@app.get('/api/me')
def me():
    uid = session.get('user_id')
    if not uid: return jsonify({'logged_in':False})
    row = db().execute('SELECT id, username FROM users WHERE id=?',(uid,)).fetchone()
    if not row:
        session.clear(); return jsonify({'logged_in':False})
    stats = db().execute('SELECT games_played,games_won,puzzles_solved,puzzle_streak,best_streak FROM stats WHERE user_id=?',(uid,)).fetchone()
    settings = db().execute('SELECT theme FROM settings WHERE user_id=?',(uid,)).fetchone()
    return jsonify({'logged_in':True,'username':row['username'],'stats':dict(stats) if stats else {},'theme':settings['theme'] if settings else 'classic'})

@app.post('/api/register')
def register():
    data=request.get_json(silent=True) or {}; username=str(data.get('username','')).strip(); password=str(data.get('password',''))
    if not 3 <= len(username) <= 20 or not username.replace('_','').isalnum(): return jsonify({'error':'Username must be 3–20 letters, numbers or underscores.'}),400
    if len(password)<8: return jsonify({'error':'Password must be at least 8 characters.'}),400
    try:
        cur=db().execute('INSERT INTO users(username,password_hash) VALUES(?,?)',(username,generate_password_hash(password)))
        uid=cur.lastrowid
        db().execute('INSERT INTO stats(user_id) VALUES(?)',(uid,)); db().execute('INSERT INTO settings(user_id) VALUES(?)',(uid,)); db().commit()
    except sqlite3.IntegrityError: return jsonify({'error':'That username is already taken.'}),409
    session['user_id']=uid
    return jsonify({'ok':True,'username':username})

@app.post('/api/login')
def login():
    data=request.get_json(silent=True) or {}; username=str(data.get('username','')).strip(); password=str(data.get('password',''))
    row=db().execute('SELECT id,password_hash FROM users WHERE username=?',(username,)).fetchone()
    if not row or not check_password_hash(row['password_hash'],password): return jsonify({'error':'Incorrect username or password.'}),401
    session.clear(); session['user_id']=row['id']; return jsonify({'ok':True,'username':username})

@app.post('/api/logout')
def logout(): session.clear(); return jsonify({'ok':True})

@app.post('/api/game-finished')
@login_required
def game_finished():
    data=request.get_json(silent=True) or {}; won=1 if data.get('result')=='win' else 0
    db().execute('UPDATE stats SET games_played=games_played+1,games_won=games_won+? WHERE user_id=?',(won,session['user_id'])); db().commit()
    return jsonify({'ok':True})

@app.post('/api/settings')
@login_required
def save_settings():
    theme=(request.get_json(silent=True) or {}).get('theme','classic')
    if theme not in ('classic','blue','dark'): return jsonify({'error':'Unknown theme'}),400
    db().execute('UPDATE settings SET theme=? WHERE user_id=?',(theme,session['user_id'])); db().commit()
    return jsonify({'ok':True})

@app.post('/api/puzzle-solved')
@login_required
def puzzle_solved():
    uid=session['user_id']; db().execute('UPDATE stats SET puzzles_solved=puzzles_solved+1,puzzle_streak=puzzle_streak+1 WHERE user_id=?',(uid,))
    db().execute('UPDATE stats SET best_streak=MAX(best_streak,puzzle_streak) WHERE user_id=?',(uid,)); db().commit()
    return jsonify({'ok':True})

if __name__ == '__main__': app.run(host='0.0.0.0',port=int(os.environ.get('PORT',5000)),debug=True)
