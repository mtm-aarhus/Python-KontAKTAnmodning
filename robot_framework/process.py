"""KontAKT: en anmodning om aktindsigt fra OS2Forms bliver til en sag.

OS2Forms lægger et køelement i ``KontAKTAnmodning`` for hver indsendelse:

    {"application_uuid": "12345"}

Robotten henter indsendelsen fra OS2Forms (webform_rest), OVERSÆTTER formularens
felter til KontAKTs universelle "opret sag" (POST /api/v1/cases, kontrakten står i
app/intake.py i KontAKT) og sender den. KontAKT kender ikke OS2Forms: alt, der
handler om formularen - feltnavne, Ja/Nej, kategorien med mellemrum efter, hvilket
team en kategori går til - står her. En ændring i formularen er en ændring i den
her fil; en ny kilde er en ny robot med sin egen oversættelse.

SÅDAN GJORDE DEN GAMLE VEJ
    En indsendelse blev til en Deskpro-sag uden om AktBob (Zapier), og AktBob
    slog bagefter indsendelsen op i OS2Forms (``<webform>/submission/<uuid>`` med
    ``api-key``-headeren - det samme kald som her) og tjekkede, at der fandtes én
    Deskpro-sag med indsendelsens id. Her sendes uuid'et som ``source_ref``, og
    KontAKT giver den eksisterende sag, hvis den samme indsendelse kommer igen.

FEJL
    - indsendelsen findes ikke i OS2Forms (404), eller KontAKT siger, at den ikke
      kan blive til en sag (400): BusinessError. Køelementet fejler uden nye
      forsøg - et forsøg mere giver samme svar.
    - alt andet (netværk, OS2Forms eller KontAKT nede): et forsøg mere, så fejl.
      Sikkert, fordi KontAKT kun opretter én sag pr. indsendelse.

Robotten skriver ingen personoplysninger i OO's log - kun indsendelsens uuid,
sagens nummer og KontAKTs advarsler (som ikke indeholder nogen).

OO config:
    Credential OS2FormsAPI              username = webform_rest-adressen, password = api-key
    Constant   KontAKTAnmodningWebform  formularens maskinnavn i OS2Forms
    Credential KontAKTAPI               username = KontAKTs adresse, password = X-API-Key
"""
import json
import uuid
from typing import Any, Optional

from OpenOrchestrator.database.queues import QueueElement
from OpenOrchestrator.orchestrator_connection.connection import OrchestratorConnection

from robot_framework import config
from robot_framework.exceptions import BusinessError

TIMEOUT = 60
KILDE = "os2forms"

#: Formularens svar på "Hvilken type oplysninger søger du indsigt i?" -> KontAKTs koder.
LOVGRUNDLAG = {"offentlighedsloven": "offentlighedsloven",
               "forvaltningsloven": "forvaltningsloven",
               "ved ikke": "ukendt"}


# ----- OS2Forms' former ---------------------------------------------------------


def _entity(entity: dict, felt: str):
    """En værdi fra OS2Forms' entity: ``{"serial": [{"value": 12}]}`` -> 12."""
    vaerdi = (entity or {}).get(felt)
    if isinstance(vaerdi, list):
        return (vaerdi[0] or {}).get("value") if vaerdi else None
    return vaerdi


def tekst(vaerdi: Any) -> Optional[str]:
    """En formularværdi som tekst, eller None. Forstår de former, OS2Forms giver:

    - en streng
    - et tekstfelt med format: ``{"value": "...", "format": "plain_text"}``
    - en adresse eller lignende: ``{"address": "..."}`` / ``{"title": "..."}``
    - en liste (flere værdier): forbundet med komma
    """
    if vaerdi is None:
        return None
    if isinstance(vaerdi, dict):
        for noegle in ("value", "address", "title", "text", "name"):
            if vaerdi.get(noegle):
                return tekst(vaerdi[noegle])
        return None
    if isinstance(vaerdi, (list, tuple)):
        dele = [t for t in (tekst(v) for v in vaerdi) if t]
        return ", ".join(dele) if dele else None
    s = str(vaerdi).strip()
    return s or None


