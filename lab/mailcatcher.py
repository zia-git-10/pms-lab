"""Lab SMTP sink: QloApps sends mail here instead of to real guests.

    python3 lab/mailcatcher.py            # listens on 0.0.0.0:1025
Each message is saved as lab/mail/<n>.eml (git-ignored). checks.py points
QloApps at it (PS_MAIL_METHOD=2, server = docker bridge gateway, port 1025).
"""
import pathlib
import time

from aiosmtpd.controller import Controller

OUT = pathlib.Path(__file__).resolve().parent / "mail"


class Sink:
    async def handle_DATA(self, server, session, envelope):
        OUT.mkdir(exist_ok=True)
        name = OUT / f"{time.time_ns()}.eml"
        name.write_bytes(envelope.original_content or envelope.content)
        return "250 OK"


if __name__ == "__main__":
    c = Controller(Sink(), hostname="0.0.0.0", port=1025)
    c.start()
    print("mailcatcher listening on :1025, saving to", OUT, flush=True)
    try:
        while True:
            time.sleep(3600)
    finally:
        c.stop()
