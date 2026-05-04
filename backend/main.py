"""
NutriScan AI – Flask Backend (Python 3.14 compatible)
SQLite via stdlib sqlite3, passwords via stdlib hashlib.scrypt.
"""
import sqlite3, json, os, hashlib, hmac, base64, re, time, secrets
from datetime import datetime, date, timedelta
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from jose import jwt, JWTError
from dotenv import load_dotenv

load_dotenv()

# ── Config ──────────────────────────────────────────────────
SECRET_KEY = os.getenv("SECRET_KEY", "nutriscan-secret-2024")
ALGORITHM  = "HS256"
# Cloud Run writes to /tmp (ephemeral). For persistence use Cloud SQL or mount a volume.
DB_PATH    = os.getenv("DB_PATH", os.path.join(os.path.dirname(__file__), "calorie_tracker.db"))
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
FRONTEND   = os.path.join(os.path.dirname(__file__), "..", "frontend")

# ── Password helpers (stdlib scrypt) ────────────────────────
def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1)
    return f"scrypt:{salt}:{dk.hex()}"

def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, dk_hex = stored.split(":")
        dk = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1)
        return hmac.compare_digest(dk.hex(), dk_hex)
    except Exception:
        return False

app = Flask(__name__, static_folder=None)
CORS(app, origins="*")


# ── Database ─────────────────────────────────────────────────
def get_db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    return con

