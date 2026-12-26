"""Live-fetch check that runs inside the deployed container.

The app and the real Azure SDK run unchanged; only the network is replaced, so
no Azure account or credential is needed. All data is synthetic.
"""

import json
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlparse

import requests
from azure.core.credentials import AccessToken, AccessTokenInfo
from streamlit.testing.v1 import AppTest

ARM = "https://management.azure.com"


class FakeCredential:
    def get_token(self, *scopes, **kwargs):
        return AccessToken("fake-token", 4102444800)

    def get_token_info(self, *scopes, **kwargs):
        return AccessTokenInfo("fake-token", 4102444800)


def assignment(sub, number, role, principal_type):
    scope = f"/subscriptions/{sub}/resourceGroups/rg-{number}"
    return {
        "id": f"{scope}/providers/Microsoft.Authorization/roleAssignments/a{number}",
        "properties": {
            "roleDefinitionId": f"/subscriptions/{sub}/providers/Microsoft.Authorization/roleDefinitions/{role}",
            "principalId": f"principal-{number}",
            "principalType": principal_type,
            "scope": scope,
        },
    }


def route(url):
    """Return (status, body) for one ARM request."""
    path = urlparse(url).path
    if path == "/subscriptions":
        return 200, {"value": [
            {"id": f"/subscriptions/{s}", "subscriptionId": s, "displayName": name}
            for s, name in [("sub-a", "Alpha"), ("sub-b", "Bravo")]
        ]}
    sub = path.split("/")[2]
    if sub == "sub-b":
        return 403, {"error": {"code": "AuthorizationFailed", "message": "no access to sub-b"}}
    if path.endswith("/roleDefinitions"):
        return 200, {"value": [
            {"id": f"{path}/r-owner", "properties": {"roleName": "Owner"}},
            {"id": f"{path}/r-reader", "properties": {"roleName": "Reader"}},
        ]}
    if path.endswith("/roleAssignments"):
        if "page=2" in url:
            return 200, {"value": [assignment(sub, 3, "r-reader", "Group")]}
        return 200, {
            "value": [assignment(sub, 1, "r-owner", "User"),
                      assignment(sub, 2, "r-reader", "ServicePrincipal")],
            "nextLink": f"{ARM}{path}?api-version=2022-04-01&page=2",
        }
    return 404, {"error": {"code": "NotFound", "message": path}}


def fake_request(session, method, url, *args, **kwargs):
    assert url.startswith(ARM), f"unexpected outbound request: {url}"
    status, body = route(url)
    response = requests.Response()
    response.status_code = status
    response.url = url
    response.headers["Content-Type"] = "application/json"
    response._content = json.dumps(body).encode()
    response._content_consumed = True
    response.raw = SimpleNamespace()  # azure-core sets attributes on it
    return response


with patch("requests.Session.request", fake_request), \
     patch("azure.identity.DefaultAzureCredential", FakeCredential):
    at = AppTest.from_file("/app/app.py", default_timeout=60).run()
    assert not at.exception, at.exception
    assert not at.sidebar.error, [e.value for e in at.sidebar.error]
    assert at.sidebar.multiselect[0].options == ["Alpha", "Bravo"]
    at.sidebar.multiselect[0].set_value(["Alpha", "Bravo"])
    next(b for b in at.sidebar.button if b.label == "Fetch Data").click().run()
    assert not at.exception, at.exception
    # One subscription is denied: it is reported and the other still renders.
    assert any("Failed to fetch for Bravo" in e.value for e in at.error), [e.value for e in at.error]
    assert [m.value for m in at.metric] == ["3", "2", "3", "3"], [m.value for m in at.metric]
    table = at.dataframe[0].value
    assert sorted(table["RoleDefinitionName"]) == ["Owner", "Reader", "Reader"]

print("live fetch: real SDK fetched, paged and rendered; denied subscription reported")
