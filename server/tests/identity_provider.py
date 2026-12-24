"""An identity provider that isn't on the internet, for the tests."""

import base64
import hashlib
import http.client
import json
import time
from collections.abc import Mapping
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

import jwt
from cryptography.hazmat.primitives.asymmetric import ec, rsa

RSA = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_RSA = rsa.generate_private_key(public_exponent=65537, key_size=2048)
EC = ec.generate_private_key(ec.SECP256R1())


class IdentityProvider:
    def __init__(self, issuer: str = "https://login.example/realm") -> None:
        self.issuer = issuer
        self.secret = "client secret/1"
        self.down = False
        # What the tests change to make it wrong.
        self.discovery: dict[str, Any] = {}
        self.claims: dict[str, Any] = {}
        self.key: Any = RSA
        self.algorithm = "RS256"
        self.headers: dict[str, Any] = {"kid": "one"}
        self.keys: list[dict[str, Any]] = [
            {**jwt.algorithms.RSAAlgorithm.to_jwk(RSA.public_key(), as_dict=True), "kid": "one"},
            {**jwt.algorithms.ECAlgorithm.to_jwk(EC.public_key(), as_dict=True), "kid": "two"},
        ]
        self._codes: dict[str, dict[str, str]] = {}
        self.asked: list[str] = []

    def visit(self, url: str) -> dict[str, str]:
        """What a browser does there. Gives what comes back in the address."""
        assert url.startswith(f"{self.issuer}/auth?")
        query = {name: values[0] for name, values in parse_qs(urlsplit(url).query).items()}
        assert query["response_type"] == "code"
        assert query["redirect_uri"] == "http://web.test/sso/callback"
        assert query["code_challenge_method"] == "S256"
        assert "openid" in query["scope"].split()
        code = f"code-{len(self._codes)}"
        self._codes[code] = query
        return {"state": query["state"], "code": code}

    async def request(
        self,
        method: str,
        url: str,
        content: bytes | None,
        headers: Mapping[str, str],
        *,
        private: bool = False,
    ) -> tuple[int, bytes]:
        """Stands in for internet.request."""
        self.asked.append(url)
        if self.down:
            raise http.client.RemoteDisconnected("no answer")
        path = url.removeprefix(self.issuer)
        if (method, path) == ("GET", "/.well-known/openid-configuration"):
            usual = {
                "issuer": self.issuer,
                "authorization_endpoint": f"{self.issuer}/auth",
                "token_endpoint": f"{self.issuer}/token",
                "jwks_uri": f"{self.issuer}/keys",
            }
            return 200, json.dumps(usual | self.discovery).encode()
        if (method, path) == ("GET", "/keys"):
            return 200, json.dumps({"keys": self.keys}).encode()
        if (method, path) == ("POST", "/token"):
            assert content
            return self._token(
                {name: values[0] for name, values in parse_qs(content.decode()).items()}, headers
            )
        return 404, b"{}"

    def _token(self, form: dict[str, str], headers: Mapping[str, str]) -> tuple[int, bytes]:
        if "Authorization" in headers:
            both = base64.b64decode(headers["Authorization"].removeprefix("Basic ")).decode()
            client_id, secret = map(unquote, both.split(":"))
        else:
            client_id, secret = form["client_id"], form["client_secret"]
        if secret != self.secret:
            return 401, b'{"error": "invalid_client"}'
        query = self._codes.pop(form["code"], None)
        challenge = hashlib.sha256(form["code_verifier"].encode()).digest()
        if (
            query is None
            or client_id != query["client_id"]
            or form["redirect_uri"] != query["redirect_uri"]
            or base64.urlsafe_b64encode(challenge).rstrip(b"=").decode() != query["code_challenge"]
        ):
            return 400, b'{"error": "invalid_grant"}'
        now = int(time.time())
        claims = {
            "iss": self.issuer,
            "aud": client_id,
            "sub": "person-1",
            "iat": now,
            "exp": now + 300,
            "nonce": query["nonce"],
            "email": query["login_hint"],
            "name": "Lena Brandt",
        } | self.claims
        token = jwt.encode(
            {name: value for name, value in claims.items() if value is not None},
            self.key,
            self.algorithm,
            headers=self.headers,
        )
        return 200, json.dumps({"id_token": token, "access_token": "x"}).encode()
