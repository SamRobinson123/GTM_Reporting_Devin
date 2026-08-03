"""One place for the Synapse AAD token. The ODBC driver has no "use the CLI's cached login" mode,
so the token is fetched here and handed to pyodbc as connection attribute 1256.

Credential order:
  1. a service principal from the environment (AZURE_TENANT_ID / AZURE_CLIENT_ID /
     AZURE_CLIENT_SECRET, via .env) -- non-interactive, so scheduled/unattended runs work;
  2. otherwise the local `az login` session.

A service principal only removes the interactive login; it still needs network reachability to
Synapse (VPN or a firewall rule) and to be granted the same Synapse read access as the human user.
"""
import os
import struct

SQL_COPT_SS_ACCESS_TOKEN = 1256   # pyodbc connection attribute for a raw AAD access token
SCOPE = 'https://database.windows.net/.default'
_SP_VARS = ('AZURE_TENANT_ID', 'AZURE_CLIENT_ID', 'AZURE_CLIENT_SECRET')


def credential():
    from azure.identity import AzureCliCredential, ClientSecretCredential
    if all(os.environ.get(v) for v in _SP_VARS):
        return ClientSecretCredential(*(os.environ[v] for v in _SP_VARS))
    return AzureCliCredential(process_timeout=60)   # default 10s subprocess timeout is flaky here


def token_struct():
    """The little-endian length-prefixed UTF-16 token blob the ODBC driver expects."""
    b = credential().get_token(SCOPE).token.encode('utf-16-le')
    return struct.pack(f'<I{len(b)}s', len(b), b)


def connect(conn_str):
    import pyodbc
    return pyodbc.connect(conn_str, attrs_before={SQL_COPT_SS_ACCESS_TOKEN: token_struct()})
