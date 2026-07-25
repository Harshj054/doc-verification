from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, EmailStr

from app.services import auth

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class Officer(BaseModel):
    email: str
    name: str
    designation: str
    officer_id: str


class LoginResponse(BaseModel):
    token: str
    officer: Officer


def current_officer(authorization: str | None = Header(default=None)) -> dict:
    """Dependency for routes that require a signed-in officer."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "sign-in required")
    try:
        return auth.read_token(authorization.split(" ", 1)[1])
    except auth.AuthError as exc:
        raise HTTPException(401, str(exc)) from exc


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest) -> LoginResponse:
    try:
        officer = auth.verify_credentials(body.email, body.password)
    except auth.AuthError as exc:
        # One message for both wrong-email and wrong-password: telling an
        # attacker which half was right is free information.
        raise HTTPException(401, "Those credentials don't match an officer account.") from exc

    return LoginResponse(token=auth.issue_token(officer), officer=Officer(**officer))


@router.get("/me", response_model=Officer)
def me(claims: dict = Depends(current_officer)) -> Officer:
    """Used by the frontend on boot to decide whether a stored token is still good."""
    return Officer(
        email=claims["email"],
        name=claims["name"],
        designation=claims["designation"],
        officer_id=claims["sub"],
    )
