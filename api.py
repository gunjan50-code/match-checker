"""The backend. Run it with: uvicorn api:app"""

import os
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, StringConstraints

import auth
import db
from checker import check_resume
from llm import GeminiClient, LLMError, MissingKeyError
from resume_reader import read_resume
from schemas import MatchResult

MAX_UPLOAD = 5 * 1024 * 1024
MAX_TEXT = 30_000


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.create_tables()
    yield


app = FastAPI(title="Match Checker", lifespan=lifespan)
bearer = HTTPBearer()

Username = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[A-Za-z0-9_.-]{3,30}$")]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=MAX_TEXT)]


class Credentials(BaseModel):
    username: Username
    password: str = Field(min_length=8, max_length=128)


class CheckRequest(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    resume: LongText
    job_post: LongText


class CheckSummary(BaseModel):
    id: int
    title: str
    created_at: str
    score: int | None


class SavedCheck(CheckSummary):
    job_post: str
    result: MatchResult


def get_llm():
    try:
        return GeminiClient()
    except MissingKeyError as exc:
        raise HTTPException(503, "The server has no GEMINI_API_KEY set.") from exc


def token_hash(credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]) -> str:
    return auth.hash_token(credentials.credentials)


def current_user(hashed: Annotated[str, Depends(token_hash)]) -> int:
    user_id = db.get_session_user(hashed)
    if user_id is None:
        raise HTTPException(401, "Please log in again.")
    return user_id


UserId = Annotated[int, Depends(current_user)]


@app.post("/register", status_code=201)
def register(body: Credentials):
    if not db.add_user(body.username, auth.hash_password(body.password)):
        raise HTTPException(409, "This username is taken.")
    return {"username": body.username}


@app.post("/login")
def login(body: Credentials):
    user = db.get_user(body.username)
    password_ok = auth.check_password(body.password, user["password_hash"] if user else auth.DUMMY_HASH)
    if not user or not password_ok:
        raise HTTPException(401, "Wrong username or password.")
    token = auth.new_token()
    db.add_session(auth.hash_token(token), user["id"])
    return {"token": token}


@app.post("/logout", status_code=204)
def logout(hashed: Annotated[str, Depends(token_hash)]):
    db.delete_session(hashed)


@app.post("/resume-text")
def resume_text(file: UploadFile, user_id: UserId):
    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "The file is larger than 5 MB.")
    try:
        return {"text": read_resume(file.filename or "", data)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/checks", status_code=201)
def create_check(body: CheckRequest, user_id: UserId, llm: Annotated[object, Depends(get_llm)]) -> SavedCheck:
    try:
        result = check_resume(llm, body.resume, body.job_post, use_search=os.environ.get("USE_SEARCH") == "1")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(502, f"{exc}. Please try again in a minute.") from exc
    check_id = db.add_check(user_id, body.title, body.job_post, result.score, result.model_dump_json())
    return read_check(check_id, user_id)


@app.get("/checks")
def list_checks(user_id: UserId) -> list[CheckSummary]:
    return [CheckSummary(**row) for row in db.list_checks(user_id)]


@app.get("/checks/{check_id}")
def read_check(check_id: int, user_id: UserId) -> SavedCheck:
    row = db.get_check(user_id, check_id)
    if row is None:
        raise HTTPException(404, "Check not found.")
    return SavedCheck(**row, result=MatchResult.model_validate_json(row["result_json"]))


@app.delete("/checks/{check_id}", status_code=204)
def remove_check(check_id: int, user_id: UserId):
    if not db.delete_check(user_id, check_id):
        raise HTTPException(404, "Check not found.")
