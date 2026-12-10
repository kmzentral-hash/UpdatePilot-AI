"""Local application server with a port reserved before Uvicorn takes over."""

import argparse
import errno
import secrets
import socket
import sys
import webbrowser
from threading import Thread

import uvicorn

from .api import create_app
from .startup_models import startup_model

HOST = "127.0.0.1"
PREFERRED_PORT = 8765
_WINDOWS_PORT_CONFLICT = {10013, 10048}  # WSAEACCES, WSAEADDRINUSE


def _bind(port: int) -> socket.socket:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        # On Windows, reserve the endpoint exclusively; no SO_REUSEADDR.
        exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
        if exclusive is not None:
            listener.setsockopt(socket.SOL_SOCKET, exclusive, 1)
        listener.bind((HOST, port))
    except BaseException:
        listener.close()
        raise
    return listener


def bind_listener(preferred_port: int = PREFERRED_PORT) -> socket.socket:
    """Reserve loopback; let the OS choose a free port if the preferred one is busy."""
    try:
        return _bind(preferred_port)
    except OSError as exc:
        if (
            exc.errno != errno.EADDRINUSE
            and getattr(exc, "winerror", None) not in _WINDOWS_PORT_CONFLICT
        ):
            raise
        if preferred_port == 0:
            raise
    return _bind(0)


def _open_dashboard(url: str) -> None:
    try:
        if webbrowser.open(url, new=2):
            return
    except (OSError, webbrowser.Error):
        pass
    print(
        f"Could not open the browser. Open {url} manually.", file=sys.stderr, flush=True
    )


class LocalServer(uvicorn.Server):
    def __init__(self, config: uvicorn.Config, browser_url: str | None):
        super().__init__(config)
        self.browser_url = browser_url

    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        await super().startup(sockets=sockets)
        if self.started and self.browser_url is not None:
            Thread(
                target=_open_dashboard, args=(self.browser_url,), daemon=True
            ).start()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Start UpdatePilot AI on the local loopback interface."
    )
    parser.add_argument(
        "--open-browser",
        action="store_true",
        help="Open the dashboard after it is ready.",
    )
    parser.add_argument("--adaptive-model", action="store_true")
    args = parser.parse_args(argv)
    try:
        listener = bind_listener()
    except OSError as exc:
        print(
            f"UpdatePilot AI could not reserve a local port: {exc}",
            file=sys.stderr,
            flush=True,
        )
        return 1

    with listener:
        model = None
        if args.adaptive_model:
            model, reason = startup_model()
            print(f"Automatic AI model: {model or 'none'} ({reason})", flush=True)
        port = listener.getsockname()[1]
        url = f"http://{HOST}:{port}"
        token = secrets.token_urlsafe(32)

        print("UpdatePilot AI")
        if port != PREFERRED_PORT:
            print(f"Default port {PREFERRED_PORT} is occupied. Using port {port}.")
        print(f"Address: {url}")
        print("Development session token:", token)
        print("Keep this token private.")
        print("Real installations disabled.", flush=True)

        config = uvicorn.Config(
            create_app(token=token, adaptive=args.adaptive_model, startup_model=model),
            host=HOST,
            port=port,
            access_log=False,
            proxy_headers=False,
        )
        LocalServer(config, url if args.open_browser else None).run(sockets=[listener])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