def init_db():
    with get_db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            username TEXT UNIQUE NOT NULL,
            hashed_password TEXT NOT NULL,
            full_name TEXT,
            age INTEGER,
            gender TEXT,
            weight_kg REAL,
            height_cm REAL,
            activity_level TEXT DEFAULT 'moderate',
            profile_type TEXT DEFAULT 'general',
            daily_calorie_goal REAL,
            protein_goal_g REAL,
            carb_goal_g REAL,
            fat_goal_g REAL,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS food_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            food_name TEXT NOT NULL,
            portion_size TEXT,
            portion_grams REAL,
            calories REAL DEFAULT 0,
            protein_g REAL DEFAULT 0,
            carbs_g REAL DEFAULT 0,
            fat_g REAL DEFAULT 0,
            fiber_g REAL DEFAULT 0,
            sugar_g REAL DEFAULT 0,
            sodium_mg REAL DEFAULT 0,
            meal_type TEXT DEFAULT 'snack',
            ai_recognized INTEGER DEFAULT 0,
            ai_confidence REAL,
            notes TEXT,
            logged_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        """)

# Run DB init at import time so gunicorn workers initialise tables on startup
try:
    init_db()
except Exception as _e:
    print(f"[warn] init_db: {_e}")


# ── Auth helpers ─────────────────────────────────────────────
def make_token(user_id: int) -> str:
    exp = datetime.utcnow() + timedelta(days=7)
    return jwt.encode({"sub": str(user_id), "exp": exp}, SECRET_KEY, algorithm=ALGORITHM)

def decode_token(token: str):
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None

def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return jsonify({"detail": "Missing token"}), 401
        payload = decode_token(auth[7:])
        if not payload:
            return jsonify({"detail": "Invalid token"}), 401
        with get_db() as con:
            row = con.execute("SELECT * FROM users WHERE id=?", (payload["sub"],)).fetchone()
        if not row:
            return jsonify({"detail": "User not found"}), 401
        return f(dict(row), *args, **kwargs)
    return decorated

def user_out(u: dict) -> dict:
    return {k: u.get(k) for k in [
        "id","email","username","full_name","profile_type","age","gender",
        "weight_kg","height_cm","activity_level",
        "daily_calorie_goal","protein_goal_g","carb_goal_g","fat_goal_g","created_at"
    ]}

# ── Nutrition calculator ──────────────────────────────────────
ACTIVITY = {"sedentary":1.2,"light":1.375,"moderate":1.55,"active":1.725,"very_active":1.9}

def calc_goals(weight_kg, height_cm, age, gender, activity_level, profile_type):
    bmr = (10*weight_kg)+(6.25*height_cm)-(5*age)+(5 if gender=="male" else -161)
    tdee = bmr * ACTIVITY.get(activity_level, 1.55)
    if profile_type == "diabetic":
        cal = tdee * 0.95; p,c,f = 0.30,0.35,0.35
    elif profile_type == "gym":
        cal = tdee * 1.10; p,c,f = 0.35,0.40,0.25
    else:
        cal = tdee; p,c,f = 0.25,0.50,0.25
    return {
        "daily_calorie_goal": round(cal,1),
        "protein_goal_g":     round(cal*p/4,1),
        "carb_goal_g":        round(cal*c/4,1),
        "fat_goal_g":         round(cal*f/9,1),
    }

def make_recommendations(profile, cal, cal_goal, prot, prot_g, carb, carb_g, fat, fat_g, fiber=0, sugar=0):
    recs, pct = [], (cal/cal_goal*100) if cal_goal else 0
    rem = cal_goal - cal
    if pct < 40:   recs.append(f"You've consumed only {pct:.0f}% of daily calories. Add {rem:.0f} kcal more.")
    elif pct > 110: recs.append(f"Exceeded calorie goal by {cal-cal_goal:.0f} kcal. Consider lighter meals.")
    elif pct >= 90: recs.append("Great job! You're on track with your daily calorie goal.")
    else:           recs.append(f"{rem:.0f} kcal remaining today. Keep going!")
    if profile == "general":
        if prot < prot_g*0.6: recs.append("Boost protein with eggs, chicken, legumes, or Greek yogurt.")
        if carb > carb_g*1.2: recs.append("High carb intake. Balance with oats, quinoa, sweet potatoes.")
        if fiber < 15:        recs.append("Aim for 25-30g fibre/day. Add vegetables, fruits, whole grains.")
    elif profile == "diabetic":
        if sugar > 25: recs.append(f"Sugar intake {sugar:.1f}g exceeds 25g limit. Avoid sweetened drinks.")
        if carb > carb_g*1.1: recs.append("Carbs above diabetic threshold. Choose low-GI foods like lentils, brown rice.")
        if fiber < 20: recs.append("Increase fibre to 25-35g/day to regulate blood sugar. Add greens and chia seeds.")
        recs.append("Space meals every 3-4 hours to maintain stable blood glucose.")
    elif profile == "gym":
        if prot < prot_g*0.8: recs.append(f"Protein deficit of {prot_g-prot:.1f}g. Add protein shake or chicken breast.")
        if carb < carb_g*0.6: recs.append("Low carbs will impact performance. Eat rice, pasta, or bananas pre/post workout.")
        if cal < cal_goal*0.8: recs.append("Significant calorie deficit can hinder muscle growth. Add a high-protein meal.")
        recs.append("Drink 2.5-3L water/day for optimal performance and recovery.")
    return recs[:5]

# ── Food database ─────────────────────────────────────────────
FOODS = {
    "apple":{"calories":95,"protein_g":0.5,"carbs_g":25,"fat_g":0.3,"fiber_g":4.4,"sugar_g":19,"sodium_mg":2,"portion":"1 medium (182g)","grams":182},
    "banana":{"calories":105,"protein_g":1.3,"carbs_g":27,"fat_g":0.4,"fiber_g":3.1,"sugar_g":14,"sodium_mg":1,"portion":"1 medium (118g)","grams":118},
    "rice":{"calories":206,"protein_g":4.3,"carbs_g":45,"fat_g":0.4,"fiber_g":0.6,"sugar_g":0,"sodium_mg":1,"portion":"1 cup cooked (186g)","grams":186},
    "chicken breast":{"calories":165,"protein_g":31,"carbs_g":0,"fat_g":3.6,"fiber_g":0,"sugar_g":0,"sodium_mg":74,"portion":"100g","grams":100},
    "chicken":{"calories":239,"protein_g":27,"carbs_g":0,"fat_g":14,"fiber_g":0,"sugar_g":0,"sodium_mg":77,"portion":"100g","grams":100},
    "egg":{"calories":78,"protein_g":6,"carbs_g":0.6,"fat_g":5,"fiber_g":0,"sugar_g":0.6,"sodium_mg":62,"portion":"1 large (50g)","grams":50},
    "eggs":{"calories":156,"protein_g":12,"carbs_g":1.2,"fat_g":10,"fiber_g":0,"sugar_g":1.2,"sodium_mg":124,"portion":"2 large (100g)","grams":100},
    "salmon":{"calories":208,"protein_g":20,"carbs_g":0,"fat_g":13,"fiber_g":0,"sugar_g":0,"sodium_mg":59,"portion":"100g","grams":100},
    "tuna":{"calories":132,"protein_g":29,"carbs_g":0,"fat_g":1.2,"fiber_g":0,"sugar_g":0,"sodium_mg":42,"portion":"100g","grams":100},
    "bread":{"calories":79,"protein_g":2.7,"carbs_g":15,"fat_g":1,"fiber_g":0.6,"sugar_g":1.4,"sodium_mg":144,"portion":"1 slice (30g)","grams":30},
    "oatmeal":{"calories":166,"protein_g":5.9,"carbs_g":28,"fat_g":3.6,"fiber_g":4,"sugar_g":1.1,"sodium_mg":9,"portion":"1 cup (234g)","grams":234},
    "milk":{"calories":149,"protein_g":8,"carbs_g":12,"fat_g":8,"fiber_g":0,"sugar_g":12,"sodium_mg":105,"portion":"1 cup (244ml)","grams":244},
    "yogurt":{"calories":100,"protein_g":17,"carbs_g":6,"fat_g":0.7,"fiber_g":0,"sugar_g":6,"sodium_mg":65,"portion":"170g","grams":170},
    "pasta":{"calories":220,"protein_g":8,"carbs_g":43,"fat_g":1.3,"fiber_g":2.5,"sugar_g":0.6,"sodium_mg":1,"portion":"1 cup cooked (140g)","grams":140},
    "pizza":{"calories":285,"protein_g":12,"carbs_g":36,"fat_g":10,"fiber_g":2.3,"sugar_g":3.6,"sodium_mg":640,"portion":"1 slice (107g)","grams":107},
    "burger":{"calories":540,"protein_g":30,"carbs_g":40,"fat_g":28,"fiber_g":1.5,"sugar_g":8,"sodium_mg":900,"portion":"1 burger (220g)","grams":220},
    "salad":{"calories":150,"protein_g":5,"carbs_g":12,"fat_g":9,"fiber_g":4,"sugar_g":4,"sodium_mg":250,"portion":"1 bowl (300g)","grams":300},
    "potato":{"calories":161,"protein_g":4.3,"carbs_g":37,"fat_g":0.2,"fiber_g":3.8,"sugar_g":1.7,"sodium_mg":17,"portion":"1 medium (173g)","grams":173},
    "broccoli":{"calories":55,"protein_g":3.7,"carbs_g":11,"fat_g":0.6,"fiber_g":5.1,"sugar_g":2.6,"sodium_mg":64,"portion":"1 cup (156g)","grams":156},
    "almonds":{"calories":164,"protein_g":6,"carbs_g":6,"fat_g":14,"fiber_g":3.5,"sugar_g":1.2,"sodium_mg":0,"portion":"1 oz (28g)","grams":28},
    "paneer":{"calories":265,"protein_g":18,"carbs_g":3.4,"fat_g":20,"fiber_g":0,"sugar_g":0,"sodium_mg":350,"portion":"100g","grams":100},
    "dal":{"calories":230,"protein_g":17,"carbs_g":38,"fat_g":1,"fiber_g":15,"sugar_g":2,"sodium_mg":400,"portion":"1 cup (198g)","grams":198},
    "roti":{"calories":71,"protein_g":2.7,"carbs_g":15,"fat_g":0.4,"fiber_g":2.7,"sugar_g":0,"sodium_mg":1,"portion":"1 roti (30g)","grams":30},
    "chapati":{"calories":71,"protein_g":2.7,"carbs_g":15,"fat_g":0.4,"fiber_g":2.7,"sugar_g":0,"sodium_mg":1,"portion":"1 chapati (30g)","grams":30},
    "biryani":{"calories":350,"protein_g":15,"carbs_g":52,"fat_g":10,"fiber_g":2.5,"sugar_g":2,"sodium_mg":550,"portion":"1 serving (300g)","grams":300},
    "dosa":{"calories":133,"protein_g":3.5,"carbs_g":25,"fat_g":2.5,"fiber_g":1,"sugar_g":0,"sodium_mg":170,"portion":"1 dosa (90g)","grams":90},
    "idli":{"calories":39,"protein_g":1.7,"carbs_g":8,"fat_g":0.2,"fiber_g":0.4,"sugar_g":0,"sodium_mg":150,"portion":"1 idli (40g)","grams":40},
    "samosa":{"calories":262,"protein_g":5,"carbs_g":28,"fat_g":14,"fiber_g":2,"sugar_g":1,"sodium_mg":450,"portion":"1 medium (115g)","grams":115},
    "protein shake":{"calories":150,"protein_g":25,"carbs_g":8,"fat_g":2,"fiber_g":1,"sugar_g":4,"sodium_mg":200,"portion":"1 scoop (35g)","grams":35},
    "mango":{"calories":135,"protein_g":1,"carbs_g":35,"fat_g":0.6,"fiber_g":3.7,"sugar_g":31,"sodium_mg":2,"portion":"1 cup (165g)","grams":165},
    "orange":{"calories":62,"protein_g":1.2,"carbs_g":15,"fat_g":0.2,"fiber_g":3.1,"sugar_g":12,"sodium_mg":0,"portion":"1 medium (131g)","grams":131},
    "beef":{"calories":250,"protein_g":26,"carbs_g":0,"fat_g":15,"fiber_g":0,"sugar_g":0,"sodium_mg":72,"portion":"100g","grams":100},
    "cheese":{"calories":113,"protein_g":7,"carbs_g":0.4,"fat_g":9,"fiber_g":0,"sugar_g":0.1,"sodium_mg":174,"portion":"30g slice","grams":30},
    "peanut butter":{"calories":188,"protein_g":8,"carbs_g":6,"fat_g":16,"fiber_g":1.9,"sugar_g":3.4,"sodium_mg":147,"portion":"2 tbsp (32g)","grams":32},
    "french fries":{"calories":312,"protein_g":3.4,"carbs_g":41,"fat_g":15,"fiber_g":3.8,"sugar_g":0,"sodium_mg":210,"portion":"medium (117g)","grams":117},
}

def search_food(name):
    n = name.lower().strip()
    if n in FOODS: return FOODS[n]
    for k,v in FOODS.items():
        if k in n or n in k: return v
    return None

# ── Gemini REST helper (no SDK needed – Python 3.14 compatible) ─────────────
import urllib.request, urllib.error

def _gemini_post(payload: dict) -> dict | None:
    """POST to Gemini 1.5-flash generateContent endpoint via stdlib urllib."""
    if not GEMINI_KEY:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
    data = json.dumps(payload).encode()
    req  = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        print(f"Gemini HTTP {e.code}: {e.read().decode()[:400]}")
        return None
    except Exception as e:
        print(f"Gemini error: {e}")
        return None

def _text_from_response(resp: dict) -> str | None:
    try:
        return resp["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        return None

def ai_lookup_food(food_name: str, portion_size: str = "100g") -> dict | None:
    """Ask Gemini text API to estimate nutrition for any food by name + portion."""
    payload = {"contents": [{"parts": [{"text":
        f'Give me accurate nutrition facts for: "{food_name}", portion: "{portion_size}".\n'
        f'Return ONLY valid JSON, no markdown:\n'
        f'{{"food_name":"{food_name}","portion_size":"{portion_size}","portion_grams":100,"calories":200,"protein_g":10,"carbs_g":25,"fat_g":5,"fiber_g":3,"sugar_g":5,"sodium_mg":100,"confidence":0.9}}\n'
        f'Use real USDA-level data. Return only the JSON object.'
    }]}]}
    resp = _gemini_post(payload)
    if not resp: return None
    text = _text_from_response(resp)
    if not text: return None
    text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text.strip())
    try:
        return json.loads(text)
    except Exception:
        return None

# ── AI Food scan (Gemini) ─────────────────────────────────────
def scan_with_gemini(image_bytes):
    if not GEMINI_KEY:
        return None
    b64 = base64.b64encode(image_bytes).decode()
    prompt = (
        'Analyze this food image. Return ONLY valid JSON, no markdown:\n'
        '{"recognized":true,"description":"brief description","items":[{"name":"Food","portion_size":"100g","portion_grams":100,"calories":200,"protein_g":5,"carbs_g":30,"fat_g":8,"fiber_g":3,"sugar_g":10,"sodium_mg":150,"confidence":0.90}]}\n'
        'If no food visible set recognized:false and items:[].'
    )
    payload = {"contents": [{"parts": [
        {"text": prompt},
        {"inline_data": {"mime_type": "image/jpeg", "data": b64}}
    ]}]}
    resp = _gemini_post(payload)
    if not resp: return None
    text = _text_from_response(resp)
    if not text: return None
    text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text.strip())
    try:
        return json.loads(text)
    except Exception:
        return None

# ── Routes: Auth ──────────────────────────────────────────────
@app.post("/api/auth/register")
def register():
    d = request.json or {}
    email    = (d.get("email") or "").strip().lower()
    username = (d.get("username") or "").strip()
    password = d.get("password") or ""
    if not email or not username or len(password) < 6:
        return jsonify({"detail":"Email, username and password (min 6 chars) required"}), 400
    with get_db() as con:
        if con.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            return jsonify({"detail":"Email already registered"}), 400
        if con.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
            return jsonify({"detail":"Username already taken"}), 400
        cur = con.execute(
            "INSERT INTO users(email,username,hashed_password,full_name) VALUES(?,?,?,?)",
            (email, username, hash_password(password), d.get("full_name"))
        )
        uid = cur.lastrowid
        user = dict(con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())
    return jsonify({"access_token": make_token(uid), "token_type":"bearer", "user": user_out(user)})

@app.post("/api/auth/login")
def login():
    d = request.json or {}
    email = (d.get("email") or "").strip().lower()
    with get_db() as con:
        row = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not row or not verify_password(d.get("password",""), row["hashed_password"]):
        return jsonify({"detail":"Invalid email or password"}), 401
    user = dict(row)
    return jsonify({"access_token": make_token(user["id"]), "token_type":"bearer", "user": user_out(user)})

@app.get("/api/auth/me")
@require_auth
def get_me(current_user):
    return jsonify(user_out(current_user))

@app.put("/api/auth/profile")
@require_auth
def setup_profile(current_user):
    d = request.json or {}
    pt  = d.get("profile_type","general")
    age = int(d.get("age",30))
    gen = d.get("gender","male")
    wt  = float(d.get("weight_kg",70))
    ht  = float(d.get("height_cm",170))
    act = d.get("activity_level","moderate")
    goals = calc_goals(wt,ht,age,gen,act,pt)
    with get_db() as con:
        con.execute("""UPDATE users SET profile_type=?,age=?,gender=?,weight_kg=?,height_cm=?,
            activity_level=?,full_name=COALESCE(?,full_name),
            daily_calorie_goal=?,protein_goal_g=?,carb_goal_g=?,fat_goal_g=? WHERE id=?""",
            (pt,age,gen,wt,ht,act,d.get("full_name"),
             goals["daily_calorie_goal"],goals["protein_goal_g"],goals["carb_goal_g"],goals["fat_goal_g"],
             current_user["id"]))
        user = dict(con.execute("SELECT * FROM users WHERE id=?", (current_user["id"],)).fetchone())
    return jsonify(user_out(user))

# ── Routes: Food ──────────────────────────────────────────────
@app.post("/api/food/scan")
@require_auth
def scan_food(current_user):
    if "file" not in request.files:
        return jsonify({"detail":"No file provided"}), 400
    f = request.files["file"]
    if not f.content_type.startswith("image/"):
        return jsonify({"detail":"Only image files accepted"}), 400
    data = f.read()
    if len(data) > 10*1024*1024:
        return jsonify({"detail":"Image too large (max 10MB)"}), 400

    result = scan_with_gemini(data)
    if result and result.get("recognized") and result.get("items"):
        items = result["items"]
        return jsonify({
            "recognized": True,
            "items": items,
            "total_calories":  round(sum(i.get("calories",0)  for i in items),1),
            "total_protein_g": round(sum(i.get("protein_g",0) for i in items),1),
            "total_carbs_g":   round(sum(i.get("carbs_g",0)   for i in items),1),
            "total_fat_g":     round(sum(i.get("fat_g",0)     for i in items),1),
            "description": result.get("description","AI identified food items"),
        })
    return jsonify({"recognized":False,"items":[],"total_calories":0,
                    "total_protein_g":0,"total_carbs_g":0,"total_fat_g":0,
                    "description":"Could not identify food. Please search or add manually."})

@app.get("/api/food/lookup")
@require_auth
def lookup_food(current_user):
    name = request.args.get("food_name","")
    portion = request.args.get("portion","100g")
    row = search_food(name)
    if row:
        return jsonify({**row, "food_name": name, "source": "database"})
    # fallback to AI
    ai = ai_lookup_food(name, portion)
    if ai:
        return jsonify({**ai, "source": "ai"})
    return jsonify({"detail": f"'{name}' not found"}), 404

@app.post("/api/food/ai-lookup")
@require_auth
def ai_lookup_endpoint(current_user):
    d = request.json or {}
    food_name = d.get("food_name","")
    portion   = d.get("portion_size","100g")
    if not food_name:
        return jsonify({"detail":"food_name required"}), 400
    # try local first
    row = search_food(food_name)
    if row:
        return jsonify({**row, "food_name": food_name, "source": "database"})
    ai = ai_lookup_food(food_name, portion)
    if ai:
        return jsonify({**ai, "source": "ai"})
    return jsonify({"detail": "Could not find nutrition data"}), 404

@app.post("/api/food/log")
@require_auth
def log_food(current_user):
    d = request.json or {}
    with get_db() as con:
        cur = con.execute("""INSERT INTO food_logs
            (user_id,food_name,portion_size,portion_grams,calories,protein_g,carbs_g,
             fat_g,fiber_g,sugar_g,sodium_mg,meal_type,ai_recognized,notes)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,0,?)""",
            (current_user["id"], d.get("food_name","Unknown"),
             d.get("portion_size"), d.get("portion_grams"),
             float(d.get("calories",0)), float(d.get("protein_g",0)),
             float(d.get("carbs_g",0)), float(d.get("fat_g",0)),
             float(d.get("fiber_g",0)), float(d.get("sugar_g",0)),
             float(d.get("sodium_mg",0)), d.get("meal_type","snack"),
             d.get("notes")))
        row = dict(con.execute("SELECT * FROM food_logs WHERE id=?", (cur.lastrowid,)).fetchone())
    return jsonify(row)

@app.delete("/api/food/log/<int:log_id>")
@require_auth
def delete_log(current_user, log_id):
    with get_db() as con:
        row = con.execute("SELECT 1 FROM food_logs WHERE id=? AND user_id=?",
                          (log_id, current_user["id"])).fetchone()
        if not row:
            return jsonify({"detail":"Not found"}), 404
        con.execute("DELETE FROM food_logs WHERE id=?", (log_id,))
    return jsonify({"message":"Deleted"})

@app.get("/api/food/logs/today")
@require_auth
def today_logs(current_user):
    today = date.today().isoformat()
    with get_db() as con:
        rows = con.execute(
            "SELECT * FROM food_logs WHERE user_id=? AND date(logged_at)=? ORDER BY logged_at DESC",
            (current_user["id"], today)).fetchall()
    logs = [dict(r) for r in rows]
    tc = sum(l["calories"] for l in logs)
    tp = sum(l["protein_g"] for l in logs)
    tcarb = sum(l["carbs_g"] for l in logs)
    tf = sum(l["fat_g"] for l in logs)
    tfib = sum(l["fiber_g"] or 0 for l in logs)
    tsug = sum(l["sugar_g"] or 0 for l in logs)
    u = current_user
    cg  = u["daily_calorie_goal"] or 2000
    pg  = u["protein_goal_g"] or 50
    cbg = u["carb_goal_g"] or 250
    fg  = u["fat_goal_g"] or 65
    recs = make_recommendations(
        u.get("profile_type","general"), tc,cg, tp,pg, tcarb,cbg, tf,fg, tfib, tsug
    ) if u.get("daily_calorie_goal") else []
    return jsonify({
        "date":today,
        "total_calories":round(tc,1),"total_protein_g":round(tp,1),
        "total_carbs_g":round(tcarb,1),"total_fat_g":round(tf,1),
        "total_fiber_g":round(tfib,1),"total_sugar_g":round(tsug,1),
        "calorie_goal":cg,"protein_goal_g":pg,"carb_goal_g":cbg,"fat_goal_g":fg,
        "calorie_percentage":round(tc/cg*100,1),
        "protein_percentage":round(tp/pg*100,1),
        "carb_percentage":round(tcarb/cbg*100,1),
        "fat_percentage":round(tf/fg*100,1),
        "meals":logs,"recommendations":recs,
    })

@app.get("/api/food/history")
@require_auth
def food_history(current_user):
    with get_db() as con:
        rows = con.execute(
            "SELECT * FROM food_logs WHERE user_id=? ORDER BY logged_at DESC LIMIT 100",
            (current_user["id"],)).fetchall()
    by_date = {}
    for r in rows:
        d = r["logged_at"][:10]
        if d not in by_date:
            by_date[d] = {"calories":0,"protein_g":0,"carbs_g":0,"fat_g":0,"entries":0}
        by_date[d]["calories"]  += r["calories"]
        by_date[d]["protein_g"] += r["protein_g"]
        by_date[d]["carbs_g"]   += r["carbs_g"]
        by_date[d]["fat_g"]     += r["fat_g"]
        by_date[d]["entries"]   += 1
    hist = [{"date":k,**v} for k,v in sorted(by_date.items(),reverse=True)[:7]]
    return jsonify({"history":hist,"calorie_goal":current_user.get("daily_calorie_goal") or 2000})

@app.get("/api/health")
def health(): return jsonify({"status":"ok","service":"NutriScan AI"})

# ── Serve frontend ────────────────────────────────────────────
@app.get("/")
def index():
    return send_from_directory(FRONTEND, "index.html")

@app.get("/assets/<path:filename>")
def assets(filename):
    return send_from_directory(os.path.join(FRONTEND,"assets"), filename)

# ── Entry point ───────────────────────────────────────────────
if __name__ == "__main__":
    init_db()
    port = int(os.getenv("PORT", 8000))
    debug = os.getenv("FLASK_ENV", "production") == "development"
    print(f"\n[*] NutriScan AI running at http://0.0.0.0:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=debug)
