import os, sqlite3, secrets
from functools import wraps
from datetime import datetime, timezone, timedelta, date
from flask import (Flask, render_template, request, redirect, url_for, session, flash,
                   g, abort, jsonify, send_from_directory)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

# ───────────────────────── پیکربندی ─────────────────────────
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, 'instance'); os.makedirs(INSTANCE_DIR, exist_ok=True)
UPLOAD_DIR = os.path.join(INSTANCE_DIR, 'uploads'); os.makedirs(UPLOAD_DIR, exist_ok=True)
DB_PATH = os.environ.get('DATABASE_PATH', os.path.join(INSTANCE_DIR, 'task_manager.db'))
TZ_OFFSET = timedelta(minutes=int(os.environ.get('TZ_OFFSET_MINUTES', '210')))  # ایران = +3:30


def load_secret():
    """کلید ثابت: از env یا فایل instance/secret_key (تا نشست‌ها بین ریستارت/پردازه‌ها نپرند)."""
    env = os.environ.get('SECRET_KEY')
    if env:
        return env
    p = os.path.join(INSTANCE_DIR, 'secret_key')
    try:
        with open(p) as f:
            v = f.read().strip()
        if v:
            return v
    except OSError:
        pass
    v = secrets.token_hex(32)
    try:
        with open(p, 'w') as f:
            f.write(v)
        os.chmod(p, 0o600)
    except OSError:
        pass
    return v


app = Flask(__name__)
app.secret_key = load_secret()
app.config.update(
    MAX_CONTENT_LENGTH=12 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE', '0') == '1',
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
)
ALLOWED = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'pdf', 'txt', 'doc', 'docx', 'xls', 'xlsx', 'zip'}
IMG_EXT = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
STATUSES = ['todo', 'doing', 'done']
STATUS_NAMES = {'todo': 'برای انجام', 'doing': 'در حال انجام', 'done': 'انجام‌شده'}
PRIORITIES = {'high': 'فوری', 'normal': 'معمولی', 'low': 'کم'}
PRIO_CLASS = {'high': 'p-high', 'normal': 'p-med', 'low': 'p-low'}
BOARD_COLORS = ['blue', 'gray', 'navy', 'teal', 'purple', 'rose']
FA_MONTHS = ['فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور', 'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند']
FA_WEEK = ['شنبه', 'یکشنبه', 'دوشنبه', 'سه‌شنبه', 'چهارشنبه', 'پنجشنبه', 'جمعه']


# ───────────────────────── زمان و تاریخ شمسی ─────────────────────────
def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def now():
    return utcnow().isoformat(timespec='seconds')


def ir_today():
    return (utcnow() + TZ_OFFSET).date()


