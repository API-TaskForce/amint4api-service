"""Maximum size of a request. Without it, a very large one would fill the memory before being refused."""

from starlette.exceptions import HTTPException

MAX_BODY = 8_000_000  # a Datasheet of 1 MB can take several times more inside JSON


class BodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        received = 0

        async def limited():
            # What arrives is counted: the size that the client declares can be false or missing.
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > MAX_BODY:
                raise HTTPException(413, "The request is too large.")
            return message

        await self.app(scope, limited, send)