def ja_nej(vaerdi: Any) -> Optional[bool]:
    s = (tekst(vaerdi) or "").lower()
    return True if s == "ja" else False if s == "nej" else None


# ----- oversættelsen ------------------------------------------------------------


def er_postliste(data: dict) -> bool:
    return ja_nej(data.get("oensker_du_adgang_til_indhold_fra_postlisten")) is True


def kategori(data: dict) -> Optional[str]:
    """Kategorikoden. Formularen har en med mellemrum efter ("115 "), så den trimmes."""
    return tekst(data.get("kategori_for_aktindsigt"))


def team_for(data: dict) -> Optional[str]:
    """Teamet for indsendelsens kategori - None er fælles. Postlisten går altid til fælles:
    det er sagsnummeret og ikke kategorien, der afgør, hvem der skal have den."""
    if er_postliste(data):
        return None
    return config.KATEGORI_TEAM.get(kategori(data) or "")


def oversaet(submission_uuid: str, webform: str, payload: dict) -> dict:
    """En indsendelse fra OS2Forms som KontAKTs "opret sag" (POST /api/v1/cases).

    Feltnavnene er formularens maskinnavne (KontAKT: OS2Forms formular/source.txt).
    """
    data = payload["data"]
    entity = payload.get("entity") or {}
    postliste = er_postliste(data)
    kode = kategori(data)

    ekstra = []
    if tekst(data.get("tidsperiode_for_aktindsigt")):
        # Fri tekst i formularen ("2020 til i dag") - ikke et datointerval.
        ekstra.append({"label": "Tidsperiode", "value": tekst(data.get("tidsperiode_for_aktindsigt"))})
    serial = _entity(entity, "serial")
    if serial:
        ekstra.append({"label": "Indsendelse i OS2Forms", "value": f"{webform} nr. {serial}"})

    body = {
        "source": KILDE,
        # Køelementets uuid, som er kontrolleret - det er det, sagen kendes på.
        "source_ref": submission_uuid,
        "title": tekst(data.get("emne_for_aktindsigt")) or "Anmodning om aktindsigt",
        "description": tekst(data.get("formaal_med_aktindsigt2")),
        # completed er indsendelsen; created er, hvornår den blev påbegyndt.
        "received_at": _entity(entity, "completed") or _entity(entity, "created"),
        "applicant_name": tekst(data.get("ansoeger_navn")),
        "applicant_email": (tekst(data.get("ansoeger_email")) or "").lower() or None,
        "applicant_phone": tekst(data.get("ansoeger_tlf_nr")),
        "applicant_company": tekst(data.get("evt_navn_paa_virksomhed")),
        "category_code": int(kode) if kode and kode.isdigit() else None,
        "law_type": None if postliste else LOVGRUNDLAG.get(
            (tekst(data.get("hvilken_type_oplysninger_soeger_du_indsigt_i_")) or "").lower()),
        "team": team_for(data),
        "address": tekst(data.get("hvilken_adresse_er_du_interesseret_i_")),
        "known_sagsnumre": tekst(data.get("hvis_du_allerede_er_bekendt_med_konkrete_sagsnumre_som_du_oenske")),
        "postliste": {
            "location": tekst(data.get("dokumentets_organisatoriske_placering")),
            "sagsnumre": tekst(data.get("sagsnummer_fra_dokumentet_paa_postlisten")),
            "all_docs": ja_nej(data.get("er_du_interesseret_i_alle_dokumenter_paa_sagen")),
            "dokument_ids": tekst(data.get("angiv_dokument_id_fra_postlisten")),
        } if postliste else None,
        "extra": ekstra,
        "send_receipt": config.SEND_KVITTERING,
    }
    # Tomme felter sendes ikke: KontAKT skal ikke gætte, om null betyder "tom" eller
    # "ikke spurgt". (postliste: null betyder "ikke en postlisteanmodning" og bliver.)
    return {k: v for k, v in body.items() if v not in (None, [], "") or k == "postliste"}


