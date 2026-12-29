"""Serve the Next.js site and the registered Google callback on one local API worker."""
from contextlib import ExitStack
import socket
from urllib.parse import urlsplit

import uvicorn

from .web_identity import settings


def main():
    ports = [8000]
    callback = urlsplit(settings().get("redirect_uri",""))
    if callback.port == 8501:
        ports.append(8501)
    with ExitStack() as stack:
        sockets = []
        for port in ports:
            sock = stack.enter_context(socket.socket(socket.AF_INET,socket.SOCK_STREAM))
            if hasattr(socket,"SO_EXCLUSIVEADDRUSE"):
                sock.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            sock.bind(("127.0.0.1",port))
            sockets.append(sock)
        print("GigRoute at http://127.0.0.1:8000", flush=True)
        uvicorn.Server(uvicorn.Config("gigroute.web:app", access_log=False, proxy_headers=False)).run(sockets=sockets)


if __name__ == "__main__":
    main()
