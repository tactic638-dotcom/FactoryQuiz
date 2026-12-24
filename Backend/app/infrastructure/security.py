from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from pwdlib import PasswordHash

passwords = PasswordHash.recommended()
ISSUER = "factoryquiz"
AUDIENCE = "factoryquiz-api"
TOKEN_TTL = timedelta(minutes=30)


class AccessTokens:
    def __init__(self, secret: str):
        if len(secret.encode()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 bytes")
        self.secret = secret

    def issue(self, user_id: UUID) -> str:
        now = datetime.now(timezone.utc)
        return jwt.encode({
            "sub": str(user_id), "iat": now, "exp": now + TOKEN_TTL,
            "iss": ISSUER, "aud": AUDIENCE,
        }, self.secret, algorithm="HS256")

    def read(self, token: str) -> UUID:
        claims = jwt.decode(
            token, self.secret, algorithms=["HS256"], issuer=ISSUER, audience=AUDIENCE,
            options={"require": ["sub", "iat", "exp", "iss", "aud"]},
        )
        return UUID(claims["sub"])
