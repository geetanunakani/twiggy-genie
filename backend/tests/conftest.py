"""Safety net for every test: the suite must never reach Atlas or any remote server.

1. Blank MONGODB_URI before the app is imported. load_dotenv does not override
   variables that already exist, so a real backend/.env cannot fill it in.
2. Refuse any socket connection that does not go to this computer.
"""
import os
import socket

os.environ["MONGODB_URI"] = ""

LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost"}


def _guard(real):
    def connect(sock, address):
        # Internet addresses are tuples; local (Unix) sockets are not.
        if isinstance(address, tuple) and address[0] not in LOCAL_HOSTS:
            raise RuntimeError("Tests may only connect to this computer")
        return real(sock, address)

    return connect


socket.socket.connect = _guard(socket.socket.connect)
socket.socket.connect_ex = _guard(socket.socket.connect_ex)
