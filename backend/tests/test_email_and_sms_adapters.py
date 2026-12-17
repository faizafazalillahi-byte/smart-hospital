"""Email aur SMS ke asli code paths: local SMTP server aur local HTTP server (Twilio ki jagah) par.
Ye Twilio ya kisi asli email provider ko test nahi karte. Sirf ye check karte hain ke message sahi format me jata hai."""
import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

import pytest
from aiosmtpd.controller import Controller

from app.services import notifications as N


class Sink:
    def __init__(self):
        self.messages = []

    async def handle_DATA(self, server, session, envelope):
        self.messages.append({"to": envelope.rcpt_tos, "data": envelope.content.decode(errors="replace")})
        return "250 OK"


@pytest.fixture()
def smtp_server(monkeypatch, tmp_path):
    import socket
    with socket.socket() as probe:                 # ek free port chunein
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    sink = Sink()
    controller = Controller(sink, hostname="127.0.0.1", port=port)
    controller.start()
    monkeypatch.setenv("SMTP_HOST", "127.0.0.1")
    monkeypatch.setenv("SMTP_PORT", str(port))
    monkeypatch.setenv("SMTP_STARTTLS", "0")
    monkeypatch.setenv("SMTP_FROM", "smart-hospital@test.local")
    monkeypatch.setattr(N, "OUTBOX", tmp_path / "outbox.log")
    yield sink, tmp_path / "outbox.log"
    controller.stop()


def test_email_is_delivered_over_smtp(smtp_server):
    sink, outbox = smtp_server
    N.send_email("patient@test.com", "Smart Hospital", "Your turn is coming up.")
    assert len(sink.messages) == 1
    assert sink.messages[0]["to"] == ["patient@test.com"]
    assert "Your turn is coming up." in sink.messages[0]["data"]
    assert "email-sent" in outbox.read_text()


def test_email_failure_is_logged_not_raised(monkeypatch, tmp_path):
    monkeypatch.setenv("SMTP_HOST", "127.0.0.1")
    monkeypatch.setenv("SMTP_PORT", "1")                      # koi server nahi
    monkeypatch.setenv("SMTP_STARTTLS", "0")
    monkeypatch.setattr(N, "OUTBOX", tmp_path / "outbox.log")
    N.send_email("x@test.com", "Subject", "Body")              # exception nahi aana chahiye
    assert "email-failed" in (tmp_path / "outbox.log").read_text()


class TwilioStub(BaseHTTPRequestHandler):
    received = []

    def do_POST(self):
        length = int(self.headers["Content-Length"])
        TwilioStub.received.append({"path": self.path, "auth": self.headers["Authorization"],
                                    "form": parse_qs(self.rfile.read(length).decode())})
        body = json.dumps({"sid": "SM123", "status": "queued"}).encode()
        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture()
def twilio_stub(monkeypatch, tmp_path):
    TwilioStub.received = []
    server = HTTPServer(("127.0.0.1", 0), TwilioStub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("TWILIO_BASE_URL", f"http://127.0.0.1:{server.server_address[1]}")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "ACtest123")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "secret-token")
    monkeypatch.setenv("TWILIO_FROM", "+15550001111")
    monkeypatch.setattr(N, "OUTBOX", tmp_path / "outbox.log")
    yield tmp_path / "outbox.log"
    server.shutdown()


def test_sms_goes_to_twilio_api_with_auth_and_fields(twilio_stub):
    N.send_sms("+923001234567", "Token #3 is confirmed.")
    req = TwilioStub.received[0]
    assert req["path"] == "/2010-04-01/Accounts/ACtest123/Messages.json"
    assert req["auth"] == "Basic " + base64.b64encode(b"ACtest123:secret-token").decode()
    assert req["form"] == {"To": ["+923001234567"], "From": ["+15550001111"], "Body": ["Token #3 is confirmed."]}
    assert "sms-sent" in twilio_stub.read_text()


def test_sms_without_settings_only_writes_outbox(monkeypatch, tmp_path):
    for key in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(N, "OUTBOX", tmp_path / "outbox.log")
    N.send_sms("+923001234567", "Hello")
    assert "| sms | +923001234567 | Hello" in (tmp_path / "outbox.log").read_text()