def g2j(gy, gm, gd):
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = 355666 + (365 * gy) + ((gy2 + 3) // 4) - ((gy2 + 99) // 100) + ((gy2 + 399) // 400) + gd + g_d_m[gm - 1]
    jy = -1595 + (33 * (days // 12053)); days %= 12053
    jy += 4 * (days // 1461); days %= 1461
    if days > 365:
        jy += (days - 1) // 365; days = (days - 1) % 365
    if days < 186:
        jm = 1 + days // 31; jd = 1 + days % 31
    else:
        jm = 7 + (days - 186) // 30; jd = 1 + (days - 186) % 30
    return jy, jm, jd


def j2g(jy, jm, jd):
    jy += 1595
    days = -355668 + (365 * jy) + ((jy // 33) * 8) + (((jy % 33) + 3) // 4) + jd + ((jm - 1) * 31 if jm < 7 else ((jm - 7) * 30) + 186)
    gy = 400 * (days // 146097); days %= 146097
    if days > 36524:
        days -= 1; gy += 100 * (days // 36524); days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461); days %= 1461
    if days > 365:
        gy += (days - 1) // 365; days = (days - 1) % 365
    gd = days + 1
    leap = (gy % 4 == 0 and gy % 100 != 0) or gy % 400 == 0
    sal = [0, 31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    gm = 0
    while gm < 13 and gd > sal[gm]:
        gd -= sal[gm]; gm += 1
    return gy, gm, gd


def jdays(y, m):
    if m <= 6: return 31
    if m <= 11: return 30
    return 30 if g2j(*j2g(y, 12, 30)) == (y, 12, 30) else 29


def to_fa(s):
    return str(s).translate(str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹'))


def to_en(s):
    return str(s).translate(str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789'))


def parse_date(s):
    """ورودی شمسی (۱۴۰۵/۰۷/۲۵) یا میلادی (2026-10-17) → رشته ISO میلادی یا ''."""
    s = to_en((s or '').strip()).replace('-', '/').replace('.', '/')
    parts = s.split('/')
    if len(parts) != 3:
        return ''
    try:
        y, m, d = map(int, parts)
        if y < 1700:
            if not (1 <= m <= 12 and 1 <= d <= 31): return ''
            gy, gm, gd = j2g(y, m, d)
            if g2j(gy, gm, gd) != (y, m, d): return ''
            return date(gy, gm, gd).isoformat()
        return date(y, m, d).isoformat()
    except (ValueError, TypeError):
        return ''


@app.template_filter('fa')
def f_fa(v): return to_fa(v)


@app.template_filter('jdate')
def f_jdate(v):
    try: d = date.fromisoformat(v)
    except (ValueError, TypeError): return ''
    jy, jm, jd = g2j(d.year, d.month, d.day)
    s = f'{to_fa(jd)} {FA_MONTHS[jm - 1]}'
    ty = g2j(*ir_today().timetuple()[:3])[0]
    return s if jy == ty else f'{s} {to_fa(jy)}'


@app.template_filter('jinput')
def f_jinput(v):
    try: d = date.fromisoformat(v)
    except (ValueError, TypeError): return ''
    jy, jm, jd = g2j(d.year, d.month, d.day)
    return to_fa(f'{jy}/{jm:02d}/{jd:02d}')


@app.template_filter('ago')
def f_ago(ts):
    try: dt = datetime.fromisoformat(ts)
    except (ValueError, TypeError): return ''
    s = (utcnow() - dt).total_seconds()
    if s < 60: return 'همین حالا'
    if s < 3600: return f'{to_fa(int(s // 60))} دقیقه پیش'
    if s < 86400: return f'{to_fa(int(s // 3600))} ساعت پیش'
    if s < 7 * 86400: return f'{to_fa(int(s // 86400))} روز پیش'
    loc = dt + TZ_OFFSET
    return f'{f_jdate(loc.date().isoformat())} · {to_fa(loc.strftime("%H:%M"))}'


@app.template_filter('due_class')
def f_due_class(t):
    if t['status'] == 'done': return 'ok'
    try: d = date.fromisoformat(t['deadline'])
    except (ValueError, TypeError): return ''
    diff = (d - ir_today()).days
    return 'late' if diff < 0 else ('soon' if diff <= 2 else '')


app.jinja_env.globals.update(PRIORITIES=PRIORITIES, PRIO_CLASS=PRIO_CLASS, STATUS_NAMES=STATUS_NAMES,
                             BOARD_COLORS=BOARD_COLORS, FA_WEEK=FA_WEEK, FA_MONTHS=FA_MONTHS)


# ───────────────────────── دیتابیس ─────────────────────────
def db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH, timeout=15)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys=ON')
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    c = g.pop('db', None)
    if c: c.close()


def q(sql, args=()): return db().execute(sql, args).fetchall()
def q1(sql, args=()): return db().execute(sql, args).fetchone()


def add_col(c, table, col, ddl):
    if col not in {r[1] for r in c.execute(f'PRAGMA table_info({table})')}:
        c.execute(f'ALTER TABLE {table} ADD COLUMN {col} {ddl}')
        return True
    return False


def init_db():
    c = sqlite3.connect(DB_PATH, timeout=15); c.execute('PRAGMA foreign_keys=ON')
    try: c.execute('PRAGMA journal_mode=WAL')
    except sqlite3.DatabaseError: pass
    c.executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,email TEXT NOT NULL UNIQUE,password_hash TEXT NOT NULL,created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS boards(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS board_members(board_id INTEGER NOT NULL REFERENCES boards(id) ON DELETE CASCADE,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,role TEXT NOT NULL DEFAULT 'member',PRIMARY KEY(board_id,user_id));
    CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,description TEXT DEFAULT '',status TEXT NOT NULL DEFAULT 'todo',deadline TEXT DEFAULT '',board_id INTEGER NOT NULL REFERENCES boards(id) ON DELETE CASCADE,assigned_to INTEGER REFERENCES users(id) ON DELETE SET NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS idx_board_members_user ON board_members(user_id);
    CREATE INDEX IF NOT EXISTS idx_tasks_board ON tasks(board_id);
    CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY AUTOINCREMENT,task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,body TEXT NOT NULL,created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS check_items(id INTEGER PRIMARY KEY AUTOINCREMENT,task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,text TEXT NOT NULL,done INTEGER NOT NULL DEFAULT 0,position INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS labels(id INTEGER PRIMARY KEY AUTOINCREMENT,board_id INTEGER NOT NULL REFERENCES boards(id) ON DELETE CASCADE,name TEXT NOT NULL,color TEXT NOT NULL DEFAULT '#4f7cff');
    CREATE TABLE IF NOT EXISTS task_labels(task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,label_id INTEGER NOT NULL REFERENCES labels(id) ON DELETE CASCADE,PRIMARY KEY(task_id,label_id));
    CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY AUTOINCREMENT,board_id INTEGER NOT NULL REFERENCES boards(id) ON DELETE CASCADE,task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL,user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,message TEXT NOT NULL,created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,board_id INTEGER REFERENCES boards(id) ON DELETE CASCADE,task_id INTEGER REFERENCES tasks(id) ON DELETE CASCADE,message TEXT NOT NULL,seen INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS attachments(id INTEGER PRIMARY KEY AUTOINCREMENT,task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,filename TEXT NOT NULL,stored_name TEXT NOT NULL,created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS login_fail(id INTEGER PRIMARY KEY AUTOINCREMENT,ip TEXT NOT NULL,email TEXT NOT NULL,at TEXT NOT NULL);
    ''')
    # مهاجرت‌های افزایشی؛ داده‌های قبلی حفظ می‌شود.
    add_col(c, 'users', 'role', "TEXT NOT NULL DEFAULT 'member'")
    add_col(c, 'users', 'active', 'INTEGER NOT NULL DEFAULT 1')
    add_col(c, 'board_members', 'role', "TEXT NOT NULL DEFAULT 'member'")
    add_col(c, 'boards', 'color', "TEXT NOT NULL DEFAULT 'blue'")
    add_col(c, 'boards', 'archived', 'INTEGER NOT NULL DEFAULT 0')
    add_col(c, 'tasks', 'priority', "TEXT NOT NULL DEFAULT 'normal'")
    add_col(c, 'tasks', 'archived', 'INTEGER NOT NULL DEFAULT 0')
    if add_col(c, 'tasks', 'position', 'REAL NOT NULL DEFAULT 0'):
        c.execute('UPDATE tasks SET position=id')
    add_col(c, 'notifications', 'kind', "TEXT NOT NULL DEFAULT 'info'")
    add_col(c, 'notifications', 'title', "TEXT NOT NULL DEFAULT ''")
    add_col(c, 'notifications', 'dkey', "TEXT NOT NULL DEFAULT ''")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_notif_dkey ON notifications(user_id,task_id,dkey) WHERE dkey<>''")
    c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('registration_open','1')")
    if c.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0] == 0:
        first = c.execute('SELECT id FROM users ORDER BY id LIMIT 1').fetchone()
        if first: c.execute("UPDATE users SET role='admin' WHERE id=?", (first[0],))
    c.execute("INSERT OR IGNORE INTO board_members(board_id,user_id,role) SELECT id,owner_id,'admin' FROM boards")
    c.commit(); c.close()


# ───────────────────────── احراز هویت و دسترسی ─────────────────────────
def is_fetch(): return request.headers.get('X-Requested-With') == 'fetch'


def current_user():
    if 'user' not in g:
        g.user = None
        uid = session.get('user_id')
        if uid:
            u = q1('SELECT * FROM users WHERE id=?', (uid,))
            if u and u['active']: g.user = u
            else: session.clear()
    return g.user


def is_admin():
    u = current_user(); return bool(u and u['role'] == 'admin')


def login_required(fn):
    @wraps(fn)
    def w(*a, **kw):
        if not current_user():
            if is_fetch(): return jsonify(ok=False, error='نشست شما پایان یافته؛ دوباره وارد شوید.'), 401
            return redirect(url_for('login'))
        return fn(*a, **kw)
    return w


def admin_required(fn):
    @wraps(fn)
    def w(*a, **kw):
        if not is_admin(): abort(403)
        return fn(*a, **kw)
    return w


def csrf_token():
    if '_csrf' not in session: session['_csrf'] = secrets.token_hex(16)
    return session['_csrf']


@app.before_request
def csrf_protect():
    if request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
        sent = request.form.get('csrf_token') or request.headers.get('X-CSRF-Token', '')
        good = session.get('_csrf', '')
        try: ok = bool(sent) and bool(good) and secrets.compare_digest(sent, good)
        except TypeError: ok = False
        if not ok: abort(400)


@app.before_request
def refresh_deadlines():
    u = current_user()
    if not u or request.endpoint == 'static': return
    ts = utcnow().timestamp()
    if ts - session.get('dn_at', 0) < 1800: return
    session['dn_at'] = ts
    today = ir_today(); limit = (today + timedelta(days=2)).isoformat()
    rows = q("""SELECT t.id,t.title,t.deadline,t.board_id FROM tasks t JOIN boards b ON b.id=t.board_id
                WHERE t.assigned_to=? AND t.status!='done' AND t.archived=0 AND b.archived=0
                AND t.deadline!='' AND t.deadline<=?""", (u['id'], limit))
    for r in rows:
        try: diff = (date.fromisoformat(r['deadline']) - today).days
        except ValueError: continue
        kind, title = ((('overdue', 'ددلاین گذشته است') if diff < 0 else
                        ('due_today', 'ددلاین امروز است') if diff == 0 else
                        ('due_tomorrow', 'ددلاین فردا است') if diff == 1 else
                        ('due_2days', 'ددلاین ۲ روز دیگر')))
        db().execute('INSERT OR IGNORE INTO notifications(user_id,board_id,task_id,kind,title,message,dkey,created_at) VALUES(?,?,?,?,?,?,?,?)',
                     (u['id'], r['board_id'], r['id'], kind, title, f'«{r["title"]}» · {f_jdate(r["deadline"])}', f'{kind}:{r["deadline"]}', now()))
    db().commit()


@app.after_request
def security_headers(resp):
    resp.headers.setdefault('X-Content-Type-Options', 'nosniff')
    resp.headers.setdefault('X-Frame-Options', 'SAMEORIGIN')
    resp.headers.setdefault('Referrer-Policy', 'same-origin')
    if request.endpoint != 'static' and request.method == 'GET':
        resp.headers.setdefault('Cache-Control', 'no-store')
    return resp


@app.context_processor
def inject_globals():
    u = current_user(); d = {'user': u, 'csrf_token': csrf_token, 'is_admin': False, 'notification_count': 0,
                             'recent_notifications': [], 'sidebar_boards': []}
    if u:
        d['is_admin'] = u['role'] == 'admin'
        d['notification_count'] = q1('SELECT COUNT(*) c FROM notifications WHERE user_id=? AND seen=0', (u['id'],))['c']
        d['recent_notifications'] = q('SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 8', (u['id'],))
        d['sidebar_boards'] = q('''SELECT b.id,b.title FROM boards b WHERE b.archived=0 AND (b.owner_id=? OR EXISTS(
            SELECT 1 FROM board_members bm WHERE bm.board_id=b.id AND bm.user_id=?)) ORDER BY b.title LIMIT 10''', (u['id'], u['id']))
    return d


def board_or_404(board_id):
    uid = session['user_id']
    row = q1('''SELECT * FROM boards WHERE id=? AND (owner_id=? OR ? OR EXISTS(
        SELECT 1 FROM board_members bm WHERE bm.board_id=boards.id AND bm.user_id=?))''', (board_id, uid, int(is_admin()), uid))
    if not row: abort(404)
    return row


def board_admin(b):
    uid = session['user_id']
    return is_admin() or b['owner_id'] == uid or bool(
        q1("SELECT 1 FROM board_members WHERE board_id=? AND user_id=? AND role='admin'", (b['id'], uid)))


def task_or_404(task_id):
    t = q1('SELECT * FROM tasks WHERE id=?', (task_id,))
    if not t: abort(404)
    return t, board_or_404(t['board_id'])


def can_edit_task(t, b):
    return board_admin(b) or t['assigned_to'] == session['user_id']


def valid_member(board_id, user_id):
    if not user_id: return None
    if not str(user_id).isdigit() or not q1('SELECT 1 FROM board_members WHERE board_id=? AND user_id=?', (board_id, int(user_id))):
        abort(400)
    return int(user_id)


def log_activity(board_id, message, task_id=None):
    db().execute('INSERT INTO activity(board_id,task_id,user_id,message,created_at) VALUES(?,?,?,?,?)',
                 (board_id, task_id, session['user_id'], message, now()))


def notify(user_id, board_id, task_id, kind, title, message, dkey=''):
    if user_id == session.get('user_id'): return
    db().execute('INSERT OR IGNORE INTO notifications(user_id,board_id,task_id,kind,title,message,dkey,created_at) VALUES(?,?,?,?,?,?,?,?)',
                 (user_id, board_id, task_id, kind, title, message, dkey, now()))


def board_managers(b):
    ids = {b['owner_id']} | {r['user_id'] for r in q("SELECT user_id FROM board_members WHERE board_id=? AND role='admin'", (b['id'],))}
    return ids


def unlink_files(names):
    for n in names:
        try: os.remove(os.path.join(UPLOAD_DIR, n))
        except OSError: pass


def done(bid=None, **extra):
    if is_fetch(): return jsonify(ok=True, **extra)
    return redirect(url_for('board', board_id=bid) if bid else (request.referrer or url_for('dashboard')))


def client_ip():
    return request.headers.get('X-Forwarded-For', '').split(',')[0].strip() or request.remote_addr or ''


def reg_open():
    r = q1("SELECT value FROM settings WHERE key='registration_open'")
    return not r or r['value'] == '1'


# ───────────────────────── خطاها ─────────────────────────
ERR_MSG = {400: 'درخواست نامعتبر بود یا نشست منقضی شده؛ صفحه را تازه کنید.', 403: 'اجازه دسترسی به این بخش را ندارید.',
           404: 'صفحه یا مورد درخواستی پیدا نشد.', 413: 'حجم فایل بیشتر از ۱۲ مگابایت است.'}


def make_error(code):
    def h(e):
        if is_fetch(): return jsonify(ok=False, error=ERR_MSG[code]), code
        return render_template('error.html', code=code, message=ERR_MSG[code]), code
    return h


for _c in ERR_MSG: app.register_error_handler(_c, make_error(_c))


# ───────────────────────── ورود / ثبت‌نام ─────────────────────────
@app.route('/')
def index():
    return redirect(url_for('dashboard') if current_user() else url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user(): return redirect(url_for('dashboard'))
    c = db(); first = c.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 0
    if not first and not reg_open():
        flash('ثبت‌نام عمومی بسته است؛ از مدیر سایت بخواهید حساب بسازد.', 'error')
        return redirect(url_for('login'))
    if request.method == 'POST':
        name = request.form.get('name', '').strip(); email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        if not name or '@' not in email or len(password) < 6:
            flash('نام، ایمیل معتبر و رمز عبور حداقل ۶ کاراکتری را وارد کنید.', 'error')
        else:
            try:
                cur = c.execute('INSERT INTO users(name,email,password_hash,created_at,role) VALUES(?,?,?,?,?)',
                                (name, email, generate_password_hash(password), now(), 'admin' if first else 'member'))
                c.commit()
                session.clear(); session.permanent = True
                session['user_id'] = cur.lastrowid; session['user_name'] = name
                return redirect(url_for('dashboard'))
            except sqlite3.IntegrityError:
                flash('این ایمیل قبلاً ثبت شده است.', 'error')
    return render_template('auth.html', mode='register', reg_open=True)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user(): return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower(); ip = client_ip(); c = db()
        limit = (utcnow() - timedelta(minutes=15)).isoformat(timespec='seconds')
        c.execute('DELETE FROM login_fail WHERE at<?', (limit,))
        pair = c.execute('SELECT COUNT(*) FROM login_fail WHERE ip=? AND email=?', (ip, email)).fetchone()[0]
        byip = c.execute('SELECT COUNT(*) FROM login_fail WHERE ip=?', (ip,)).fetchone()[0]
        if pair >= 6 or byip >= 30:
            flash('تلاش‌های ناموفق زیاد بود؛ چند دقیقه بعد دوباره امتحان کنید.', 'error')
        else:
            u = c.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
            if u and check_password_hash(u['password_hash'], request.form.get('password', '')):
                if not u['active']:
                    flash('این حساب غیرفعال شده است؛ با مدیر سایت تماس بگیرید.', 'error')
                else:
                    c.execute('DELETE FROM login_fail WHERE ip=? AND email=?', (ip, email)); c.commit()
                    session.clear(); session.permanent = True
                    session['user_id'] = u['id']; session['user_name'] = u['name']
                    return redirect(url_for('dashboard'))
            else:
                c.execute('INSERT INTO login_fail(ip,email,at) VALUES(?,?,?)', (ip, email, now()))
                flash('ایمیل یا رمز عبور اشتباه است.', 'error')
        c.commit()
    return render_template('auth.html', mode='login', reg_open=reg_open())


@app.route('/logout', methods=['POST'])
@login_required
def logout():
    session.clear(); return redirect(url_for('login'))


# ───────────────────────── داشبورد و برد ─────────────────────────
BOARD_SQL = '''SELECT b.*,u.name owner_name,
  (SELECT COUNT(*) FROM tasks t WHERE t.board_id=b.id AND t.archived=0) task_count,
  (SELECT COUNT(*) FROM board_members m WHERE m.board_id=b.id) member_count
  FROM boards b JOIN users u ON u.id=b.owner_id
  WHERE b.archived=? AND (b.owner_id=? OR ? OR EXISTS(SELECT 1 FROM board_members bm WHERE bm.board_id=b.id AND bm.user_id=?))
  ORDER BY b.id DESC'''


@app.route('/dashboard', methods=['GET', 'POST'])
@login_required
def dashboard():
    uid = session['user_id']
    if request.method == 'POST':
        title = request.form.get('title', '').strip(); color = request.form.get('color', 'blue')
        if title:
            c = db(); cur = c.execute('INSERT INTO boards(title,owner_id,color,created_at) VALUES(?,?,?,?)',
                                      (title, uid, color if color in BOARD_COLORS else 'blue', now()))
            c.execute("INSERT INTO board_members(board_id,user_id,role) VALUES(?,?,'admin')", (cur.lastrowid, uid)); c.commit()
            return redirect(url_for('board', board_id=cur.lastrowid))
        return redirect(url_for('dashboard'))
    a = int(is_admin())
    return render_template('dashboard.html', boards=q(BOARD_SQL, (0, uid, a, uid)), archived=q(BOARD_SQL, (1, uid, a, uid)))


def collect_meta(ids):
    m = {'labels': {}, 'chk': {}, 'com': {}, 'att': {}}
    if not ids: return m
    ph = ','.join('?' * len(ids))
    for r in q(f'SELECT tl.task_id,l.id,l.name,l.color FROM task_labels tl JOIN labels l ON l.id=tl.label_id WHERE tl.task_id IN ({ph}) ORDER BY l.name', ids):
        m['labels'].setdefault(r['task_id'], []).append({'id': r['id'], 'name': r['name'], 'color': r['color']})
    for r in q(f'SELECT task_id,COUNT(*) n,COALESCE(SUM(done),0) d FROM check_items WHERE task_id IN ({ph}) GROUP BY task_id', ids):
        m['chk'][r['task_id']] = (r['n'], r['d'])
    for r in q(f'SELECT task_id,COUNT(*) n FROM comments WHERE task_id IN ({ph}) GROUP BY task_id', ids): m['com'][r['task_id']] = r['n']
    for r in q(f'SELECT task_id,COUNT(*) n FROM attachments WHERE task_id IN ({ph}) GROUP BY task_id', ids): m['att'][r['task_id']] = r['n']
    return m


@app.route('/boards/<int:board_id>')
@login_required
def board(board_id):
    b = board_or_404(board_id); uid = session['user_id']; manager = board_admin(b)
    tasks = [dict(r) for r in q('''SELECT t.*,u.name assignee_name FROM tasks t LEFT JOIN users u ON u.id=t.assigned_to
                                   WHERE t.board_id=? AND t.archived=0 ORDER BY t.position,t.id''', (board_id,))]
    meta = collect_meta([t['id'] for t in tasks])
    for t in tasks:
        i = t['id']; t['labels'] = meta['labels'].get(i, [])
        t['chk_total'], t['chk_done'] = meta['chk'].get(i, (0, 0))
        t['n_com'] = meta['com'].get(i, 0); t['n_att'] = meta['att'].get(i, 0)
        t['can_drag'] = manager or t['assigned_to'] == uid
    columns = {s: [t for t in tasks if t['status'] == s] for s in STATUSES}
    members = q('SELECT u.id,u.name,u.email,bm.role FROM users u JOIN board_members bm ON bm.user_id=u.id WHERE bm.board_id=? ORDER BY u.name', (board_id,))
    labels = q('SELECT * FROM labels WHERE board_id=? ORDER BY name', (board_id,))
    activities = q('SELECT a.*,u.name FROM activity a LEFT JOIN users u ON u.id=a.user_id WHERE a.board_id=? ORDER BY a.id DESC LIMIT 40', (board_id,))
    archived = q('SELECT * FROM tasks WHERE board_id=? AND archived=1 ORDER BY updated_at DESC', (board_id,)) if manager else []
    return render_template('board.html', board=b, columns=columns, total=len(tasks), members=members, labels=labels,
                           activities=activities, archived=archived, can_manage=manager,
                           open_task=request.args.get('task', type=int))


@app.route('/boards/<int:bid>/edit', methods=['POST'])
@login_required
def edit_board(bid):
    b = board_or_404(bid)
    if not board_admin(b): abort(403)
    title = request.form.get('title', '').strip() or b['title']; color = request.form.get('color', b['color'])
    db().execute('UPDATE boards SET title=?,color=? WHERE id=?', (title, color if color in BOARD_COLORS else b['color'], bid))
    if title != b['title']: log_activity(bid, f'نام برد به «{title}» تغییر کرد.')
    db().commit(); return done(bid)


@app.route('/boards/<int:bid>/archive', methods=['POST'])
@login_required
def archive_board(bid):
    b = board_or_404(bid)
    if not board_admin(b): abort(403)
    db().execute('UPDATE boards SET archived=? WHERE id=?', (0 if b['archived'] else 1, bid)); db().commit()
    return redirect(url_for('dashboard'))


@app.route('/boards/<int:bid>/delete', methods=['POST'])
@login_required
def delete_board(bid):
    b = board_or_404(bid)
    if not board_admin(b): abort(403)
    names = [r[0] for r in q('SELECT a.stored_name FROM attachments a JOIN tasks t ON t.id=a.task_id WHERE t.board_id=?', (bid,))]
    db().execute('DELETE FROM boards WHERE id=?', (bid,)); db().commit(); unlink_files(names)
    return redirect(url_for('dashboard'))


# اعضا
@app.route('/boards/<int:bid>/members', methods=['POST'])
@login_required
def add_member(bid):
    b = board_or_404(bid)
    if not board_admin(b): abort(403)
    u = q1('SELECT * FROM users WHERE email=? AND active=1', (request.form.get('email', '').strip().lower(),))
    if not u: flash('کاربری با این ایمیل پیدا نشد؛ ابتدا باید ثبت‌نام کند.', 'error')
    elif q1('SELECT 1 FROM board_members WHERE board_id=? AND user_id=?', (bid, u['id'])): flash('این کاربر از قبل عضو برد است.', 'error')
    else:
        db().execute("INSERT INTO board_members(board_id,user_id,role) VALUES(?,?,'member')", (bid, u['id']))
        log_activity(bid, f'«{u["name"]}» به برد اضافه شد.')
        notify(u['id'], bid, None, 'invite', 'به یک برد دعوت شدید', f'برد «{b["title"]}»')
        db().commit(); flash('عضو اضافه شد.', 'success')
    return redirect(url_for('board', board_id=bid))


@app.route('/boards/<int:bid>/members/<int:uid>/role', methods=['POST'])
@login_required
def member_role(bid, uid):
    b = board_or_404(bid)
    if not board_admin(b): abort(403)
    role = request.form.get('role', 'member')
    if role not in ('admin', 'member') or uid == b['owner_id']: abort(400)
    db().execute('UPDATE board_members SET role=? WHERE board_id=? AND user_id=?', (role, bid, uid)); db().commit()
    return redirect(url_for('board', board_id=bid))


@app.route('/boards/<int:bid>/members/<int:uid>/remove', methods=['POST'])
@login_required
def remove_member(bid, uid):
    b = board_or_404(bid)
    if not board_admin(b): abort(403)
    if uid == b['owner_id']: abort(400)
    c = db(); c.execute('DELETE FROM board_members WHERE board_id=? AND user_id=?', (bid, uid))
    c.execute('UPDATE tasks SET assigned_to=NULL WHERE board_id=? AND assigned_to=?', (bid, uid)); c.commit()
    flash('عضو از برد حذف شد.', 'success'); return redirect(url_for('board', board_id=bid))


@app.route('/boards/<int:bid>/leave', methods=['POST'])
@login_required
def leave_board(bid):
    b = board_or_404(bid); uid = session['user_id']
    if uid == b['owner_id']: abort(400)
    c = db(); c.execute('DELETE FROM board_members WHERE board_id=? AND user_id=?', (bid, uid))
    c.execute('UPDATE tasks SET assigned_to=NULL WHERE board_id=? AND assigned_to=?', (bid, uid)); c.commit()
    return redirect(url_for('dashboard'))


# برچسب‌ها
def clean_color(v, default='#4f86c6'):
    v = (v or '').strip()
    return v if len(v) == 7 and v[0] == '#' and all(ch in '0123456789abcdefABCDEF' for ch in v[1:]) else default


@app.route('/boards/<int:bid>/labels', methods=['POST'])
@login_required
def add_label(bid):
    b = board_or_404(bid)
    if not board_admin(b): abort(403)
    name = request.form.get('name', '').strip()
    if name: db().execute('INSERT INTO labels(board_id,name,color) VALUES(?,?,?)', (bid, name, clean_color(request.form.get('color')))); db().commit()
    return redirect(url_for('board', board_id=bid))


@app.route('/labels/<int:lid>/update', methods=['POST'])
@login_required
def update_label(lid):
    l = q1('SELECT * FROM labels WHERE id=?', (lid,))
    if not l: abort(404)
    b = board_or_404(l['board_id'])
    if not board_admin(b): abort(403)
    db().execute('UPDATE labels SET name=?,color=? WHERE id=?', (request.form.get('name', '').strip() or l['name'], clean_color(request.form.get('color'), l['color']), lid))
    db().commit(); return redirect(url_for('board', board_id=b['id']))


@app.route('/labels/<int:lid>/delete', methods=['POST'])
@login_required
def delete_label(lid):
    l = q1('SELECT * FROM labels WHERE id=?', (lid,))
    if not l: abort(404)
    b = board_or_404(l['board_id'])
    if not board_admin(b): abort(403)
    db().execute('DELETE FROM labels WHERE id=?', (lid,)); db().commit(); return redirect(url_for('board', board_id=b['id']))


@app.route('/tasks/<int:tid>/labels', methods=['POST'])
@login_required
def toggle_label(tid):
    t, b = task_or_404(tid)
    if not board_admin(b): abort(403)
    lid = request.form.get('label_id', '')
    if lid.isdigit() and q1('SELECT 1 FROM labels WHERE id=? AND board_id=?', (int(lid), b['id'])):
        c = db()
        if q1('SELECT 1 FROM task_labels WHERE task_id=? AND label_id=?', (tid, int(lid))):
            c.execute('DELETE FROM task_labels WHERE task_id=? AND label_id=?', (tid, int(lid)))
        else:
            c.execute('INSERT INTO task_labels(task_id,label_id) VALUES(?,?)', (tid, int(lid)))
        c.commit()
    return done(b['id'])


# ───────────────────────── کارت‌ها ─────────────────────────
def place(task_id, board_id, status, before_id):
    """کارت را در ستون مقصد قبل از before_id (یا آخر ستون) قرار می‌دهد و ترتیب ستون را ذخیره می‌کند."""
    c = db()
    ids = [r['id'] for r in c.execute('SELECT id FROM tasks WHERE board_id=? AND status=? AND archived=0 AND id!=? ORDER BY position,id', (board_id, status, task_id))]
    ids.insert(ids.index(before_id) if before_id in ids else len(ids), task_id)
    for i, tid in enumerate(ids): c.execute('UPDATE tasks SET position=? WHERE id=?', (i + 1, tid))
    c.execute('UPDATE tasks SET status=?,updated_at=? WHERE id=?', (status, now(), task_id))


def change_status(t, b, new, before_id=None):
    old = t['status']; place(t['id'], b['id'], new, before_id)
    if new != old:
        log_activity(b['id'], f'کارت «{t["title"]}» از «{STATUS_NAMES[old]}» به «{STATUS_NAMES[new]}» منتقل شد.', t['id'])
        if new == 'done':
            me = session['user_name']
            for m in board_managers(b):
                notify(m, b['id'], t['id'], 'done', 'تسک انجام شد', f'«{t["title"]}» توسط {me}')


@app.route('/boards/<int:bid>/tasks', methods=['POST'])
@login_required
def create_task(bid):
    b = board_or_404(bid)
    if not board_admin(b): abort(403)
    f = request.form; title = f.get('title', '').strip(); status = f.get('status', 'todo'); prio = f.get('priority', 'normal')
    if status not in STATUSES: status = 'todo'
    if prio not in PRIORITIES: prio = 'normal'
    if title:
        assignee = valid_member(bid, f.get('assigned_to') or None); c = db()
        pos = (c.execute('SELECT COALESCE(MAX(position),0) FROM tasks WHERE board_id=? AND status=?', (bid, status)).fetchone()[0]) + 1
        cur = c.execute('INSERT INTO tasks(title,description,status,deadline,board_id,assigned_to,priority,position,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)',
                        (title, f.get('description', '').strip(), status, parse_date(f.get('deadline')), bid, assignee, prio, pos, now(), now()))
        tid = cur.lastrowid
        for lid in f.getlist('labels'):
            if lid.isdigit() and q1('SELECT 1 FROM labels WHERE id=? AND board_id=?', (int(lid), bid)):
                c.execute('INSERT OR IGNORE INTO task_labels(task_id,label_id) VALUES(?,?)', (tid, int(lid)))
        log_activity(bid, f'کارت «{title}» ساخته شد.', tid)
        if assignee: notify(assignee, bid, tid, 'assigned', 'تسک جدید به شما اختصاص داده شد', f'«{title}»')
        c.commit()
    return redirect(url_for('board', board_id=bid))


@app.route('/tasks/<int:tid>/modal')
@login_required
def task_modal(tid):
    t, b = task_or_404(tid); uid = session['user_id']; manager = board_admin(b)
    t = dict(t); a = q1('SELECT name FROM users WHERE id=?', (t['assigned_to'],)) if t['assigned_to'] else None
    t['assignee_name'] = a['name'] if a else ''
    return render_template('_task_modal.html', t=t, board=b, can_manage=manager, can_edit=manager or t['assigned_to'] == uid, uid=uid,
        members=q('SELECT u.id,u.name FROM users u JOIN board_members bm ON bm.user_id=u.id WHERE bm.board_id=? ORDER BY u.name', (b['id'],)),
        labels=q('SELECT * FROM labels WHERE board_id=? ORDER BY name', (b['id'],)),
        sel_labels={r['label_id'] for r in q('SELECT label_id FROM task_labels WHERE task_id=?', (tid,))},
        checks=q('SELECT * FROM check_items WHERE task_id=? ORDER BY position,id', (tid,)),
        comments=q('SELECT c.*,u.name FROM comments c JOIN users u ON u.id=c.user_id WHERE c.task_id=? ORDER BY c.id', (tid,)),
        attachments=q('SELECT a.*,u.name uname FROM attachments a JOIN users u ON u.id=a.user_id WHERE a.task_id=? ORDER BY a.id DESC', (tid,)),
        IMG_EXT=IMG_EXT)


@app.route('/tasks/<int:tid>/update', methods=['POST'])
@login_required
def update_task(tid):
    t, b = task_or_404(tid); t = dict(t); f = request.form; uid = session['user_id']; c = db()
    status = f.get('status', t['status']); status = status if status in STATUSES else t['status']
    if board_admin(b):
        title = f.get('title', t['title']).strip() or t['title']
        desc = f.get('description', t['description'] or '').strip()
        deadline = parse_date(f.get('deadline')) if 'deadline' in f else (t['deadline'] or '')
        prio = f.get('priority', t['priority']); prio = prio if prio in PRIORITIES else t['priority']
        assigned = valid_member(b['id'], f.get('assigned_to') or None) if 'assigned_to' in f else t['assigned_to']
        changed = (title, desc, deadline, prio, assigned) != (t['title'], t['description'] or '', t['deadline'] or '', t['priority'], t['assigned_to'])
        c.execute('UPDATE tasks SET title=?,description=?,deadline=?,priority=?,assigned_to=?,updated_at=? WHERE id=?', (title, desc, deadline, prio, assigned, now(), tid))
        if changed: log_activity(b['id'], f'کارت «{title}» ویرایش شد.', tid)
        if assigned and assigned != t['assigned_to']: notify(assigned, b['id'], tid, 'assigned', 'تسک جدید به شما اختصاص داده شد', f'«{title}»')
        t['title'] = title
    elif t['assigned_to'] != uid:
        abort(403)
    if status != t['status']: change_status(t, b, status)
    c.commit(); return done(b['id'])


@app.route('/tasks/<int:tid>/move', methods=['POST'])
@login_required
def move_task(tid):
    t, b = task_or_404(tid)
    if not can_edit_task(t, b): abort(403)
    status = request.form.get('status')
    if status not in STATUSES: abort(400)
    change_status(dict(t), b, status, request.form.get('before', type=int)); db().commit()
    return done(b['id'])


@app.route('/tasks/<int:tid>/archive', methods=['POST'])
@login_required
def archive_task(tid):
    t, b = task_or_404(tid)
    if not board_admin(b): abort(403)
    new = 0 if t['archived'] else 1
    db().execute('UPDATE tasks SET archived=?,updated_at=? WHERE id=?', (new, now(), tid))
    log_activity(b['id'], f'کارت «{t["title"]}» {"بایگانی" if new else "از بایگانی خارج"} شد.', tid)
    db().commit(); return done(b['id'])


@app.route('/tasks/<int:tid>/delete', methods=['POST'])
@login_required
def delete_task(tid):
    t, b = task_or_404(tid)
    if not board_admin(b): abort(403)
    names = [r[0] for r in q('SELECT stored_name FROM attachments WHERE task_id=?', (tid,))]
    log_activity(b['id'], f'کارت «{t["title"]}» حذف شد.')
    db().execute('DELETE FROM tasks WHERE id=?', (tid,)); db().commit(); unlink_files(names)
    return done(b['id'])


# دیدگاه، چک‌لیست، پیوست
@app.route('/tasks/<int:tid>/comments', methods=['POST'])
@login_required
def add_comment(tid):
    t, b = task_or_404(tid); body = request.form.get('body', '').strip()
    if body:
        c = db(); c.execute('INSERT INTO comments(task_id,user_id,body,created_at) VALUES(?,?,?,?)', (tid, session['user_id'], body[:2000], now()))
        log_activity(b['id'], f'برای کارت «{t["title"]}» دیدگاه ثبت شد.', tid)
        targets = {r['user_id'] for r in q('SELECT DISTINCT user_id FROM comments WHERE task_id=?', (tid,))}
        if t['assigned_to']: targets.add(t['assigned_to'])
        for u in targets: notify(u, b['id'], tid, 'comment', f'کامنت جدید از {session["user_name"]}', f'در «{t["title"]}»')
        c.commit()
    return done(b['id'])


@app.route('/comments/<int:cid>/delete', methods=['POST'])
@login_required
def delete_comment(cid):
    cm = q1('SELECT * FROM comments WHERE id=?', (cid,))
    if not cm: abort(404)
    t, b = task_or_404(cm['task_id'])
    if cm['user_id'] != session['user_id'] and not board_admin(b): abort(403)
    db().execute('DELETE FROM comments WHERE id=?', (cid,)); db().commit(); return done(b['id'])


@app.route('/tasks/<int:tid>/checklist', methods=['POST'])
@login_required
def add_check(tid):
    t, b = task_or_404(tid); item = request.form.get('text', '').strip()
    if not board_admin(b): abort(403)
    if item:
        n = q1('SELECT COUNT(*) c FROM check_items WHERE task_id=?', (tid,))['c']
        db().execute('INSERT INTO check_items(task_id,text,position) VALUES(?,?,?)', (tid, item[:300], n)); db().commit()
    return done(b['id'])


def check_or_404(item_id):
    item = q1('SELECT * FROM check_items WHERE id=?', (item_id,))
    if not item: abort(404)
    t, b = task_or_404(item['task_id']); return item, t, b


@app.route('/checklist/<int:item_id>/toggle', methods=['POST'])
@login_required
def toggle_check(item_id):
    item, t, b = check_or_404(item_id)
    if not can_edit_task(t, b): abort(403)
    db().execute('UPDATE check_items SET done=? WHERE id=?', (0 if item['done'] else 1, item_id)); db().commit(); return done(b['id'])


@app.route('/checklist/<int:item_id>/delete', methods=['POST'])
@login_required
def delete_check(item_id):
    item, t, b = check_or_404(item_id)
    if not board_admin(b): abort(403)
    db().execute('DELETE FROM check_items WHERE id=?', (item_id,)); db().commit(); return done(b['id'])


@app.route('/tasks/<int:tid>/attachments', methods=['POST'])
@login_required
def upload_attachment(tid):
    t, b = task_or_404(tid)
    if not can_edit_task(t, b): abort(403)
    f = request.files.get('file')
    if f and f.filename:
        name = secure_filename(f.filename) or 'file'; ext = name.rsplit('.', 1)[-1].lower() if '.' in name else ''
        if ext not in ALLOWED:
            if is_fetch(): return jsonify(ok=False, error='نوع فایل مجاز نیست.'), 400
            flash('نوع فایل مجاز نیست.', 'error')
        else:
            stored = secrets.token_hex(12) + '.' + ext; f.save(os.path.join(UPLOAD_DIR, stored))
            db().execute('INSERT INTO attachments(task_id,user_id,filename,stored_name,created_at) VALUES(?,?,?,?,?)', (tid, session['user_id'], name, stored, now()))
            log_activity(b['id'], f'فایل «{name}» به کارت «{t["title"]}» پیوست شد.', tid); db().commit()
    return done(b['id'])


@app.route('/attachments/<int:aid>')
@login_required
def download_attachment(aid):
    a = q1('SELECT a.*,t.board_id FROM attachments a JOIN tasks t ON t.id=a.task_id WHERE a.id=?', (aid,))
    if not a: abort(404)
    board_or_404(a['board_id']); ext = a['stored_name'].rsplit('.', 1)[-1].lower()
    inline = request.args.get('inline') == '1' and ext in IMG_EXT
    return send_from_directory(UPLOAD_DIR, a['stored_name'], as_attachment=not inline, download_name=a['filename'])


@app.route('/attachments/<int:aid>/delete', methods=['POST'])
@login_required
def delete_attachment(aid):
    a = q1('SELECT a.*,t.board_id FROM attachments a JOIN tasks t ON t.id=a.task_id WHERE a.id=?', (aid,))
    if not a: abort(404)
    b = board_or_404(a['board_id'])
    if a['user_id'] != session['user_id'] and not board_admin(b): abort(403)
    db().execute('DELETE FROM attachments WHERE id=?', (aid,)); db().commit(); unlink_files([a['stored_name']])
    return done(b['id'])


# ───────────────────────── اعلان‌ها ─────────────────────────
@app.route('/notifications')
@login_required
def notifications():
    uid = session['user_id']
    rows = q('SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 60', (uid,))
    db().execute('UPDATE notifications SET seen=1 WHERE user_id=?', (uid,)); db().commit()
    return render_template('notifications.html', notifications=rows)


@app.route('/notifications/read', methods=['POST'])
@login_required
def notifications_read():
    db().execute('UPDATE notifications SET seen=1 WHERE user_id=?', (session['user_id'],)); db().commit()
    return done()


@app.route('/notifications/<int:nid>/go')
@login_required
def notification_go(nid):
    n = q1('SELECT * FROM notifications WHERE id=? AND user_id=?', (nid, session['user_id']))
    if not n: abort(404)
    db().execute('UPDATE notifications SET seen=1 WHERE id=?', (nid,)); db().commit()
    if n['board_id'] and n['task_id']: return redirect(url_for('board', board_id=n['board_id'], task=n['task_id']))
    if n['board_id']: return redirect(url_for('board', board_id=n['board_id']))
    return redirect(url_for('notifications'))


# ───────────────────────── تقویم، تیم، تنظیمات ─────────────────────────
@app.route('/calendar')
@login_required
def calendar_view():
    uid = session['user_id']; today = ir_today(); tj = g2j(today.year, today.month, today.day)
    y = request.args.get('y', type=int) or tj[0]; m = request.args.get('m', type=int) or tj[1]
    if not (1 <= m <= 12 and 1300 <= y <= 1700): y, m = tj[0], tj[1]
    mine = request.args.get('mine') == '1'; nd = jdays(y, m)
    first = date(*j2g(y, m, 1)); last = date(*j2g(y, m, nd))
    lead = (first.weekday() + 2) % 7; start = first - timedelta(days=lead)
    cells_n = ((lead + nd + 6) // 7) * 7; end = start + timedelta(days=cells_n - 1)
    sql = '''SELECT t.id,t.title,t.status,t.priority,t.deadline,t.board_id,b.title board_title FROM tasks t JOIN boards b ON b.id=t.board_id
             WHERE t.archived=0 AND b.archived=0 AND t.deadline BETWEEN ? AND ?
             AND (b.owner_id=? OR EXISTS(SELECT 1 FROM board_members bm WHERE bm.board_id=b.id AND bm.user_id=?))'''
    args = [start.isoformat(), end.isoformat(), uid, uid]
    if mine: sql += ' AND t.assigned_to=?'; args.append(uid)
    by_day = {}
    for r in q(sql + ' ORDER BY t.priority,t.id', args): by_day.setdefault(r['deadline'], []).append(r)
    cells = []
    for i in range(cells_n):
        d = start + timedelta(days=i)
        cells.append({'iso': d.isoformat(), 'jday': g2j(d.year, d.month, d.day)[2], 'in_month': first <= d <= last,
                      'today': d == today, 'tasks': by_day.get(d.isoformat(), [])})
    py, pm = (y, m - 1) if m > 1 else (y - 1, 12); ny, nm = (y, m + 1) if m < 12 else (y + 1, 1)
    return render_template('calendar.html', cells=cells, y=y, m=m, mine=mine, prev=(py, pm), next=(ny, nm), is_now=(y, m) == (tj[0], tj[1]))


@app.route('/team')
@login_required
def team():
    uid = session['user_id']
    ids = [r['id'] for r in q('SELECT id FROM boards WHERE archived=0 AND (? OR owner_id=? OR EXISTS(SELECT 1 FROM board_members bm WHERE bm.board_id=boards.id AND bm.user_id=?))', (int(is_admin()), uid, uid))]
    people = {}
    if ids:
        ph = ','.join('?' * len(ids))
        titles = {r['id']: r['title'] for r in q(f'SELECT id,title FROM boards WHERE id IN ({ph})', ids)}
        for r in q(f'SELECT bm.board_id,bm.role brole,u.id,u.name,u.email,u.role FROM board_members bm JOIN users u ON u.id=bm.user_id WHERE bm.board_id IN ({ph}) AND u.active=1', ids):
            p = people.setdefault(r['id'], {'id': r['id'], 'name': r['name'], 'email': r['email'], 'role': r['role'], 'boards': [], 'open': 0, 'done': 0})
            p['boards'].append({'title': titles[r['board_id']], 'id': r['board_id'], 'manager': r['brole'] == 'admin'})
        for r in q(f'SELECT assigned_to,status,COUNT(*) n FROM tasks WHERE board_id IN ({ph}) AND archived=0 AND assigned_to IS NOT NULL GROUP BY assigned_to,status', ids):
            if r['assigned_to'] in people: people[r['assigned_to']]['done' if r['status'] == 'done' else 'open'] += r['n']
    return render_template('team.html', people=sorted(people.values(), key=lambda p: p['name']))


@app.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    u = current_user(); uid = u['id']
    if request.method == 'POST':
        act = request.form.get('action')
        if act == 'profile':
            name = request.form.get('name', '').strip(); email = request.form.get('email', '').strip().lower()
            if not name or '@' not in email: flash('نام و ایمیل معتبر لازم است.', 'error')
            else:
                try:
                    db().execute('UPDATE users SET name=?,email=? WHERE id=?', (name, email, uid)); db().commit()
                    session['user_name'] = name; flash('پروفایل ذخیره شد.', 'success')
                except sqlite3.IntegrityError: flash('این ایمیل برای حساب دیگری ثبت شده است.', 'error')
        elif act == 'password':
            cur, new = request.form.get('current', ''), request.form.get('new', '')
            if not check_password_hash(u['password_hash'], cur): flash('رمز فعلی درست نیست.', 'error')
            elif len(new) < 6 or new != request.form.get('confirm', ''): flash('رمز جدید باید حداقل ۶ کاراکتر باشد و با تکرارش یکی باشد.', 'error')
            else:
                db().execute('UPDATE users SET password_hash=? WHERE id=?', (generate_password_hash(new), uid)); db().commit()
                flash('رمز عبور تغییر کرد.', 'success')
        return redirect(url_for('settings'))
    return render_template('settings.html')


# ───────────────────────── مدیریت سایت ─────────────────────────
@app.route('/admin')
@login_required
@admin_required
def admin():
    users = q('SELECT u.*,(SELECT COUNT(*) FROM board_members bm WHERE bm.user_id=u.id) board_count,(SELECT COUNT(*) FROM boards b WHERE b.owner_id=u.id) owned FROM users u ORDER BY id')
    boards = q('SELECT b.*,u.name owner_name,(SELECT COUNT(*) FROM tasks t WHERE t.board_id=b.id) task_count FROM boards b JOIN users u ON u.id=b.owner_id ORDER BY b.id DESC')
    return render_template('admin.html', users=users, boards=boards, reg_open=reg_open())


@app.route('/admin/registration', methods=['POST'])
@login_required
@admin_required
def admin_registration():
    db().execute("UPDATE settings SET value=? WHERE key='registration_open'", ('0' if reg_open() else '1',)); db().commit()
    return redirect(url_for('admin'))


@app.route('/admin/users/create', methods=['POST'])
@login_required
@admin_required
def admin_create_user():
    name = request.form.get('name', '').strip(); email = request.form.get('email', '').strip().lower()
    password = request.form.get('password', '').strip() or secrets.token_urlsafe(7)
    if not name or '@' not in email or len(password) < 6:
        flash('نام، ایمیل معتبر و رمز حداقل ۶ کاراکتری لازم است.', 'error')
    else:
        try:
            db().execute('INSERT INTO users(name,email,password_hash,created_at,role) VALUES(?,?,?,?,?)',
                         (name, email, generate_password_hash(password), now(), 'member')); db().commit()
            flash(f'کاربر «{name}» ساخته شد. ایمیل: {email} — رمز: {password}  (این رمز را برای او بفرستید؛ فقط همین یک‌بار نمایش داده می‌شود.)', 'success')
        except sqlite3.IntegrityError:
            flash('این ایمیل قبلاً ثبت شده است.', 'error')
    return redirect(url_for('admin'))


@app.route('/admin/users/<int:uid>/role', methods=['POST'])
@login_required
@admin_required
def admin_role(uid):
    role = request.form.get('role', 'member')
    if role not in ('admin', 'member') or uid == session['user_id']: abort(400)
    db().execute('UPDATE users SET role=? WHERE id=?', (role, uid)); db().commit(); return redirect(url_for('admin'))


@app.route('/admin/users/<int:uid>/active', methods=['POST'])
@login_required
@admin_required
def admin_active(uid):
    if uid == session['user_id']: abort(400)
    u = q1('SELECT active FROM users WHERE id=?', (uid,))
    if not u: abort(404)
    db().execute('UPDATE users SET active=? WHERE id=?', (0 if u['active'] else 1, uid)); db().commit(); return redirect(url_for('admin'))


@app.route('/admin/users/<int:uid>/reset', methods=['POST'])
@login_required
@admin_required
def admin_reset(uid):
    u = q1('SELECT name FROM users WHERE id=?', (uid,))
    if not u: abort(404)
    tmp = secrets.token_urlsafe(7)
    db().execute('UPDATE users SET password_hash=? WHERE id=?', (generate_password_hash(tmp), uid)); db().commit()
    flash(f'رمز موقت «{u["name"]}»: {tmp}  — فقط همین یک‌بار نمایش داده می‌شود.', 'success'); return redirect(url_for('admin'))


@app.route('/admin/users/<int:uid>/delete', methods=['POST'])
@login_required
@admin_required
def admin_delete_user(uid):
    if uid == session['user_id']: abort(400)
    if q1('SELECT 1 FROM boards WHERE owner_id=?', (uid,)):
        flash('این کاربر مالک برد است؛ ابتدا مالکیت یا خود برد را منتقل/حذف کنید.', 'error'); return redirect(url_for('admin'))
    names = [r[0] for r in q('SELECT stored_name FROM attachments WHERE user_id=?', (uid,))]
    db().execute('DELETE FROM users WHERE id=?', (uid,)); db().commit(); unlink_files(names)
    flash('کاربر حذف شد.', 'success'); return redirect(url_for('admin'))


@app.route('/admin/boards/<int:bid>/owner', methods=['POST'])
@login_required
@admin_required
def admin_board_owner(bid):
    new = request.form.get('owner_id', type=int)
    if not q1('SELECT 1 FROM boards WHERE id=?', (bid,)) or not q1('SELECT 1 FROM users WHERE id=? AND active=1', (new,)): abort(400)
    c = db(); c.execute('UPDATE boards SET owner_id=? WHERE id=?', (new, bid))
    c.execute("INSERT INTO board_members(board_id,user_id,role) VALUES(?,?,'admin') ON CONFLICT(board_id,user_id) DO UPDATE SET role='admin'", (bid, new)); c.commit()
    return redirect(url_for('admin'))


init_db()
if __name__ == '__main__':
    app.run(debug=False)