# ----- OS2Forms og KontAKT -------------------------------------------------------


def hent_indsendelse(client, webform: str, submission_uuid: str) -> dict:
    """Indsendelsen fra OS2Forms: ``{"entity": {...}, "data": {...}}``."""
    url = f"{client.os2forms_url}{webform}/submission/{submission_uuid}"
    resp = client.os2forms.get(url, timeout=TIMEOUT)
    if resp.status_code == 404:
        raise BusinessError(f"Indsendelsen {submission_uuid} findes ikke i formularen {webform}.")
    if resp.status_code in (401, 403):
        raise RuntimeError(f"OS2Forms afviste api-nøglen ({resp.status_code}). Tjek {config.CREDENTIAL_OS2FORMS}.")
    resp.raise_for_status()
    payload = resp.json()
    if not isinstance(payload.get("data"), dict):
        raise BusinessError(f"Indsendelsen {submission_uuid} har ingen formulardata.")
    return payload


def opret_sag(client, body: dict) -> dict:
    """POST /api/v1/cases. 400 er en henvendelse, der ikke kan blive til en sag."""
    resp = client.kontakt.post(f"{client.kontakt_base}/api/v1/cases",
                               data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                               timeout=TIMEOUT)
    if resp.status_code == 400:
        try:
            svar = resp.json()
            fejl = "; ".join(f"{k}: {v}" for k, v in (svar.get("fields") or {}).items()) or svar.get("error")
        except ValueError:
            fejl = resp.text[:300]
        raise BusinessError(f"KontAKT kan ikke oprette sagen: {fejl}")
    if resp.status_code in (401, 403):
        raise RuntimeError(f"KontAKT afviste nøglen ({resp.status_code}). Tjek {config.CREDENTIAL_KONTAKT}.")
    resp.raise_for_status()
    return resp.json()


# pylint: disable-next=unused-argument
def process(orchestrator_connection: OrchestratorConnection, queue_element: QueueElement | None = None,
            client=None) -> None:
    """Én indsendelse: hent den i OS2Forms, oversæt den, og opret sagen i KontAKT."""
    try:
        element = json.loads(queue_element.data or "{}")
    except (ValueError, AttributeError) as exc:
        raise BusinessError(f"Køelementet er ikke gyldig JSON: {exc}") from exc
    raa = element.get("application_uuid")
    try:
        submission_uuid = str(uuid.UUID(str(raa)))
    except (ValueError, TypeError) as exc:
        raise BusinessError(f"application_uuid mangler eller er ikke et uuid: {raa!r}") from exc

    # Et køelement må gerne sige, hvilken formular det kommer fra; ellers den fra constanten.
    webform = str(element.get("webform") or client.webform).strip()

    payload = hent_indsendelse(client, webform, submission_uuid)
    svar = opret_sag(client, oversaet(submission_uuid, webform, payload))

    if svar.get("duplicate"):
        orchestrator_connection.log_info(
            f"Indsendelsen {submission_uuid} er allerede sag {svar.get('public_ref')} - intet nyt oprettet.")
    else:
        orchestrator_connection.log_info(
            f"Indsendelsen {submission_uuid} er oprettet som sag {svar.get('public_ref')} "
            f"(id {svar.get('case_id')}, team: {svar.get('team') or 'fælles'}, "
            f"kvittering: {'ja' if svar.get('receipt_email_id') else 'nej'}).")
    for advarsel in svar.get("warnings") or []:
        orchestrator_connection.log_info(f"ADVARSEL fra KontAKT om sag {svar.get('public_ref')}: {advarsel}")
