# Python-KontAKTAnmodning

Turns a request for access to documents (*anmodning om aktindsigt*) submitted
through **OS2Forms** into a case in **KontAKT**. Replaces the old route, where
Zapier made a Deskpro ticket and the AktBob worker checked it afterwards.

## What it does

For each queue element in `KontAKTAnmodning`:

1. Reads `application_uuid` from the element (OS2Forms puts it there).
2. Fetches the submission from OS2Forms:
   `GET <webform_rest>/<webform>/submission/<uuid>` with the `api-key` header.
3. **Translates** the form into KontAKT's universal *create case* contract
   (`process.oversaet`). Everything that is about this form lives here: field
   names, Ja/Nej, the category code with a trailing space, the free-text period,
   and the team for the category (`config.KATEGORI_TEAM`). Requests from the
   postliste always go to *fælles*.
4. Posts it to `POST /api/v1/cases`. KontAKT knows nothing about OS2Forms. It
   validates the contract (see `app/intake.py` in KontAKT), creates the case
   unassigned, starts journalising it, and sends the receipt when asked to
   (`config.SEND_KVITTERING`).

The submission's uuid goes along as `source_ref` (with `source: "os2forms"`). The
same submission twice gives the same case, so retries are safe.

A change in the form is a change in `process.oversaet`; KontAKT doesn't need a new
release. Another source of cases would be its own robot with its own translation
to the same endpoint.

## Input (one submission)

```json
{"application_uuid": "e273c476-01f8-4531-85ca-b16954c2eaf0"}
```

An element may also carry `"webform": "<maskinnavn>"` to override the constant.

## OO configuration

| Kind | Name | Value |
|------|------|-------|
| Credential | `OS2FormsAPI` | username = the webform_rest address (e.g. `https://…/da/webform_rest/`), password = api-key |
| Constant | `KontAKTAnmodningWebform` | the form's machine name in OS2Forms |
| Credential | `KontAKTAPI` | username = KontAKT's address, password = the X-API-Key |
| Constant | `Error Email` | where error screenshots go |

Without `KontAKTAnmodningWebform` the robot stops before taking any queue
element, so no submission is marked failed because of missing configuration.

## Errors

- **The submission doesn't exist in OS2Forms (404), or KontAKT refuses it (400):**
  a business error. The element fails without a retry. KontAKT names the field.
- **Anything else** (network, OS2Forms or KontAKT down): one more attempt, then the
  element fails.
- **KontAKT's warnings** go into the OO log: an unknown team or category, an
  invalid email. The case is created anyway.

The robot writes no personal data to the OO log, only the submission uuid, the
case number and KontAKT's warnings (which contain none).

## Trying it

`sandbox.py` fetches one submission and prints the form fields and the exact body
that would be posted, without sending it. Set the uuid in the file first, and set
`SEND = True` to post it.

The translation is tested in KontAKT's suite (`tests/test_opret_sag.py`), which
runs this robot's `process.py` against KontAKT's test client.
