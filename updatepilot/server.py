"""Local development server entry point."""

import secrets

import uvicorn

from .api import create_app


def main():
    token = secrets.token_urlsafe(32)

    print("UpdatePilot AI")
    print("Address: http://127.0.0.1:8765")
    print("Development session token:", token)
    print("Keep this token private.")
    print("Real installations disabled.")

    uvicorn.run(
        create_app(token=token),
        host="127.0.0.1",
        port=8765,
        access_log=False,
        proxy_headers=False,
    )


if __name__ == "__main__":
    main()
