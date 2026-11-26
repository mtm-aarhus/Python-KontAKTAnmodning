"""This module handles resetting the state of the computer so the robot can work with a clean slate.

For this robot the "state" is the cached OS2Forms and KontAKT credentials and an
HTTP session to each. ``open_all`` opens them and returns a :class:`Client`;
``reset`` re-opens them, so the queue framework can reconnect on a retry.
"""

import requests
from OpenOrchestrator.orchestrator_connection.connection import OrchestratorConnection

from robot_framework import config


class Client:
    """OS2Forms + KontAKT, opened once per run and reused for every queue element.

    Mangler formularens maskinnavn (constanten), siger robotten fra HER - før den
    tager et eneste køelement. Ellers ville hver indsendelse fejle på samme måde
    og blive markeret som fejlet, selv om der ikke er noget galt med den.
    """

    def __init__(self, orchestrator_connection: OrchestratorConnection):
        os2forms = orchestrator_connection.get_credential(config.CREDENTIAL_OS2FORMS)
        self.os2forms_url = os2forms.username.rstrip("/") + "/"
        self.os2forms = requests.Session()
        self.os2forms.headers.update({"api-key": os2forms.password})

        webform = orchestrator_connection.get_constant(config.CONSTANT_WEBFORM)
        self.webform = ((webform.value if webform else "") or "").strip()
        if not self.webform:
            raise RuntimeError(
                f"OO-constanten {config.CONSTANT_WEBFORM} mangler: formularens maskinnavn i OS2Forms.")

        kontakt = orchestrator_connection.get_credential(config.CREDENTIAL_KONTAKT)
        self.kontakt_base = kontakt.username.rstrip("/")
        self.kontakt = requests.Session()
        self.kontakt.headers.update({"X-API-Key": kontakt.password,
                                     "Content-Type": "application/json"})

    def close(self) -> None:
        self.os2forms.close()
        self.kontakt.close()


_client: Client | None = None


def reset(orchestrator_connection: OrchestratorConnection) -> Client:
    """Clean up, close/kill all programs, then (re)open the connections.

    Returns the freshly-opened :class:`Client` so the queue framework can reuse
    it across queue elements (and reconnect by calling ``reset`` again)."""
    orchestrator_connection.log_trace("Resetting.")
    clean_up(orchestrator_connection)
    close_all(orchestrator_connection)
    kill_all(orchestrator_connection)
    return open_all(orchestrator_connection)


def clean_up(orchestrator_connection: OrchestratorConnection) -> None:
    """Do any cleanup needed to leave a blank slate."""
    orchestrator_connection.log_trace("Doing cleanup.")


def close_all(orchestrator_connection: OrchestratorConnection) -> None:
    """Gracefully close all applications used by the robot."""
    global _client  # pylint: disable=global-statement
    orchestrator_connection.log_trace("Closing all applications.")
    if _client is not None:
        _client.close()
        _client = None


def kill_all(orchestrator_connection: OrchestratorConnection) -> None:
    """Forcefully close all applications used by the robot."""
    orchestrator_connection.log_trace("Killing all applications.")


def open_all(orchestrator_connection: OrchestratorConnection) -> Client:
    """Open all connections used by the robot and return them as a :class:`Client`."""
    global _client  # pylint: disable=global-statement
    orchestrator_connection.log_trace("Opening OS2Forms and KontAKT sessions.")
    _client = Client(orchestrator_connection)
    return _client
