from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
import requests

from ru.hse.OperationResponse import OperationResponse
from ru.hse.client.ApiClient import ApiClient


@pytest.mark.parametrize(
    "body, expected",
    [(None, "SUCCEED"), ("detail", "SUCCEED[detail]"), (3.0, "SUCCEED[3.0]")],
)
def test_response_string_with_body(body, expected):
    assert str(OperationResponse(0, body)) == expected


@pytest.mark.parametrize("wire", ["", "-1", "abc", "0|4|body", "0|1", "0|2|bad-base64"])
def test_malformed_response_returns_error(wire):
    response = OperationResponse.from_string(wire)
    assert response.code == OperationResponse.UNDEFINED_ERROR
    assert response.body == wire


def test_response_strings_and_nested_responses_round_trip():
    response = OperationResponse(4, OperationResponse(5, "a|b"))
    restored = OperationResponse.from_string(response.to_result_string())
    assert restored.code == 4
    assert isinstance(restored.body, OperationResponse)
    assert restored.body.code == 5
    assert restored.body.body == "a|b"


@pytest.mark.parametrize(
    "method, args, route, payload",
    [
        (
            "register",
            ("user", "secret"),
            "/register",
            {"login": "user", "password": "secret"},
        ),
        (
            "login",
            ("user", "secret"),
            "/login",
            {"login": "user", "password": "secret"},
        ),
        ("logout", ("user", 7), "/account/logout", {"login": "user", "session": 7}),
        (
            "get_balance",
            ("user", 7),
            "/account/balance",
            {"login": "user", "session": 7},
        ),
        (
            "deposit",
            ("user", 7, 2.5),
            "/account/deposit",
            {"login": "user", "session": 7, "amount": 2.5},
        ),
        (
            "withdraw",
            ("user", 7, 2.5),
            "/account/withdraw",
            {"login": "user", "session": 7, "amount": 2.5},
        ),
    ],
)
def test_http_requests_keep_payload_and_use_safe_defaults(method, args, route, payload):
    response = Mock(text="0")
    client = ApiClient("https://example.invalid/")
    with patch("ru.hse.client.ApiClient.requests.post", return_value=response) as post:
        result = getattr(client, method)(*args)
    assert result.code == 0
    post.assert_called_once_with(
        "https://example.invalid" + route,
        json=payload,
        headers={"Content-Type": "application/json"},
        timeout=10,
    )
    response.raise_for_status.assert_called_once_with()


@pytest.mark.parametrize(
    "error", [requests.ConnectionError("offline"), requests.Timeout("slow")]
)
def test_transport_failure_is_connection_error(error):
    with patch("ru.hse.client.ApiClient.requests.post", side_effect=error):
        result = ApiClient("https://example.invalid").get_balance("user", 7)
    assert result.code == OperationResponse.CONNECTION_ERROR


def test_http_status_error_is_reported():
    response = Mock(text="ignored")
    response.raise_for_status.side_effect = requests.HTTPError("500")
    with patch("ru.hse.client.ApiClient.requests.post", return_value=response):
        result = ApiClient("https://example.invalid").get_balance("user", 7)
    assert result.code == OperationResponse.UNDEFINED_ERROR


def test_ping_retries_and_does_not_invoke_shell():
    host = "127.0.0.1; echo unexpected"
    with patch("ru.hse.client.ApiClient.subprocess.run") as run:
        run.side_effect = [SimpleNamespace(returncode=1), SimpleNamespace(returncode=0)]
        assert ApiClient("https://example.invalid").ping(host, 2)
    assert run.call_count == 2
    for call in run.call_args_list:
        assert call.args == (["/usr/bin/ping", "-c", "1", "--", host],)
        assert "shell" not in call.kwargs
        assert call.kwargs["timeout"] == 5


def test_ping_with_no_attempts_does_not_start_process():
    with patch("ru.hse.client.ApiClient.subprocess.run") as run:
        assert not ApiClient("https://example.invalid").ping("localhost", 0)
    run.assert_not_called()


def test_zero_session_is_valid_for_registration_and_logout():
    from ru.hse.Account import Account
    from ru.hse.client.AccountManager import AccountManager
    from ru.hse.IAuthorizationSource import IAuthorizationSource
    from ru.hse.IAccountDataSource import IAccountDataSource
    from unittest.mock import create_autospec

    auth = create_autospec(IAuthorizationSource)
    data = create_autospec(IAccountDataSource)
    auth.register.return_value = OperationResponse(0, 0)
    auth.logout.return_value = OperationResponse(0)
    manager = AccountManager(auth, data)
    account = manager.register("zero", "secret")
    assert isinstance(account, Account)
    assert account.active_session == 0
    assert manager.logout(account)
    auth.logout.assert_called_once_with("zero", 0)
    assert manager.get_exceptions() == []
