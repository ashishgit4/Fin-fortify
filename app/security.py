"""Bound request bodies before multipart parsing, including chunked requests."""
from tempfile import SpooledTemporaryFile

from starlette.responses import JSONResponse

MAX_POST_BYTES = 2_200_000
MAX_CSV_BYTES = 100_000_000
MAX_UPLOAD_REQUEST_BYTES = MAX_CSV_BYTES + 500_000  # Multipart headers and boundaries.


class RequestSizeLimit:
    def __init__(self, app, max_bytes=MAX_POST_BYTES, upload_bytes=MAX_UPLOAD_REQUEST_BYTES):
        self.app = app
        self.max_bytes = max_bytes
        self.upload_bytes = upload_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        limit = self.upload_bytes if scope.get("path") == "/api/ingest" else self.max_bytes
        with SpooledTemporaryFile(max_size=1_048_576) as body:
            total = 0
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                total += len(chunk)
                if total > limit:
                    return await JSONResponse({"detail": "Request too large."}, status_code=413)(scope, receive, send)
                body.write(chunk)
                if not message.get("more_body", False):
                    break
            body.seek(0)
            remaining = total
            delivered = False

            async def replay():
                nonlocal remaining, delivered
                if not delivered:
                    chunk = body.read(min(65_536, remaining))
                    remaining -= len(chunk)
                    delivered = remaining == 0
                    return {"type": "http.request", "body": chunk, "more_body": not delivered}
                return await receive()

            await self.app(scope, replay, send)
