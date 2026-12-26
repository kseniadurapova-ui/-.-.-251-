import json
import os
import re
import secrets
import sqlite3
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pwdlib import PasswordHash
from starlette.middleware.sessions import SessionMiddleware

from db import BASE, database, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="За столом", lifespan=lifespan)
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SECRET_KEY") or secrets.token_urlsafe(32),
    max_age=86400,
    https_only=os.getenv("SECURE_COOKIE") == "1",
)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")
passwords = PasswordHash.recommended()
translations = json.loads((BASE / "static" / "locales.json").read_text(encoding="utf-8"))
templates.env.globals.update(translations=translations, words=translations["ru"], stage=3, link=lambda path: path)
SIGN_IN = "/register?view=login"


def page(request, template, status=200, **data):
    if "csrf" not in request.session:
        request.session["csrf"] = secrets.token_urlsafe(24)
    with database() as db:
        games = db.execute("SELECT * FROM games ORDER BY id").fetchall()
    feedback_status = request.session.pop("feedback_status", "")
    return templates.TemplateResponse(
        request, template,
        {"games": games, "categories": dict.fromkeys(game["kind"] for game in games),
         "username": request.session.get("username"), "feedback_status": feedback_status, **data},
        status_code=status,
    )


def redirect(path):
    # После POST браузер запрашивает страницу обычным GET.
    return RedirectResponse(path, status_code=303)


def check_csrf(request: Request, csrf: Annotated[str, Form(max_length=64)]):
    token = request.session.get("csrf", "")
    if not token or not secrets.compare_digest(token.encode(), csrf.encode()):
        raise HTTPException(403, "Обновите страницу и повторите отправку.")


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return page(request, "index.html", active="home", title_key="home")


@app.get("/catalog", response_class=HTMLResponse)
def catalog(request: Request):
    return page(request, "catalog.html", active="catalog", title_key="catalog")


@app.get("/game/{game_id}", response_class=HTMLResponse)
def game_page(request: Request, game_id: int):
    with database() as db:
        game = db.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
    if game is None:
        raise HTTPException(404, "Игра не найдена.")
    return page(request, "game.html", game=game, title_key=f"g.{game_id}.title")


@app.get("/cart", response_class=HTMLResponse)
def cart(request: Request):
    user_id = request.session.get("user_id")
    with database() as db:
        items = db.execute("""
            SELECT games.id, games.title, games.price, cart.quantity, games.price * cart.quantity AS amount
            FROM cart JOIN games ON games.id = cart.game_id
            WHERE cart.user_id = ?
            ORDER BY games.id
        """, (user_id,)).fetchall()
    total = sum(item["amount"] for item in items)
    return page(request, "cart.html", active="cart", title_key="cart", items=items, total=total)


@app.post("/cart/add", dependencies=[Depends(check_csrf)])
def add_to_cart(request: Request, game_id: Annotated[int, Form()]):
    user_id = request.session.get("user_id")
    if user_id is None:
        return redirect(SIGN_IN)
    with database() as db:
        if db.execute("SELECT id FROM games WHERE id = ?", (game_id,)).fetchone() is None:
            raise HTTPException(404, "Игра не найдена.")
        # Если игра уже есть в корзине, увеличиваем количество одной операцией.
        db.execute("""
            INSERT INTO cart (user_id, game_id, quantity) VALUES (?, ?, 1)
            ON CONFLICT (user_id, game_id) DO UPDATE SET quantity = MIN(quantity + 1, 99)
        """, (user_id, game_id))
    return redirect("/cart")


@app.post("/cart/quantity", dependencies=[Depends(check_csrf)])
def change_quantity(
    request: Request,
    game_id: Annotated[int, Form()],
    delta: Annotated[int, Form(ge=-1, le=1)],
):
    user_id = request.session.get("user_id")
    if user_id is None:
        return redirect(SIGN_IN)
    with database() as db:
        # Один запрос меняет количество только у позиции текущего пользователя.
        db.execute("""
            UPDATE cart
            SET quantity = MIN(99, MAX(1, quantity + ?))
            WHERE user_id = ? AND game_id = ?
        """, (delta, user_id, game_id))
    return redirect("/cart")


@app.post("/cart/remove", dependencies=[Depends(check_csrf)])
def remove_from_cart(request: Request, game_id: Annotated[int, Form()]):
    user_id = request.session.get("user_id")
    if user_id is None:
        return redirect(SIGN_IN)
    with database() as db:
        db.execute("DELETE FROM cart WHERE user_id = ? AND game_id = ?", (user_id, game_id))
    return redirect("/cart")


@app.get("/contacts")
def contacts():
    return redirect("/#contacts")


@app.post("/contacts", response_class=HTMLResponse, dependencies=[Depends(check_csrf)])
def send_feedback(
    request: Request,
    name: Annotated[str, Form(max_length=60)],
    email: Annotated[str, Form(max_length=120)],
    message: Annotated[str, Form(max_length=800)],
):
    name, email, message = name.strip(), email.strip(), message.strip()
    if not name or not message or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return page(
            request, "index.html", status=400, active="home", title_key="home",
            feedback_status="feedback.error",
        )
    with database() as db:
        db.execute(
            "INSERT INTO feedback (name, email, message) VALUES (?, ?, ?)",
            (name, email, message),
        )
    request.session["feedback_status"] = "feedback.sent"
    return redirect("/#contacts")


def auth_page(request, sign_in=False, status=200, **data):
    return page(request, "auth.html", status=status, active="registration",
                title_key="login" if sign_in else "registration", sign_in=sign_in, **data)


@app.get("/register", response_class=HTMLResponse)
def register_form(request: Request, view: str = "", registered: bool = False):
    return auth_page(request, sign_in=view == "login", registered=registered)


@app.post("/register", response_class=HTMLResponse, dependencies=[Depends(check_csrf)])
def register(
    request: Request,
    login: Annotated[str, Form(max_length=24)],
    password: Annotated[str, Form(max_length=80)],
):
    login = login.strip().lower()
    if not re.fullmatch(r"[a-z0-9_]{3,24}", login) or len(password) < 8:
        return auth_page(request, status=400, error="auth.invalid")
    try:
        with database() as db:
            db.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (login, passwords.hash(password)),
            )
    except sqlite3.IntegrityError:
        return auth_page(request, status=409, error="auth.duplicate")
    return redirect(f"{SIGN_IN}&registered=1")


@app.get("/login")
def login_form(registered: bool = False):
    return redirect(f"{SIGN_IN}&registered=1" if registered else SIGN_IN)


@app.post("/login", response_class=HTMLResponse, dependencies=[Depends(check_csrf)])
def login_user(
    request: Request,
    login: Annotated[str, Form(max_length=24)],
    password: Annotated[str, Form(max_length=80)],
):
    with database() as db:
        user = db.execute("SELECT * FROM users WHERE username = ?", (login.strip().lower(),)).fetchone()
    if user is None or not passwords.verify(password, user["password_hash"]):
        return auth_page(request, sign_in=True, status=401, error="auth.bad_credentials")
    request.session.clear()
    request.session.update(user_id=user["id"], username=user["username"])
    return redirect("/catalog")


@app.post("/logout", dependencies=[Depends(check_csrf)])
def logout(request: Request):
    request.session.clear()
    return redirect("/")


@app.get("/health")
def health():
    return {"status": "ok"}
