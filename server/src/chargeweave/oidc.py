"""OpenID Connect, as the program that people are signed in to.

The specification is https://openid.net/specs/openid-connect-core-1_0.html. We ask for a code,
with PKCE, and exchange it ourselves for the ID token, so nothing that signs a person in ever goes
through the address bar.
"""

import base64
import hashlib
import http.client
import json
import secrets
from dataclasses import dataclass
from typing import Any, Self
from urllib.parse import quote, urlencode, urlsplit

import jwt

from chargeweave.internet import NotAsked, TooLong, request

# Those with a public key. With the others, whoever knows the client's secret could sign.
ALGORITHMS = (
    *("RS256", "RS384", "RS512", "PS256", "PS384", "PS512"),
    *("ES256", "ES384", "ES512", "EdDSA"),
)
# So far may the clocks be apart, in seconds.
LEEWAY = 60


class Unreachable(Exception):
    """The provider gives no answer, or none that makes sense."""


class NotProven(Exception):
    """The provider doesn't say who it is, or not in a way that can be trusted."""


@dataclass(frozen=True)
class Client:
    """What the provider knows us as."""

    id: str
    secret: str
    redirect_url: str


@dataclass(frozen=True)
class Secrets:
    """What belongs to one sign-in and comes back with it."""

    nonce: str
    verifier: str

    @classmethod
    def new(cls) -> Self:
        return cls(secrets.token_urlsafe(32), secrets.token_urlsafe(48))


@dataclass(frozen=True)
class Provider:
    issuer: str
    authorization_endpoint: str
    token_endpoint: str
    jwks_uri: str
    # Whether the client's secret goes into the form, and not into the header.
    secret_in_form: bool
    private: bool

    def address(self, client: Client, state: str, own: Secrets, email: str) -> str:
        """Where the browser goes to sign in."""
        challenge = base64.urlsafe_b64encode(hashlib.sha256(own.verifier.encode()).digest())
        query = urlencode(
            {
                "response_type": "code",
                "client_id": client.id,
                "redirect_uri": client.redirect_url,
                "scope": "openid email profile",
                "state": state,
                "nonce": own.nonce,
                "code_challenge": challenge.rstrip(b"=").decode(),
                "code_challenge_method": "S256",
                "login_hint": email,
            }
        )
        joint = "&" if urlsplit(self.authorization_endpoint).query else "?"
        return f"{self.authorization_endpoint}{joint}{query}"

    async def who(self, client: Client, code: str, own: Secrets) -> dict[str, Any]:
        """What the provider says about the person, once it is certain that it is meant for us."""
        form = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": client.redirect_url,
            "code_verifier": own.verifier,
        }
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        if self.secret_in_form:
            form |= {"client_id": client.id, "client_secret": client.secret}
        else:
            both = f"{quote(client.id, safe='')}:{quote(client.secret, safe='')}"
            headers["Authorization"] = f"Basic {base64.b64encode(both.encode()).decode()}"
        content = urlencode(form).encode()
        answer = await _ask("POST", self.token_endpoint, content, headers, private=self.private)
        keys = await _ask("GET", self.jwks_uri, private=self.private)
        return self._read(answer.get("id_token"), keys, client, own)

    def _read(
        self, token: Any, keys: dict[str, Any], client: Client, own: Secrets
    ) -> dict[str, Any]:
        if not isinstance(token, str):
            raise NotProven("no ID token")
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as error:
            raise NotProven(f"no ID token: {error}") from error
        if header.get("alg") not in ALGORITHMS:
            raise NotProven(f"signed with {header.get('alg')}")
        claims = self._verify(token, header, _fitting(keys, header.get("kid")), client)
        if not secrets.compare_digest(str(claims.get("nonce", "")).encode(), own.nonce.encode()):
            raise NotProven("the ID token belongs to another sign-in")
        # If it is for several programs, it says who asked for it.
        many = isinstance(claims["aud"], list) and len(claims["aud"]) > 1
        if claims.get("azp", None if many else client.id) != client.id:
            raise NotProven("the ID token was made for another program")
        if not isinstance(claims["sub"], str) or not 0 < len(claims["sub"]) <= 255:
            raise NotProven("the ID token doesn't say who it is")
        return claims

    def _verify(
        self, token: str, header: dict[str, Any], keys: list[Any], client: Client
    ) -> dict[str, Any]:
        problem: Exception | None = None
        for key in keys:
            try:
                claims: dict[str, Any] = jwt.decode(
                    token,
                    jwt.PyJWK(key, algorithm=header["alg"]),
                    algorithms=[header["alg"]],
                    issuer=self.issuer,
                    audience=client.id,
                    leeway=LEEWAY,
                    options={"require": ["iss", "sub", "aud", "exp", "iat"]},
                )
                return claims
            # A key of another kind than the signature is a TypeError or ValueError.
            except (jwt.PyJWTError, TypeError, ValueError) as error:
                problem = error
        raise NotProven(f"the ID token isn't good: {problem or 'its key is unknown'}")


def _fitting(keys: dict[str, Any], kid: Any) -> list[Any]:
    found = keys.get("keys")
    if not isinstance(found, list):
        raise Unreachable("no list of keys")
    return [
        key
        for key in found
        if isinstance(key, dict)
        and key.get("use", "sig") == "sig"
        and (kid is None or key.get("kid") == kid)
    ]


async def discover(issuer: str, *, private: bool = False) -> Provider:
    """Asks the provider how it works. With `private`, it may be on this machine or network, also
    without TLS."""
    found = await _ask(
        "GET", f"{issuer.rstrip('/')}/.well-known/openid-configuration", private=private
    )
    said = found.get("issuer")
    # Whether there is a slash at the end is easily got wrong. What counts is how the provider
    # writes it, because its tokens say the same.
    if not isinstance(said, str) or said.rstrip("/") != issuer.rstrip("/"):
        raise Unreachable(f"it calls itself {str(said)[:200]!r}")
    schemes = ("https://", "http://") if private else ("https://",)

    def address(name: str) -> str:
        one = found.get(name)
        if not isinstance(one, str) or not one.startswith(schemes):
            raise Unreachable(f"its {name} is missing or isn't https://")
        return one

    ways = found.get("token_endpoint_auth_methods_supported")
    in_form = isinstance(ways, list) and "client_secret_basic" not in ways
    return Provider(
        issuer=said,
        authorization_endpoint=address("authorization_endpoint"),
        token_endpoint=address("token_endpoint"),
        jwks_uri=address("jwks_uri"),
        secret_in_form=in_form,
        private=private,
    )


async def _ask(
    method: str,
    url: str,
    content: bytes | None = None,
    headers: dict[str, str] | None = None,
    *,
    private: bool,
) -> dict[str, Any]:
    shown = {"Accept": "application/json", "User-Agent": "Chargeweave", **(headers or {})}
    try:
        status, answer = await request(method, url, content, shown, private=private)
    except (NotAsked, TooLong) as error:
        raise Unreachable(str(error)) from error
    except (OSError, http.client.HTTPException) as error:  # a timeout is an OSError as well
        raise Unreachable(f"no answer: {error!r}") from error
    try:
        read = json.loads(answer)
    except ValueError as error:
        raise Unreachable(f"no JSON, status {status}") from error
    if not isinstance(read, dict):
        raise Unreachable(f"no object, status {status}")
    if status == 400 and "error" in read:  # a code that is unknown, used or expired
        raise NotProven(f"refused: {str(read['error'])[:200]}")
    if status != 200:
        raise Unreachable(f"status {status}: {str(read.get('error'))[:200]}")
    return read
