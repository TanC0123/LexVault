"""HS256 JWT authentication shared with Java `core-java` (`JwtService.java`)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Optional
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings, get_settings
from app.xray import set_rls_context

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedLawyer:
    lawyer_id: UUID
    firm_id: UUID
    bar_no: str
    full_name: str
    email: str
    role: str
    department: str
    hourly_rate: Decimal


def parse_jwt_token(token: str, secret: str) -> AuthenticatedLawyer:
    """Verify HMAC JWT signed by Java JJWT 0.12.x (`HS256`/`HS384`/`HS512` depending on key length)."""
    try:
        claims = jwt.decode(token, secret, algorithms=["HS256", "HS384", "HS512"])
        return AuthenticatedLawyer(
            lawyer_id=UUID(str(claims["sub"])),
            firm_id=UUID(str(claims["firm_id"])),
            bar_no=str(claims.get("bar_no", "")),
            full_name=str(claims.get("full_name", "")),
            email=str(claims.get("email", "")),
            role=str(claims["role"]),
            department=str(claims.get("department", "")),
            hourly_rate=Decimal(str(claims.get("hourly_rate", "0"))),
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_JWT", "message": f"Invalid or expired JWT token: {exc}"},
        ) from exc


def issue_jwt_token(lawyer: AuthenticatedLawyer, secret: str, expires_seconds: int = 86400) -> str:
    """Helper (used by tests & cross-service tooling) matching Java `JwtService.issueToken`."""
    import time

    now = int(time.time())
    payload = {
        "sub": str(lawyer.lawyer_id),
        "firm_id": str(lawyer.firm_id),
        "bar_no": lawyer.bar_no,
        "full_name": lawyer.full_name,
        "email": lawyer.email,
        "role": lawyer.role,
        "department": lawyer.department,
        "hourly_rate": str(lawyer.hourly_rate),
        "iat": now,
        "exp": now + expires_seconds,
    }
    return jwt.encode(payload, secret, algorithm="HS256")


async def get_current_lawyer(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedLawyer:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "UNAUTHORIZED", "message": "Missing Authorization Bearer token"},
        )
    lawyer = parse_jwt_token(credentials.credentials, settings.jwt_secret)
    set_rls_context(str(lawyer.firm_id), str(lawyer.lawyer_id), lawyer.role)
    return lawyer
