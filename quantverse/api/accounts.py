"""Sign-in, and the one place that decides who may call what."""
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .. import accounts
from ..accounts import Preferences, Refused, Session, User
from ..ai import conversations
from ..config import settings

COOKIE = "qv_session"
# Everything else under /v1 needs a signed-in user, including endpoints added later.
PUBLIC = {"/v1/health", "/v1/auth/signup", "/v1/auth/login", "/v1/auth/logout"}

router = APIRouter(prefix="/v1", tags=["account"])


def guard(request: Request) -> None:
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin and origin not in settings.cors_origins \
            and urlsplit(origin).netloc != request.headers.get("host"):
        raise HTTPException(403, "This request came from another site.")
    path = request.url.path
    if not path.startswith("/v1/") or path in PUBLIC:
        return
    token = request.cookies.get(COOKIE)
    request.state.user = accounts.signed_in(token) if token else None
    if request.state.user is None:
        raise HTTPException(401, "Please sign in.")


def current(request: Request) -> User:
    return request.state.user


Me = Annotated[User, Depends(current)]


class SignIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


class SignUp(SignIn):
    name: str = Field(max_length=80)


class Details(BaseModel):
    name: str = Field(max_length=80)
    email: str = Field(max_length=254)
    password: str | None = Field(None, max_length=200, description="The current password. Needed to change the email.")


class NewPassword(BaseModel):
    current: str = Field(max_length=200)
    new: str = Field(max_length=200)


class Confirm(BaseModel):
    password: str = Field(max_length=200)


def remember(user: User, request: Request, response: Response) -> User:
    token = accounts.start_session(user, request.headers.get("user-agent", ""))
    response.set_cookie(COOKIE, token, max_age=accounts.SESSION_DAYS * 86400, httponly=True, samesite="lax",
                        secure=settings.cookie_secure or request.url.scheme == "https", path="/")
    return user


@router.post("/auth/signup")
def sign_up(body: SignUp, request: Request, response: Response) -> User:
    if not settings.allow_signup:
        raise Refused("New accounts are closed on this server.", 403)
    return remember(accounts.create(body.email, body.name, body.password), request, response)


@router.post("/auth/login")
def sign_in(body: SignIn, request: Request, response: Response) -> User:
    return remember(accounts.check_sign_in(body.email, body.password, request.client.host if request.client else ""), request, response)


@router.post("/auth/logout", status_code=204)
def sign_out(request: Request, response: Response) -> None:
    if token := request.cookies.get(COOKIE):
        accounts.end_session(token)
    response.delete_cookie(COOKIE, path="/")


@router.get("/me")
def me(user: Me) -> User:
    return user


@router.put("/me")
def save_details(body: Details, user: Me) -> User:
    return accounts.update(user, body.name, body.email, body.password)


@router.put("/me/settings")
def save_settings(body: Preferences, user: Me) -> User:
    return accounts.save_settings(user, body)


@router.post("/me/password", status_code=204, description="Also signs out every other device.")
def change_password(body: NewPassword, user: Me, request: Request) -> None:
    accounts.confirm(user, body.current)
    accounts.set_password(user, body.new)
    accounts.end_others(user, request.cookies[COOKIE])


@router.get("/me/sessions")
def my_sessions(user: Me, request: Request) -> list[Session]:
    return accounts.sessions(user, request.cookies[COOKIE])


@router.delete("/me/sessions", status_code=204, description="Signs out every device but this one.")
def end_other_sessions(user: Me, request: Request) -> None:
    accounts.end_others(user, request.cookies[COOKIE])


@router.get("/me/conversations")
def my_conversations(user: Me) -> list[conversations.Listed]:
    return conversations.listing(user.id)


@router.post("/me/delete", status_code=204, description="Deletes the account with its sessions and saved questions.")
def delete_account(body: Confirm, user: Me, response: Response) -> None:
    accounts.confirm(user, body.password)
    accounts.delete(user)
    response.delete_cookie(COOKIE, path="/")
