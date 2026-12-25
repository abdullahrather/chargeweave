"""No request may be larger than anything here can need, or anybody could fill the memory.

Whatever a route reads is held in memory first, also from people who aren't signed in.
"""

import re

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from chargeweave.problems import ProblemBody, answer_with

MOST_BYTES = 1_500_000
# These count for themselves what they read, say no in their own words, and only read what comes
# from a member.
_COUNTED = re.compile(r"/organisations/[^/]+/(branding/logo|tickets/[^/]+/photos/[^/]+)")


class Bounded:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or _COUNTED.fullmatch(scope["path"]):
            await self._app(scope, receive, send)
            return
        no = answer_with(413, ProblemBody(code="too_large", message="The request is too large."))
        no.headers["Connection"] = "close"  # nobody reads the rest of it
        said = dict(scope["headers"]).get(b"content-length", b"")
        if said.isdigit() and int(said) > MOST_BYTES:
            await no(scope, receive, send)
            return
        size = 0
        over = begun = False

        async def count() -> Message:
            nonlocal size, over
            message = await receive()
            size += len(message.get("body", b""))
            if size <= MOST_BYTES:
                return message
            if not over and not begun:
                over = True
                await no(scope, receive, send)
            # As if whoever sent it were gone.
            return {"type": "http.disconnect"}

        async def pass_on(message: Message) -> None:
            nonlocal begun
            if not over:
                begun = True
                await send(message)

        await self._app(scope, count, pass_on)
