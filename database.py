import sqlite3

DB = "anon.db"

def get_conn():
    return sqlite3.connect(DB)

def init_db():
    c = get_conn()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id     INTEGER PRIMARY KEY,
            username    TEXT,
            gender      TEXT DEFAULT 'any',
            age         INTEGER DEFAULT 0,
            status      TEXT DEFAULT 'idle',
            partner_id  INTEGER DEFAULT NULL,
            chats       INTEGER DEFAULT 0,
            rating_sum  REAL DEFAULT 0,
            rating_cnt  INTEGER DEFAULT 0,
            reports     INTEGER DEFAULT 0,
            banned      INTEGER DEFAULT 0,
            joined_at   TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS reports (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            from_id     INTEGER,
            target_id   INTEGER,
            created_at  TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS stats (
            id          INTEGER PRIMARY KEY,
            total_chats INTEGER DEFAULT 0
        );
        INSERT OR IGNORE INTO stats(id) VALUES(1);
    """)
    c.commit()
    c.close()

def q1(sql, p=()):
    c = get_conn(); r = c.execute(sql, p).fetchone(); c.close(); return r

def qall(sql, p=()):
    c = get_conn(); r = c.execute(sql, p).fetchall(); c.close(); return r

def exe(sql, p=()):
    c = get_conn(); c.execute(sql, p); c.commit(); c.close()

def upsert_user(user_id, username):
    exe("""INSERT INTO users(user_id, username) VALUES(?,?)
           ON CONFLICT(user_id) DO UPDATE SET username=excluded.username""",
        (user_id, username or ""))

def get_user(user_id):
    return q1("SELECT * FROM users WHERE user_id=?", (user_id,))

def set_gender(user_id, gender):
    exe("UPDATE users SET gender=? WHERE user_id=?", (gender, user_id))

def set_age(user_id, age):
    exe("UPDATE users SET age=? WHERE user_id=?", (age, user_id))

def set_status(user_id, status):
    exe("UPDATE users SET status=? WHERE user_id=?", (status, user_id))

def set_partner(user_id, partner_id):
    exe("UPDATE users SET partner_id=? WHERE user_id=?", (partner_id, user_id))

def get_waiting_filtered(gender_filter, age_min, age_max, exclude_id):
    return q1("""SELECT user_id FROM users
                 WHERE status='waiting' AND user_id != ?
                 AND (? = 'any' OR gender = ?)
                 AND (? = 0 OR (age >= ? AND age <= ?))
                 LIMIT 1""",
              (exclude_id, gender_filter, gender_filter, age_min, age_min, age_max))

def get_any_waiting(exclude_id):
    return q1("SELECT user_id FROM users WHERE status='waiting' AND user_id != ? LIMIT 1",
              (exclude_id,))

def inc_chats(user_id):
    exe("UPDATE users SET chats=chats+1 WHERE user_id=?", (user_id,))
    exe("UPDATE stats SET total_chats=total_chats+1 WHERE id=1")

def add_rating(user_id, stars):
    exe("UPDATE users SET rating_sum=rating_sum+?, rating_cnt=rating_cnt+1 WHERE user_id=?",
        (stars, user_id))

def add_report(from_id, target_id):
    exe("INSERT INTO reports(from_id, target_id) VALUES(?,?)", (from_id, target_id))
    exe("UPDATE users SET reports=reports+1 WHERE user_id=?", (target_id,))
    r = q1("SELECT reports FROM users WHERE user_id=?", (target_id,))
    if r and r[0] >= 3:
        exe("UPDATE users SET banned=1 WHERE user_id=?", (target_id,))

def ban_user(user_id):
    exe("UPDATE users SET banned=1 WHERE user_id=?", (user_id,))

def unban_user(user_id):
    exe("UPDATE users SET banned=0, reports=0 WHERE user_id=?", (user_id,))

def is_banned(user_id):
    r = q1("SELECT banned FROM users WHERE user_id=?", (user_id,))
    return r and r[0] == 1

def total_users():
    return q1("SELECT COUNT(*) FROM users")[0]

def online_count():
    return q1("SELECT COUNT(*) FROM users WHERE status != 'idle'")[0]

def get_stats():
    return q1("SELECT total_chats FROM stats WHERE id=1")

def get_rating(user_id):
    r = q1("SELECT rating_sum, rating_cnt FROM users WHERE user_id=?", (user_id,))
    if r and r[1] > 0:
        return round(r[0] / r[1], 1)
    return None
