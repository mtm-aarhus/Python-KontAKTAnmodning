"""This module contains configuration constants used across the framework"""

# The number of times the robot retries on an error before terminating.
MAX_RETRY_COUNT = 3

# Whether the robot should be marked as failed if MAX_RETRY_COUNT is reached.
FAIL_ROBOT_ON_TOO_MANY_ERRORS = False

# Error screenshot config
SMTP_SERVER = "smtp.adm.aarhuskommune.dk"
SMTP_PORT = 25
SCREENSHOT_SENDER = "kontaktanmodning@aarhus.dk"

# Constant/Credential names
ERROR_EMAIL = "Error Email"


# Queue specific configs
# ----------------------

# The name of the job queue (if any). OS2Forms lægger et køelement her for hver
# indsendelse: {"application_uuid": "<indsendelsens uuid>"}.
QUEUE_NAME = "KontAKTAnmodning"

# The limit on how many queue elements to process
MAX_TASK_COUNT = 100

# Number of attempts per queue_element (1 is no retry, 2 is 2 total attempts and so on).
# To forsøg er sikkert: KontAKT opretter én sag pr. indsendelse (uuid'et står på
# sagen med et unikt indeks), så et forsøg mere giver den sag, der findes.
QUEUE_ATTEMPTS = 2

# ----------------------

# OO-navne.
#   Credential OS2FormsAPI                 username = webform_rest-adressen (fx
#                                          https://.../da/webform_rest/), password = api-key
#   Constant   KontAKTAnmodningWebform     formularens maskinnavn i OS2Forms
#   Credential KontAKTAPI                  username = KontAKTs adresse, password = X-API-Key
CREDENTIAL_OS2FORMS = "OS2FormsAPI"
CONSTANT_WEBFORM = "KontAKTAnmodningWebform"
CREDENTIAL_KONTAKT = "KontAKTAPI"

# Send ansøgeren en kvittering fra KontAKT med sagens nummer i emnet. Formularen
# lover den, og et svar på den lander på sagen. Sæt False, hvis OS2Forms selv
# sender kvitteringen - men så kan ansøgerens svar ikke findes ud af til sagen.
SEND_KVITTERING = True

# Hvilket team en kategori går til (besluttet 2026-05-12: mappingen står her og
# ikke i KontAKTs database). Navnene skal være teamnavne i KontAKT - store og små
# bogstaver er ligegyldige. Kender KontAKT ikke navnet, lægges sagen under fælles,
# og robotten skriver det i loggen.
#
# None = fælles (ingen fast modtager): sagsbehandlerne tager den fra
# "Ikke fordelt". En anmodning fra postlisten går altid til fælles - sagsnummeret
# afgør, hvem der skal have den.
KATEGORI_TEAM = {
    "113": "Plan og Byggeri",           # Byggetilladelser og byggeri
    "114": "Plan og Byggeri",           # Byplanlægning og udvikling
    "115": None,                        # Miljø, virksomheder, affald og støj - ikke afklaret
                                        # (Klima og Energi eller Natur og Miljø?)
    "120": "Natur og Miljø",            # Jord, vand og olietanke
    "122": "Byrum",                     # Veje og trafik
    "123": "Byliv",                     # Natur og grønne områder
    "125": "Klima og Energi",           # Energi og klima
    "127": None,                        # Andre emner
    "189": "Aarhus Ejendomme",          # Kommunale ejendomme og bygninger
    "190": "Rådmandssekretariatet",     # Politik og tværgående sager
}
