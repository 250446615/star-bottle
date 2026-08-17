"""
星星情绪瓶子 · 后端服务
FastAPI + SQLite，实现两人共享同一个瓶子。
启动: uvicorn main:app --host 0.0.0.0 --port 8000
"""
import sqlite3, uuid, json, time, secrets, string, os
from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from contextlib import asynccontextmanager

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bottle.db")
STATIC_DIR = os.path.dirname(os.path.abspath(__file__))


def get_db():
    db = sqlite3.connect(DB_PATH, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL;")
    return db


@asynccontextmanager
async def lifespan(app):
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS bottles (
            id           TEXT PRIMARY KEY,
            invite_code  TEXT UNIQUE NOT NULL,
            created_at   INTEGER NOT NULL,
            owner_nick   TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS memberships (
            id          TEXT PRIMARY KEY,
            bottle_id   TEXT NOT NULL REFERENCES bottles(id),
            client_key  TEXT NOT NULL,
            nickname    TEXT NOT NULL DEFAULT '',
            created_at  INTEGER NOT NULL,
            UNIQUE(bottle_id, client_key)
        );
        CREATE TABLE IF NOT EXISTS letters (
            id            TEXT PRIMARY KEY,
            bottle_id     TEXT NOT NULL REFERENCES bottles(id),
            emotion_level INTEGER NOT NULL,
            emotion_label TEXT NOT NULL,
            star_colors   TEXT NOT NULL,
            content       TEXT NOT NULL,
            timestamp     INTEGER NOT NULL,
            resolution    TEXT NOT NULL DEFAULT '',
            updated_at    INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_letters_bottle ON letters(bottle_id, timestamp);
    """)
    db.commit()
    db.close()
    yield


app = FastAPI(lifespan=lifespan)


# ===== 请求模型 =====
class CreateBottleReq(BaseModel):
    nickname: str = ""


class JoinBottleReq(BaseModel):
    invite_code: str
    nickname: str = ""


class NewLetterReq(BaseModel):
    id: str
    emotionLevel: int
    emotionLabel: str
    starColors: dict
    content: str
    timestamp: int
    resolution: str = ""


class UpdateResolutionReq(BaseModel):
    resolution: str


# ===== 工具函数 =====
def gen_code():
    """生成6位邀请码（大写字母+数字，去除易混淆字符）"""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return ''.join(secrets.choice(alphabet) for _ in range(6))


def gen_key():
    """生成客户端密钥"""
    return uuid.uuid4().hex


def auth(client_key: str = Header(None, alias="X-Client-Key")) -> str:
    """校验身份，返回 bottle_id"""
    if not client_key:
        raise HTTPException(401, "缺少身份凭证")
    db = get_db()
    row = db.execute(
        "SELECT bottle_id FROM memberships WHERE client_key=?", (client_key,)
    ).fetchone()
    db.close()
    if not row:
        raise HTTPException(401, "身份凭证无效")
    return row["bottle_id"]


# ===== API 端点 =====

@app.post("/api/bottles")
def create_bottle(req: CreateBottleReq):
    """创建瓶子，返回邀请码和客户端密钥"""
    db = get_db()
    bid = uuid.uuid4().hex
    code = gen_code()
    now = int(time.time() * 1000)
    ck = gen_key()
    db.execute(
        "INSERT INTO bottles(id, invite_code, created_at, owner_nick) VALUES (?,?,?,?)",
        (bid, code, now, req.nickname.strip()[:20])
    )
    db.execute(
        "INSERT INTO memberships(id, bottle_id, client_key, nickname, created_at) VALUES (?,?,?,?,?)",
        (uuid.uuid4().hex, bid, ck, req.nickname.strip()[:20], now)
    )
    db.commit()
    db.close()
    return {"bottle_id": bid, "invite_code": code, "client_key": ck}


@app.post("/api/join")
def join_bottle(req: JoinBottleReq):
    """用邀请码加入瓶子"""
    db = get_db()
    code = req.invite_code.strip().upper()
    row = db.execute(
        "SELECT id FROM bottles WHERE invite_code=?", (code,)
    ).fetchone()
    if not row:
        db.close()
        raise HTTPException(404, "邀请码无效")
    ck = gen_key()
    now = int(time.time() * 1000)
    # 检查是否已满（两人上限）
    count = db.execute(
        "SELECT COUNT(*) AS c FROM memberships WHERE bottle_id=?", (row["id"],)
    ).fetchone()["c"]
    if count >= 2:
        db.close()
        raise HTTPException(403, "瓶子已满（仅支持两人共享）")
    db.execute(
        "INSERT INTO memberships(id, bottle_id, client_key, nickname, created_at) VALUES (?,?,?,?,?)",
        (uuid.uuid4().hex, row["id"], ck, req.nickname.strip()[:20], now)
    )
    db.commit()
    db.close()
    return {"bottle_id": row["id"], "client_key": ck}


@app.get("/api/bottles/{bid}/letters")
def get_letters(bid: str, bottle_id: str = Depends(auth)):
    """全量拉取信件"""
    if bottle_id != bid:
        raise HTTPException(403, "无权访问此瓶子")
    db = get_db()
    rows = db.execute(
        "SELECT id, emotion_level AS emotionLevel, emotion_label AS emotionLabel,"
        " star_colors AS starColors, content, timestamp, resolution, updated_at AS updatedAt"
        " FROM letters WHERE bottle_id=? ORDER BY timestamp",
        (bid,)
    ).fetchall()
    db.close()
    letters = []
    for r in rows:
        d = dict(r)
        d["starColors"] = json.loads(d["starColors"])
        letters.append(d)
    return {"letters": letters, "server_time": int(time.time() * 1000)}


@app.post("/api/bottles/{bid}/letters")
def add_letter(bid: str, req: NewLetterReq, bottle_id: str = Depends(auth)):
    """新增信件（幂等：重复 id 直接返回成功）"""
    if bottle_id != bid:
        raise HTTPException(403, "无权访问此瓶子")
    db = get_db()
    now = int(time.time() * 1000)
    exists = db.execute(
        "SELECT id FROM letters WHERE bottle_id=? AND id=?", (bid, req.id)
    ).fetchone()
    if not exists:
        db.execute(
            "INSERT INTO letters(id, bottle_id, emotion_level, emotion_label,"
            " star_colors, content, timestamp, resolution, updated_at)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (req.id, bid, req.emotionLevel, req.emotionLabel,
             json.dumps(req.starColors, ensure_ascii=False),
             req.content[:5000], req.timestamp, req.resolution, now)
        )
        db.commit()
    db.close()
    return {"ok": True, "id": req.id, "server_time": now}


@app.patch("/api/bottles/{bid}/letters/{lid}")
def update_resolution(bid: str, lid: str, req: UpdateResolutionReq, bottle_id: str = Depends(auth)):
    """更新信件的消解（resolution）"""
    if bottle_id != bid:
        raise HTTPException(403, "无权访问此瓶子")
    db = get_db()
    now = int(time.time() * 1000)
    cur = db.execute(
        "UPDATE letters SET resolution=?, updated_at=? WHERE bottle_id=? AND id=?",
        (req.resolution[:5000], now, bid, lid)
    )
    db.commit()
    db.close()
    if cur.rowcount == 0:
        raise HTTPException(404, "信件不存在")
    return {"ok": True, "updated_at": now}


@app.get("/api/bottles/{bid}/poll")
def poll(bid: str, since: int = 0, bottle_id: str = Depends(auth)):
    """增量轮询：返回 updated_at > since 的信件，分 new 和 changed 两组"""
    if bottle_id != bid:
        raise HTTPException(403, "无权访问此瓶子")
    db = get_db()
    rows = db.execute(
        "SELECT id, emotion_level AS emotionLevel, emotion_label AS emotionLabel,"
        " star_colors AS starColors, content, timestamp, resolution, updated_at AS updatedAt"
        " FROM letters WHERE bottle_id=? AND updated_at>? ORDER BY timestamp",
        (bid, since)
    ).fetchall()
    db.close()
    new_letters, changed = [], []
    for r in rows:
        d = dict(r)
        d["starColors"] = json.loads(d["starColors"])
        # 信件的创建时间晚于客户端上次同步时间 → 新建；否则是 resolution 变更
        if d["timestamp"] > since:
            new_letters.append(d)
        else:
            changed.append(d)
    return {"new": new_letters, "changed": changed, "server_time": int(time.time() * 1000)}


@app.get("/api/health")
def health():
    """健康检查"""
    return {"ok": True, "time": int(time.time() * 1000)}


# ===== 托管静态文件（前端与 API 同源）=====
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
