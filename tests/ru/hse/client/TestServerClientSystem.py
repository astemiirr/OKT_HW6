import os
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4

import pytest

from ru.hse.client.Client import Client


def _wait_port(host: str, port: int, timeout_s: float = 12.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.3):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"Server did not start on {host}:{port} within {timeout_s}s")


class TestServerClientSystem:
    @pytest.fixture(scope="class", autouse=True)
    def server_for_tests(self, request):
        if os.getenv("SERVER_URL"):
            request.cls.server_url = os.environ["SERVER_URL"]
            yield "external-server"
            return
        java = shutil.which("java")
        if java is None:
            pytest.fail("Java 21+ is required for server tests")
        project_root = Path(__file__).resolve().parents[4]
        jar_path = project_root / "server" / "HomeTask04Java.jar"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        request.cls.server_url = f"http://127.0.0.1:{port}"
        with tempfile.TemporaryDirectory(prefix="accounts-test-") as work:
            log_path = Path(work) / "server.log"
            with log_path.open("w") as log:
                process = subprocess.Popen(
                    [java, "-jar", str(jar_path), str(port)],
                    cwd=work,
                    stdin=subprocess.PIPE,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            try:
                _wait_port("127.0.0.1", port)
                yield "local-server"
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
                if process.stdin:
                    process.stdin.close()

    def setup_method(self):
        self.client = Client(self.server_url, None)

    def test_client_register_success(self):
        login = f"register_{uuid4().hex}"
        account = self.client.register(login, "somePassword")
        assert account is not None
        assert account.active_session is not None
        self.client.logout(account)

    def test_client_login_success(self):
        login = f"relogin_{uuid4().hex}"
        account = self.client.register(login, "somePassword")
        self.client.logout(account)
        account = self.client.login(login, "somePassword")
        assert account is not None
        assert account.active_session is not None
        self.client.logout(account)
