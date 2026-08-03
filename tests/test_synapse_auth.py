import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import synapse_auth

SP = {"AZURE_TENANT_ID": "t", "AZURE_CLIENT_ID": "c", "AZURE_CLIENT_SECRET": "s"}


def _clear(monkeypatch):
    for v in SP:
        monkeypatch.delenv(v, raising=False)


def test_service_principal_used_when_fully_configured(monkeypatch):
    _clear(monkeypatch)
    for k, v in SP.items():
        monkeypatch.setenv(k, v)
    cred = synapse_auth.credential()
    assert type(cred).__name__ == "ClientSecretCredential"


def test_falls_back_to_az_login_on_partial_config(monkeypatch):
    _clear(monkeypatch)
    monkeypatch.setenv("AZURE_TENANT_ID", "t")
    assert type(synapse_auth.credential()).__name__ == "AzureCliCredential"


def test_token_struct_is_length_prefixed_utf16(monkeypatch):
    class FakeToken:
        token = "abc"

    monkeypatch.setattr(synapse_auth, "credential", lambda: type("C", (), {"get_token": lambda self, scope: FakeToken()})())
    blob = synapse_auth.token_struct()
    assert blob[:4] == (6).to_bytes(4, "little")
    assert blob[4:] == "abc".encode("utf-16-le")
