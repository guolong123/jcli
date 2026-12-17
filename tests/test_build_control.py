"""Tests for build control commands: stop / term / kill.

Each command maps to a Jenkins build endpoint (POST):
``/stop`` (normal abort), ``/term`` (forcibly terminate running steps) and
``/kill`` (hard kill the entire Pipeline build).
"""

from __future__ import annotations

import pytest
import responses
from click.testing import CliRunner

from jcli.cli import cli

BASE_URL = "http://jenkins.example.com"
CRUMB_URL = f"{BASE_URL}/crumbIssuer/api/json"


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def isolated_config(tmp_path, monkeypatch):
    """Point the config file at a temp profile and drop env overrides."""
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        "active_profile: default\n"
        "profiles:\n"
        "  default:\n"
        "    url: %s\n"
        "    username: admin\n"
        "    api_token: fake-token\n" % BASE_URL,
        encoding="utf-8",
    )
    monkeypatch.setattr("jcli.sdk.config.DEFAULT_CONFIG_FILE", cfg)
    monkeypatch.delenv("JCLI_URL", raising=False)
    monkeypatch.delenv("JCLI_PROFILE", raising=False)
    return cfg


@pytest.mark.parametrize(
    "subcommand,endpoint",
    [
        ("stop", "stop"),
        ("term", "term"),
        ("kill", "kill"),
    ],
)
@responses.activate
def test_build_control_posts_endpoint(runner, isolated_config, subcommand, endpoint) -> None:
    responses.add(
        responses.GET,
        CRUMB_URL,
        json={"crumbRequestField": "Jenkins-Crumb", "crumb": "test-crumb"},
        status=200,
    )
    responses.add(
        responses.POST,
        f"{BASE_URL}/job/my-job/42/{endpoint}",
        status=200,
    )

    result = runner.invoke(cli, ["build", subcommand, "my-job", "42"])

    assert result.exit_code == 0, result.output
    post_calls = [
        call for call in responses.calls if call.request.method == "POST"
    ]
    assert len(post_calls) == 1
    assert post_calls[0].request.url == f"{BASE_URL}/job/my-job/42/{endpoint}"
    assert post_calls[0].request.headers["Jenkins-Crumb"] == "test-crumb"


@responses.activate
def test_build_kill_supports_folder_job_path(runner, isolated_config) -> None:
    """Job names with ``/`` map to nested ``/job/`` URL segments."""
    responses.add(
        responses.GET,
        CRUMB_URL,
        json={"crumbRequestField": "Jenkins-Crumb", "crumb": "test-crumb"},
        status=200,
    )
    responses.add(
        responses.POST,
        f"{BASE_URL}/job/folder/job/branch/7/kill",
        status=200,
    )

    result = runner.invoke(cli, ["build", "kill", "folder/branch", "7"])

    assert result.exit_code == 0, result.output
    post_calls = [
        call for call in responses.calls if call.request.method == "POST"
    ]
    assert len(post_calls) == 1
    assert post_calls[0].request.url == f"{BASE_URL}/job/folder/job/branch/7/kill"
