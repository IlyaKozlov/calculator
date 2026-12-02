from pathlib import Path

import uvicorn
import hashlib
import hmac
import secrets

from fastapi import Cookie, FastAPI, Form, HTTPException, Response
from pydantic import BaseModel, Field
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from calculator import Calculator
from db.db_factory import get_db

app = FastAPI(title="Калькулятор")
BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
SESSION_COOKIE = "calculator_session"


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-zА-Яа-яЁё0-9_.-]+$")
    password: str = Field(min_length=8, max_length=256)


def password_hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return f"pbkdf2_sha256$310000${salt.hex()}${digest.hex()}"


def password_matches(password: str, encoded: str) -> bool:
    try:
        _, iterations, salt, digest = encoded.split("$")
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations))
        return hmac.compare_digest(actual.hex(), digest)
    except (ValueError, TypeError):
        return False


def set_session(response: Response, user_id: int) -> None:
    token = secrets.token_urlsafe(32)
    db = get_db()
    db.create_session(hashlib.sha256(token.encode()).hexdigest(), user_id)
    response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax", max_age=604800, secure=False)


def current_user(session: str | None) -> dict:
    if not session:
        raise HTTPException(status_code=401, detail="Требуется авторизация")
    user = get_db().get_session_user(hashlib.sha256(session.encode()).hexdigest())
    if not user:
        raise HTTPException(status_code=401, detail="Недействительная или истекшая сессия")
    return user


@app.post("/auth/register", status_code=201)
def register(credentials: Credentials, response: Response):
    db = get_db()
    if db.get_user(credentials.username):
        raise HTTPException(status_code=409, detail="Логин уже занят")
    try:
        user_id = db.create_user(credentials.username, password_hash(credentials.password))
    except Exception as error:
        if "UNIQUE" in str(error).upper():
            raise HTTPException(status_code=409, detail="Логин уже занят")
        raise
    set_session(response, user_id)
    return {"id": user_id, "username": credentials.username}


@app.post("/auth/login")
def login(credentials: Credentials, response: Response):
    user = get_db().get_user(credentials.username)
    if not user or not password_matches(credentials.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Неверный логин или пароль")
    set_session(response, user["id"])
    return {"id": user["id"], "username": user["username"]}


@app.post("/auth/logout")
def logout(response: Response, calculator_session: str | None = Cookie(None, alias=SESSION_COOKIE)):
    if calculator_session:
        get_db().delete_session(hashlib.sha256(calculator_session.encode()).hexdigest())
    response.delete_cookie(SESSION_COOKIE)
    return {"status": "ok"}


@app.get("/auth/me")
def me(calculator_session: str | None = Cookie(None, alias=SESSION_COOKIE)):
    return current_user(calculator_session)


@app.get("/", response_class=FileResponse)
async def read_root():
    return FileResponse(BASE_DIR / "templates" / "index.html")


@app.post("/calculations")
async def calculate(
    firstNumber: float = Form(),
    secondNumber: float = Form(),
    operation: str = Form(),
    calculator_session: str | None = Cookie(None, alias=SESSION_COOKIE),
) -> float:
    user = None
    if calculator_session:
        user = current_user(calculator_session)
    operation = operation.strip()
    if operation in ("*", "/") and user is None:
        raise HTTPException(status_code=401, detail="Войдите, чтобы использовать эту операцию")
    db = get_db()
    calculator = Calculator()
    if operation == "+":
        result = calculator.add(firstNumber, secondNumber)
    elif operation == "-":
        result = calculator.subtract(firstNumber, secondNumber)
    elif operation == "*":
        result = calculator.multiply(firstNumber, secondNumber)
    elif operation == "/":
        try:
            result = calculator.divide(firstNumber, secondNumber)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    else:
        raise HTTPException(status_code=400, detail=f"Invalid operation {operation}")

    if user is not None:
        db.history_save(
            first_number=firstNumber,
            operation=operation,
            second_number=secondNumber,
            user_id=user["id"],
        )
    return result


@app.get("/history")
def get_history(
    operation: str | None = None,
    calculator_session: str | None = Cookie(None, alias=SESSION_COOKIE),
) -> list[dict]:
    user = current_user(calculator_session)
    return get_db().history_load(user_id=user["id"], operation=operation)


@app.delete("/history")
def clear_history(calculator_session: str | None = Cookie(None, alias=SESSION_COOKIE)) -> dict[str, str]:
    user = current_user(calculator_session)
    get_db().history_clear(user_id=user["id"])
    return {"status": "ok"}


@app.get("/favicon.ico")
def get_icon() -> FileResponse:
    return FileResponse(BASE_DIR / "static" / "favicon.ico")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=1743)
