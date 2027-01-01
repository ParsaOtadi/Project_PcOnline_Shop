"""Start the local ASGI server in the terminal that displays development OTPs."""
import socket
import subprocess
import sys
from pathlib import Path


def main():
    address = ('127.0.0.1', 8000)
    with socket.socket() as probe:
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            probe.bind(address)
        except OSError as error:
            print(f'Cannot start on 127.0.0.1:8000 ({error}). Check the existing server terminal.')
            return 1
    root = Path(__file__).resolve().parents[1]
    try:
        return subprocess.call([sys.executable, 'manage.py', 'runserver', '127.0.0.1:8000'], cwd=root)
    except KeyboardInterrupt:
        print('\nServer stopped.')
        return 0


if __name__ == '__main__':
    sys.exit(main())
