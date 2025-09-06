import os
import sqlite3
from flask import Flask, render_template, request, jsonify, g, Response

DATABASE = os.environ.get("DATABASE_URL", "ratings.db")
ENTRANTS = ["Javier","Lindsay","Yesenia","Bryan","Viviana","Bernie","Rogelio","Daniella","Colleen","Justin","Paige","Nic","Martha"]

app = Flask(__name__, static_folder="static", template_folder="templates")

def get_db():
    db = getattr(g, "_db", None)
    if db is None:
        db = g._db = sqlite3.connect(DATABASE, check_same_thread=False)
        db.row_factory = sqlite3.Row
    return db

def init_db():
    db = get_db()
    db.execute("""
        CREATE TABLE IF NOT EXISTS ratings(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entrant_index INTEGER NOT NULL,
            taste INTEGER NOT NULL CHECK(taste BETWEEN 1 AND 5),
            presentation INTEGER NOT NULL CHECK(presentation BETWEEN 1 AND 5),
            easy INTEGER NOT NULL CHECK(easy BETWEEN 1 AND 5),
            judge TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    db.commit()

@app.teardown_appcontext
def close_db(exception):
    db = getattr(g, "_db", None)
    if db is not None:
        db.close()

with app.app_context():
    init_db()

@app.route("/")
def home():
    return render_template("index.html", entrants=ENTRANTS, title="2025 GAME DAY MASTER CHEF COMPETITION CHALLENGE")

@app.route("/api/rate", methods=["POST"])
def api_rate():
    data = request.get_json(silent=True) or {}
    try:
        entrant_index = int(data.get("entrant_index"))
        taste = int(data.get("taste"))
        presentation = int(data.get("presentation"))
        easy = int(data.get("easy"))
        judge = (data.get("judge") or "").strip()[:50] or None
    except Exception:
        return jsonify({"ok": False, "error": "Invalid payload"}), 400

    if not (0 <= entrant_index < len(ENTRANTS)):
        return jsonify({"ok": False, "error": "Invalid entrant"}), 400
    for v in (taste, presentation, easy):
        if v < 1 or v > 5:
            return jsonify({"ok": False, "error": "Scores must be 1–5"}), 400

    db = get_db()
    db.execute(
        "INSERT INTO ratings (entrant_index, taste, presentation, easy, judge) VALUES (?,?,?,?,?)",
        (entrant_index, taste, presentation, easy, judge),
    )
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/leaderboard")
def api_leaderboard():
    db = get_db()
    rows = db.execute("""
        SELECT entrant_index,
               COUNT(*) AS votes,
               AVG(taste) AS avg_taste,
               AVG(presentation) AS avg_presentation,
               AVG(easy) AS avg_easy,
               AVG(taste + presentation + easy) AS avg_total
        FROM ratings
        GROUP BY entrant_index
        ORDER BY avg_total DESC
    """).fetchall()

    out = []
    for r in rows:
        out.append({
            "name": ENTRANTS[r["entrant_index"]],
            "votes": r["votes"],
            "avg_taste": round(r["avg_taste"], 2) if r["avg_taste"] is not None else 0,
            "avg_presentation": round(r["avg_presentation"], 2) if r["avg_presentation"] is not None else 0,
            "avg_easy": round(r["avg_easy"], 2) if r["avg_easy"] is not None else 0,
            "avg_total": round(r["avg_total"], 2) if r["avg_total"] is not None else 0
        })
    return jsonify(out)

@app.route("/export.csv")
def export_csv():
    db = get_db()
    rows = db.execute("""
        SELECT id, entrant_index, taste, presentation, easy, judge, created_at
        FROM ratings
        ORDER BY created_at ASC
    """).fetchall()

    def generate():
        header = ["id","entrant_name","taste","presentation","easy","judge","created_at"]
        yield ",".join(header) + "\n"
        for r in rows:
            name = ENTRANTS[r["entrant_index"]]
            line = [
                str(r["id"]),
                '"' + name.replace('"','""') + '"',
                str(r["taste"]),
                str(r["presentation"]),
                str(r["easy"]),
                '"' + (r["judge"] or "").replace('"','""') + '"',
                str(r["created_at"])
            ]
            yield ",".join(line) + "\n"

    return Response(generate(), mimetype="text/csv")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
