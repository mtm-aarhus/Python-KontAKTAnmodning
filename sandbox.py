"""Hent én indsendelse fra OS2Forms, og vis hvad robotten ville sende til KontAKT.

SENDER INTET til KontAKT. Til at se, hvordan formularens felter faktisk ser ud,
før robotten kører rigtigt. Sæt UUID herunder, og kør:

    uv run python sandbox.py

Sæt SEND = True for at sende den til KontAKT bagefter, nøjagtig som robotten gør.
"""
import json
import os

from OpenOrchestrator.orchestrator_connection.connection import OrchestratorConnection

from robot_framework import process, reset

UUID = "e273c476-01f8-4531-85ca-b16954c2eaf0"
SEND = False

orchestrator_connection = OrchestratorConnection(
    "KontAKTAnmodning",
    os.getenv("OpenOrchestratorSQL"),
    os.getenv("OpenOrchestratorKey"),
    None,
    None,
)
client = reset.open_all(orchestrator_connection)
payload = process.hent_indsendelse(client, client.webform, UUID)
body = process.oversaet(UUID, client.webform, payload)

print("=== formularens felter fra OS2Forms ===")
for noegle, vaerdi in sorted(payload["data"].items()):
    print(f"  {noegle}: {vaerdi!r}")
print("\n=== det, robotten sender til KontAKT (POST /api/v1/cases) ===")
print(json.dumps(body, ensure_ascii=False, indent=2))

if SEND:
    print("\n=== KontAKTs svar ===")
    print(json.dumps(process.opret_sag(client, body), ensure_ascii=False, indent=2))
