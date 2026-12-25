import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text

from chargeweave import organisations
from chargeweave.background import clean_up

from .conftest import Api, picture

MIRA = "mira@example.com"
JONAS = "jonas@example.com"


@pytest.fixture
def mira(api: Api) -> str:
    return api.account(MIRA)


@pytest.fixture
def base(api: Api, mira: str) -> str:
    """The address of an organisation that Mira owns."""
    return f"/organisations/{api.organisation(mira)}"


def members(api: Api, token: str, base: str) -> dict[str, dict[str, Any]]:
    status, answer = api.call("GET", f"{base}/members", token=token)
    assert status == 200, answer
    return {member["email"]: member for member in answer}


def join(api: Api, owner: str, base: str, email: str, role: str) -> str:
    return api.join(owner, base.removeprefix("/organisations/"), email, role)


def test_creating_and_renaming_an_organisation(api: Api, mira: str) -> None:
    assert api.call("GET", "/organisations", token=mira) == (200, [])
    created = api.post("/organisations", 201, mira, name=" Nordlicht Laden ")
    assert (created["name"], created["role"]) == ("Nordlicht Laden", "owner")
    assert api.call("GET", "/organisations", token=mira) == (200, [created])

    base = f"/organisations/{created['id']}"
    assert api.call("PATCH", base, {"name": ""}, mira)[1]["fields"] == {"name": "required"}
    status, renamed = api.call("PATCH", base, {"name": "Südwind Laden"}, mira)
    assert (status, renamed) == (200, created | {"name": "Südwind Laden"})
    assert api.call("GET", base, token=mira) == (200, renamed)


def test_an_invitation_makes_a_member(api: Api, mira: str, base: str) -> None:
    jonas = api.account(JONAS)
    api.post(f"{base}/invitations", 202, mira, email=" JONAS@example.com", role="operator")
    mail = api.outbox.sent[-1]
    assert (mail.to, mail.subject) == (JONAS, "Join Nordlicht Laden on Chargeweave")
    assert "http://web.test/en/invitation?token=" in mail.body
    [pending] = api.call("GET", f"{base}/invitations", token=mira)[1]
    assert (pending["email"], pending["role"]) == (JONAS, "operator")

    link = api.outbox.last_token(JONAS)
    # The link alone isn't enough: it is for the invited address.
    assert api.post("/invitations/accept", 403, mira, token=link)["code"] == "wrong_account"
    joined = api.post("/invitations/accept", 200, jonas, token=link)
    assert joined["role"] == "operator"
    api.post("/invitations/accept", 400, jonas, token=link)

    assert members(api, jonas, base)[JONAS]["role"] == "operator"
    assert api.call("GET", f"{base}/invitations", token=mira) == (200, [])
    again = api.post(f"{base}/invitations", 409, mira, email=JONAS, role="viewer")
    assert again["code"] == "already_member"


def test_a_new_invitation_replaces_the_last_one(api: Api, mira: str, base: str) -> None:
    jonas = api.account(JONAS)
    api.post(f"{base}/invitations", 202, mira, email=JONAS, role="owner")
    first = api.outbox.last_token(JONAS)
    api.post(f"{base}/invitations", 202, mira, email=JONAS, role="viewer")
    api.post("/invitations/accept", 400, jonas, token=first)
    second = api.outbox.last_token(JONAS)
    assert api.post("/invitations/accept", 200, jonas, token=second)["role"] == "viewer"


def test_revoked_and_expired_invitations_do_not_work(
    api: Api, owner: Engine, mira: str, base: str
) -> None:
    jonas = api.account(JONAS)
    api.post(f"{base}/invitations", 202, mira, email=JONAS, role="viewer")
    [pending] = api.call("GET", f"{base}/invitations", token=mira)[1]
    revoke = f"{base}/invitations/{pending['id']}"
    assert api.call("DELETE", revoke, token=mira)[0] == 204
    assert api.call("DELETE", revoke, token=mira)[0] == 404
    api.post("/invitations/accept", 400, jonas, token=api.outbox.last_token(JONAS))

    api.post(f"{base}/invitations", 202, mira, email=JONAS, role="viewer")
    with owner.begin() as db:
        db.execute(text("UPDATE invitations SET expires_at = now()"))
    api.post("/invitations/accept", 400, jonas, token=api.outbox.last_token(JONAS))
    api.in_server(clean_up)
    with owner.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM invitations")) == 0


def test_changing_roles_and_removing_members(api: Api, mira: str, base: str) -> None:
    jonas = join(api, mira, base, JONAS, "viewer")
    member = f"{base}/members/{members(api, mira, base)[JONAS]['user_id']}"
    assert api.call("PATCH", member, {"role": "king"}, mira)[0] == 422
    assert api.call("PATCH", member, {"role": "operator"}, mira)[0] == 204
    assert members(api, jonas, base)[JONAS]["role"] == "operator"

    assert api.call("DELETE", member, token=mira)[0] == 204
    assert api.call("DELETE", member, token=mira)[0] == 404
    # Gone for them at once, though they are still signed in.
    assert api.call("GET", base, token=jonas)[0] == 404
    assert api.call("GET", "/organisations", token=jonas) == (200, [])


def test_there_is_always_an_owner(api: Api, mira: str, base: str) -> None:
    jonas = join(api, mira, base, JONAS, "viewer")
    ids = {email: member["user_id"] for email, member in members(api, mira, base).items()}
    me = f"{base}/members/{ids[MIRA]}"
    for method, body in (("PATCH", {"role": "viewer"}), ("DELETE", None)):
        status, answer = api.call(method, me, body, mira)
        assert (status, answer["code"]) == (409, "last_owner")

    api.call("PATCH", f"{base}/members/{ids[JONAS]}", {"role": "owner"}, mira)
    assert api.call("DELETE", me, token=mira)[0] == 204
    assert list(members(api, jonas, base)) == [JONAS]


def test_two_owners_can_not_leave_at_once(
    api: Api, mira: str, base: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    jonas = join(api, mira, base, JONAS, "owner")
    ids = {email: member["user_id"] for email, member in members(api, mira, base).items()}
    check = organisations._require_another_owner

    async def slow_check(*args: Any) -> None:
        await check(*args)
        await asyncio.sleep(0.3)  # long enough for the other request to get here too

    monkeypatch.setattr(organisations, "_require_another_owner", slow_check)
    with ThreadPoolExecutor() as threads:
        answers = threads.map(
            lambda who: api.call("DELETE", f"{base}/members/{ids[who[0]]}", token=who[1])[0],
            [(MIRA, mira), (JONAS, jonas)],
        )
    assert sorted(answers) == [204, 409]


# What each role may do. A route that isn't listed fails the test below.
MEMBERS_MAY = {
    "getPlugAndCharge",
    "getBranding",
    "getPartnerCommand",
    "getPartnerSite",
    "listPartnerBills",
    "listPartnerSessions",
    "listPartnerSites",
    "getUptime",
    "getSiteUptime",
    "getStationUptime",
    "listDowntimes",
    "exportUptime",
    "getUsage",
    "getForecast",
    "planGrowth",
    "getAssistant",
    "listConversations",
    "exportUsage",
    "listMaintenance",
    "listStationSettings",
    "reconcilePayments",
    "getAgreement",
    "listStatements",
    "getStatement",
    "getInvoiceDetails",
    "getInvoice",
    "getOrganisation",
    "listMembers",
    "listSites",
    "getSite",
    "listCircuits",
    "listBatteries",
    "getSitePower",
    "listStations",
    "listReservations",
    "getStation",
    "listChargingSessions",
    "getChargingSession",
    "listReadings",
    "getSessionCosts",
    "listLedger",
    "listPayments",
    "listBalances",
    "exportLedger",
    "listRevenue",
    "listPowerReasons",
    "whatIf",
    "followChanges",
    "getStationCommand",
    "listAlarms",
    "getAlarm",
    "listTickets",
    "getTicket",
    "listChecklists",
    "listParts",
    "listPartPlaces",
    "listPartMovements",
    "getPhoto",
    "countAlarms",
    "getAlarmSettings",
    "search",
    "listVehicles",
    "getVehicle",
    "getReadiness",
    "listPriceLists",
    "getPriceList",
    "workOutPrice",
}
# Of what members may. The rest is none of their business.
TECHNICIANS_SEE = {
    "getPlugAndCharge",
    "getBranding",
    "listStationSettings",
    "listBatteries",
    "getOrganisation",
    "listMembers",
    "listAlarms",
    "getAlarm",
    "countAlarms",
    "getAlarmSettings",
    "listChargingSessions",
    "getChargingSession",
    "listReadings",
    "listPowerReasons",
    "getSitePower",
    "listReservations",
    "listSites",
    "getSite",
    "listStations",
    "getStation",
    "listCircuits",
    "getStationCommand",
    "listTickets",
    "getTicket",
    "listChecklists",
    "listParts",
    "listPartPlaces",
    "listPartMovements",
    "getPhoto",
    "search",
    "followChanges",
    "getUptime",
    "getSiteUptime",
    "getStationUptime",
    "listDowntimes",
    "exportUptime",
    "getUsage",
    "getForecast",
    "planGrowth",
    "getAssistant",
    "listConversations",
    "exportUsage",
    "listMaintenance",
}
WORKERS_MAY = {
    "takeAlarm",
    "emailMeAlarms",
    "addTicket",
    "changeTicket",
    "useChecklist",
    "dropChecklist",
    "answerStep",
    "addPhoto",
    "deletePhoto",
    "movePart",
    "usePart",
    "giveBackPart",
    "commandStation",
    "listMessages",
    "listInvestigations",
    "investigate",
}
OPERATORS_MAY = {
    "addContract",
    "renewContract",
    "turnOnPlugAndCharge",
    "turnOffPlugAndCharge",
    "commandPartner",
    "planMaintenance",
    "endMaintenance",
    "listModelSettings",
    "setModelSettings",
    "listDifferentStations",
    "setStationSettingsBack",
    "listFirmware",
    "startFirmwareCampaign",
    "listFirmwareCampaigns",
    "getFirmwareCampaign",
    "listFirmwareUpdates",
    "changeFirmwareCampaign",
    "addPart",
    "changePart",
    "deletePart",
    "addPartPlace",
    "changePartPlace",
    "deletePartPlace",
    "createSite",
    "changeSite",
    "deleteSite",
    "setStay",
    "setTariff",
    "setGuests",
    "shareSite",
    "arrangeSite",
    "setWish",
    "addCircuit",
    "changeCircuit",
    "deleteCircuit",
    "setBuilding",
    "replaceMeterKey",
    "setBattery",
    "replaceBatteryKey",
    "wireStation",
    "createStation",
    "renameStation",
    "setOutlet",
    "replaceStationPassword",
    "deleteStation",
    "listCards",
    "addCard",
    "reserve",
    "cancelReservation",
    "changeCard",
    "deleteCard",
    "addVehicle",
    "changeVehicle",
    "deleteVehicle",
    "setTimetable",
    "addChecklist",
    "changeChecklist",
    "deleteChecklist",
    "addPriceList",
    "renamePriceList",
    "deletePriceList",
    "changePrices",
    "withdrawPrices",
    "setUsualPriceList",
    "setPriceListOfSite",
    "setPriceListOfStation",
    "commandStations",
    "listBulkCommands",
    "getBulkCommand",
    "listBulkStations",
    "stopBulkCommand",
}
OWNERS_MAY = {
    "getRoaming",
    "setRoaming",
    "listPartners",
    "invitePartner",
    "joinPartner",
    "endPartner",
    "setAgreement",
    "deleteAgreement",
    "setInvoiceDetails",
    "changeOrganisation",
    "setAssistant",
    "exportOrganisation",
    "deleteOrganisation",
    "setColour",
    "setLogo",
    "deleteLogo",
    "setMemberRole",
    "removeMember",
    "listInvitations",
    "invite",
    "revokeInvitation",
    "listAuditLog",
    "listApiKeys",
    "addApiKey",
    "deleteApiKey",
    "listWebhooks",
    "addWebhook",
    "changeWebhook",
    "deleteWebhook",
    "listDeliveries",
    "testWebhook",
    "sendDeliveryAgain",
    "getSso",
    "addDomain",
    "checkDomain",
    "deleteDomain",
    "setIdentityProvider",
    "deleteIdentityProvider",
    "requireSso",
    "makeScimToken",
    "deleteScimToken",
    "listRoles",
    "addRole",
    "changeRole",
    "deleteRole",
    "setAlarmRules",
}
# Meters have a key of their own. Nobody's sign-in is good for it.
# Whatever the role: nobody sees the conversations of others, and nobody has turned it on here.
WITH_THE_ASSISTANT = {"askQuestion": 409, "getConversation": 404, "deleteConversation": 404}
METERS_MAY = {"measureBuilding", "reportBattery"}
PRICES = {"currency": "EUR", "tax_percent": 19, "parts": [{"kind": "energy", "price": 0.49}]}
BODIES: dict[str, Any] = {
    "setModelSettings": {"vendor": "x", "model": "x", "settings": []},
    "setStationSettingsBack": {"vendor": "x", "model": "x"},
    "startFirmwareCampaign": {
        "vendor": "x",
        "model": "x",
        "version": "2.0",
        "address": "https://files.example.com/x.bin",
    },
    "changeFirmwareCampaign": {"do": "pause"},
    "setRoaming": {"country": "DE", "party": "NLD"},
    "invitePartner": {"name": "Friend"},
    "shareSite": {"address": None},
    "joinPartner": {"name": "Friend", "url": "https://partner.example", "token": "x"},
    "setAgreement": {"name": "x", "address": "x", "percent": 10, "per_kwh": 0},
    "setInvoiceDetails": {"name": "x", "address": "x", "tax_number": "x", "prefix": ""},
    "addPriceList": {"name": "Another one", "prices": PRICES},
    "renamePriceList": {"name": "Taken over"},
    "changePrices": {"prices": PRICES},
    "setPriceListOfSite": {"price_list_id": None},
    "setPriceListOfStation": {"price_list_id": None},
    "workOutPrice": {
        "prices": PRICES,
        "begins_at": "2027-01-08T18:00:00",
        "kwh": 40,
        "charging_minutes": 60,
    },
    "setBuilding": {"amps": 20},
    "measureBuilding": {"amps": [1, 2, 3]},
    "setBattery": {"battery": {"kwh": 10, "kw": 5}},
    "reportBattery": {"percent": 50, "watts": 0},
    "askQuestion": {"question": "How are we doing?"},
    "setAssistant": {"on": False},
    "changeOrganisation": {"name": "Taken over"},
    "setColour": {"colour": "#c8f31d"},
    "setMemberRole": {"role": "owner"},
    "addRole": {"name": "Another one", "permissions": []},
    "addApiKey": {"name": "Another one", "role": "viewer", "days": 1},
    "addDomain": {"domain": "two.example"},
    "setIdentityProvider": {
        "kind": "oidc",
        "issuer": "https://login.example",
        "client_id": "x",
        "client_secret": "x",
    },
    "requireSso": {"required": False},
    "addWebhook": {"url": "https://two.example/hook", "events": ["alarm.raised"]},
    "changeWebhook": {"events": ["alarm.closed"]},
    "changeRole": {"name": "Taken over", "permissions": []},
    "invite": {"email": "someone@example.com", "role": "owner"},
    "createSite": {"name": "Taken over", "address": "Kiel"},
    "changeSite": {"name": "Taken over", "address": "Kiel"},
    "setStay": {"stay": {"hours": 8, "kwh": 20}},
    "arrangeSite": {"stations": []},
    "setGuests": {"reserve": 50},
    "setTariff": {"on_top": 15, "fed_in": 8},
    "setWish": {"wish": None},
    "createStation": {"name": "Taken over", "identity": "CW-2"},
    "addCircuit": {"name": "Taken over", "amps": 63},
    "changeCircuit": {"name": "Taken over", "amps": 63},
    "wireStation": {"wiring": None},
    "setOutlet": {"outlet": {"kilowatts": 22, "plug": "type_2"}},
    "renameStation": {"name": "Taken over"},
    "commandStation": {"kind": "restart"},
    "addContract": {"label": "Another one"},
    "addCard": {"number": "04B2", "label": "Taken over"},
    "changeCard": {"label": "Taken over"},
    "addVehicle": {"name": "Another one"},
    "changeVehicle": {"name": "Taken over"},
    "setTimetable": {"timetable": {"leaves_at": ["06:30"] * 7, "kwh": 20}},
    "emailMeAlarms": {"email_me": False},
    "changeTicket": {"note": "Taken over"},
    "addChecklist": {"name": "Another one", "steps": [{"text": "Look"}]},
    "changeChecklist": {"name": "Taken over", "steps": [{"text": "Look"}]},
    "answerStep": {"value": True},
    "addPart": {"name": "Another one"},
    "changePart": {"name": "Taken over"},
    "addPartPlace": {"name": "Another one"},
    "changePartPlace": {"name": "Taken over"},
    "setAlarmRules": {
        "offline_minutes": 1,
        "fault_minutes": 1,
        "unused_days": 1,
        "at_risk_minutes": 60,
        "email_minutes": 1,
    },
}


QUERIES = {
    "getPartnerSite": "?country_code=DE&party_id=ABC&id=x",
    "listDifferentStations": "?vendor=x&model=x",
    "search": "?q=one",
    "whatIf": f"?day={date.today() - timedelta(days=2)}",
    "exportLedger": "?month=2027-01",
    "listRevenue": "?year=2027",
    "getUptime": "?month=2027-01",
    "getSiteUptime": "?month=2027-01",
    "getStationUptime": "?month=2027-01",
    "listDowntimes": "?month=2027-01",
    "exportUptime": "?month=2027-01",
    "getUsage": "?first=2027-01-01&last=2027-01-31",
    "exportUsage": "?first=2027-01-01&last=2027-01-31",
}


def body_for(name: str, ids: dict[str, str]) -> Any:
    if name == "commandStations":
        return {"command": {"kind": "restart"}, "station_ids": [ids["station_id"]]}
    if name in ("movePart", "usePart"):
        body = {"part_id": ids["part_id"], "place_id": ids["place_id"], "count": 1}
        return body | ({"kind": "arrived"} if name == "movePart" else {})
    if name == "reserve":
        until = datetime.now(UTC) + timedelta(hours=1)
        return {"evse": 1, "card_id": ids["card_id"], "until": until.isoformat()}
    if name == "commandPartner":
        session = {"country_code": "DE", "party_id": "ABC", "session_id": "x"}
        return {"kind": "stop", "partner_id": ids["partner_id"], **session}
    if name == "planMaintenance":
        ends_at = datetime.now(UTC) + timedelta(hours=1)
        return {"site_id": ids["site_id"], "ends_at": ends_at.isoformat(), "reason": "x"}
    if name == "investigate":
        return {"ticket_id": ids["ticket_id"]}
    if name == "addTicket":
        return {"title": "Another one", "site_id": ids["site_id"]}
    if name in ("addPhoto", "setLogo"):
        return picture()
    if name == "useChecklist":
        return {"checklist_id": ids["checklist_id"]}
    if name == "setUsualPriceList":
        return {"price_list_id": ids["price_list_id"]}
    return BODIES.get(name)


PLACE = {
    "country_code": "DE",
    "party_id": "ABC",
    "id": "x",
    "last_updated": "2027-01-01T10:00:00Z",
    "publish": True,
    "address": "x",
    "city": "x",
    "country": "DEU",
    "coordinates": {"latitude": "54", "longitude": "10"},
    "time_zone": "Europe/Berlin",
    "evses": [],
}
AGREEMENT = BODIES["setAgreement"]
INVOICE: dict[str, Any] = {
    "seller": BODIES["setInvoiceDetails"],
    "language": "en",
    "bill_to": None,
    "site": "Harbour",
    "address": None,
    "station": "One",
    "evse": 1,
    "started_at": "2027-01-01T10:00:00Z",
    "ended_at": "2027-01-01T11:00:00Z",
    "tax_percent": 0,
    "lines": [],
    "cancels": None,
}


def things(api: Api, database: Engine, owner: str, base: str, member: str) -> dict[str, str]:
    """One of everything an organisation can have, by its name in the addresses."""
    api.post(f"{base}/invitations", 202, owner, email="lena@example.com", role="viewer")
    [pending] = api.call("GET", f"{base}/invitations", token=owner)[1]
    site = api.post(f"{base}/sites", 201, owner, name="Harbour", address="Kiel")["id"]
    station = api.post(f"{base}/sites/{site}/stations", 201, owner, name="One", identity="CW-1")
    with database.begin() as db:
        command = db.scalar(
            text(
                "INSERT INTO station_commands (organisation_id, station_id, command)"
                " VALUES (:organisation, :station, :command) RETURNING id::text"
            ),
            {
                "organisation": base.split("/")[-1],
                "station": station["id"],
                "command": '{"kind": "restart"}',
            },
        )
        session = db.scalar(
            text(
                "INSERT INTO charging_sessions"
                " (organisation_id, station_id, transaction_id, started_at)"
                " VALUES (:organisation, :station, '1', now()) RETURNING id::text"
            ),
            {"organisation": base.split("/")[-1], "station": station["id"]},
        )
        alarm = db.scalar(
            text(
                "INSERT INTO alarms (organisation_id, kind, site_id, station_id, since)"
                " VALUES (:organisation, 'fault', :site, :station, now()) RETURNING id::text"
            ),
            {"organisation": base.split("/")[-1], "site": site, "station": station["id"]},
        )
        bulk = db.scalar(
            text(
                "INSERT INTO bulk_commands (organisation_id, command)"
                " VALUES (:organisation, :command) RETURNING id::text"
            ),
            {"organisation": base.split("/")[-1], "command": '{"kind": "restart"}'},
        )
        campaign = db.scalar(
            text(
                "INSERT INTO firmware_campaigns (organisation_id, vendor, model, version, address,"
                " waves, wait_hours, most_failures) VALUES (:organisation, 'a', 'b', '2', 'x',"
                " '{100}', 1, 1) RETURNING id::text"
            ),
            {"organisation": base.split("/")[-1]},
        )
        db.execute(
            text(
                "INSERT INTO reservations (id, organisation_id, station_id, evse, until)"
                " VALUES (:command, :organisation, :station, 1, now() + interval '1 hour')"
            ),
            {
                "command": command,
                "organisation": base.split("/")[-1],
                "station": station["id"],
            },
        )
        invoice = db.scalar(
            text(
                "INSERT INTO invoices (organisation_id, number, payment_id, currency, total, tax,"
                " content) VALUES (:organisation, 'x', uuidv7(), 'EUR', 1, 0, :content)"
                " RETURNING id::text"
            ),
            {"organisation": base.split("/")[-1], "content": json.dumps(INVOICE)},
        )
        statement = db.scalar(
            text(
                "INSERT INTO statements (organisation_id, site_id, site, month, currency, sessions,"
                " kwh, revenue, amount, content) VALUES (:organisation, :site, 'Harbour',"
                " '2027-01', 'EUR', 1, 1, 1, 1, :content) RETURNING id::text"
            ),
            {
                "organisation": base.split("/")[-1],
                "site": site,
                "content": json.dumps({"payer": "x", "payer_address": "x"} | AGREEMENT),
            },
        )
    assert invoice
    assert statement
    steps = [{"text": "Look"}]
    checklist = api.post(f"{base}/checklists", 201, owner, name="Check", steps=steps)["id"]
    work = {"title": "Broken", "site_id": site, "checklist_id": checklist}
    ticket = api.post(f"{base}/tickets", 201, owner, **work)
    photo = str(uuid4())
    path = f"{base}/tickets/{ticket['id']}/photos/{photo}"
    assert api.call("PUT", path, picture(), owner)[0] == 200
    part = api.post(f"{base}/parts", 201, owner, name="Cable")["id"]
    place = api.post(f"{base}/part-places", 201, owner, name="Van")["id"]
    use = str(uuid4())
    path = f"{base}/tickets/{ticket['id']}/parts/{use}"
    assert api.call("PUT", path, {"part_id": part, "place_id": place}, owner)[0] == 200
    work_ends = (datetime.now(UTC) + timedelta(hours=1)).isoformat()
    planned = {"site_id": site, "ends_at": work_ends, "reason": "New cable"}
    maintenance = api.post(f"{base}/maintenance", 201, owner, **planned)["id"]
    party = {"country": "DE", "party": "NLD"}
    assert api.call("PUT", f"{base}/roaming", party, owner)[0] == 200
    partner = api.post(f"{base}/partners", 201, owner, name="Friend")["partner"]["id"]
    with database.begin() as db:
        order = db.scalar(
            text(
                "INSERT INTO partner_orders (organisation_id, partner_id, command, answer_by)"
                " SELECT organisation_id, id, CAST(:command AS jsonb), now() FROM partners"
                " WHERE id = :partner RETURNING id::text"
            ),
            {
                "partner": partner,
                "command": json.dumps(body_for("commandPartner", {"partner_id": partner})),
            },
        )
        db.execute(
            text(
                "UPDATE partners SET state = 'connected', their_token = 'x', versions_url = 'x',"
                " version = '2.2.1', connected_at = now() WHERE id = :id"
            ),
            {"id": partner},
        )
        db.execute(
            text(
                "INSERT INTO partner_objects (organisation_id, partner_id, kind, country_code,"
                " party_id, id, body, changed_at) SELECT organisation_id, id, 'location', 'DE',"
                " 'ABC', 'x', CAST(:body AS jsonb), now() FROM partners WHERE id = :id"
            ),
            {"id": partner, "body": json.dumps(PLACE)},
        )
    assert order
    prices = api.post(f"{base}/price-lists", 201, owner, name="Usual", prices=PRICES)
    later = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    path = f"{base}/price-lists/{prices['id']}/versions"
    version = api.post(path, 201, owner, prices=PRICES, valid_from=later)["versions"][0]
    hook = api.post(
        f"{base}/webhooks", 201, owner, url="https://one.example/hook", events=["alarm.raised"]
    )["id"]
    api.post(f"{base}/webhooks/{hook}/test", 202, owner)
    [delivery] = api.call("GET", f"{base}/webhooks/{hook}/deliveries", token=owner)[1]
    assert command
    assert session
    assert bulk
    assert campaign
    assert alarm
    return {
        "session_id": session,
        "invoice_id": invoice,
        "statement_id": statement,
        "price_list_id": prices["id"],
        "version_id": version["id"],
        "alarm_id": alarm,
        "bulk_id": bulk,
        "campaign_id": campaign,
        "maintenance_id": maintenance,
        "partner_id": partner,
        "order_id": order,
        "command_id": command,
        "reservation_id": command,
        "card_id": api.post(f"{base}/cards", 201, owner, number="04A1", label="Van 1")["id"],
        "vehicle_id": api.post(f"{base}/vehicles", 201, owner, name="Van 1")["id"],
        "user_id": members(api, owner, base)[member]["user_id"],
        "invitation_id": pending["id"],
        "key_id": api.post(f"{base}/api-keys", 201, owner, name="Import", role="viewer", days=1)[
            "id"
        ],
        "webhook_id": hook,
        "conversation_id": hook,
        "domain_id": api.post(f"{base}/sso/domains", 201, owner, domain="one.example")["id"],
        "delivery_id": delivery["id"],
        "role_id": api.post(f"{base}/roles", 201, owner, name="Night shift", permissions=[])[
            "own_role"
        ]["id"],
        "site_id": site,
        "circuit_id": api.post(f"{base}/sites/{site}/circuits", 201, owner, name="Main", amps=63)[
            "id"
        ],
        "station_id": station["id"],
        "checklist_id": checklist,
        "ticket_id": ticket["id"],
        "copy_id": ticket["checklists"][0]["id"],
        "step_id": ticket["checklists"][0]["steps"][0]["id"],
        "photo_id": photo,
        "part_id": part,
        "place_id": place,
        "movement_id": str(uuid4()),
        "use_id": use,
    }


def routes(api: Api, organisation: str, ids: dict[str, str]) -> list[tuple[str, str, str]]:
    """Every route of an organisation, as (operation, method, address). Deleting comes last."""
    found = [
        (
            operation["operationId"],
            method.upper(),
            path.format(organisation_id=organisation, **ids)
            + QUERIES.get(operation["operationId"], ""),
        )
        for path, methods in api.contract()["paths"].items()
        if "{organisation_id}" in path
        for method, operation in methods.items()
    ]
    return sorted(found, key=lambda route: route[1] == "DELETE")


def test_everyone_can_do_what_their_role_allows(
    api: Api, owner: Engine, mira: str, base: str
) -> None:
    people = {
        role: join(api, mira, base, f"{role}@example.com", role)
        for role in ("viewer", "technician", "operator")
    }
    ids = things(api, owner, mira, base, MIRA)
    before = members(api, mira, base)
    for role, token in people.items():
        for name, method, url in routes(api, base.split("/")[-1], ids):
            if name in WITH_THE_ASSISTANT:
                status, _ = api.call(method, url, body_for(name, ids), token)
                assert status == WITH_THE_ASSISTANT[name], name
                continue
            known = MEMBERS_MAY | WORKERS_MAY | OPERATORS_MAY | OWNERS_MAY | METERS_MAY
            assert name in known, f"say who may use {name}"
            status = api.call(method, url, body_for(name, ids), token)[0]
            if name in METERS_MAY:
                assert status == 401, name
            elif name in MEMBERS_MAY and (role != "technician" or name in TECHNICIANS_SEE):
                assert status == 200, name
            elif (name in WORKERS_MAY and role != "viewer") or (
                name in OPERATORS_MAY and role == "operator"
            ):
                assert status in {200, 201, 202, 204, 409}, name
            else:
                assert status == 403, name
    assert members(api, mira, base) == before


def test_outsiders_reach_nothing_of_an_organisation(
    api: Api, owner: Engine, mira: str, base: str
) -> None:
    join(api, mira, base, JONAS, "operator")
    ids = things(api, owner, mira, base, JONAS)
    outsider = api.account("outsider@example.com")
    own = api.organisation(outsider, "Outsider")

    checked = 0
    for name, method, url in routes(api, base.split("/")[-1], ids):
        no = 401 if name in METERS_MAY else 404
        assert api.call(method, url, body_for(name, ids), outsider)[0] == no, name
        checked += 1
    assert checked >= len(MEMBERS_MAY | WORKERS_MAY | OPERATORS_MAY | OWNERS_MAY)
    # Their own organisation in the address, with something of the other one.
    for name, method, url in routes(api, own, ids):
        if any(thing in url for thing in ids.values()):
            no = 401 if name in METERS_MAY else 404
            assert api.call(method, url, body_for(name, ids), outsider)[0] == no, name
    unknown = api.call("GET", f"/organisations/{uuid4()}", token=outsider)
    assert unknown == api.call("GET", base, token=outsider)


def test_the_audit_log_says_who_did_what(api: Api, mira: str, base: str) -> None:
    jonas = join(api, mira, base, JONAS, "viewer")
    api.call("PATCH", base, {"name": "Südwind Laden"}, mira)
    jonas_id = members(api, mira, base)[JONAS]["user_id"]
    api.call("PATCH", f"{base}/members/{jonas_id}", {"role": "operator"}, mira)
    api.call("DELETE", f"{base}/members/{jonas_id}", token=jonas)

    log = api.call("GET", f"{base}/audit-log", token=mira)[1]
    assert [(entry["action"], entry["details"]) for entry in log] == [
        ("member.left", {"email": JONAS}),
        ("member.role_changed", {"email": JONAS, "before": "viewer", "after": "operator"}),
        ("organisation.renamed", {"before": "Nordlicht Laden", "after": "Südwind Laden"}),
        ("member.joined", {"email": JONAS, "role": "viewer"}),
        ("member.invited", {"email": JONAS, "role": "viewer"}),
        ("organisation.created", {"name": "Nordlicht Laden"}),
    ]
    assert {entry["actor"] for entry in log} == {"Mira"}
    page = api.call("GET", f"{base}/audit-log?limit=2&before={log[1]['id']}", token=mira)[1]
    assert page == log[2:4]


def test_invitations_are_limited(api: Api, mira: str, base: str) -> None:
    for _ in range(5):
        api.post(f"{base}/invitations", 202, mira, email=JONAS, role="viewer")
    api.post(f"{base}/invitations", 429, mira, email=JONAS, role="viewer")
    # The test client is one person: 50 invitations a day.
    for n in range(44):
        api.post(f"{base}/invitations", 202, mira, email=f"{n}@example.com", role="viewer")
    api.post(f"{base}/invitations", 429, mira, email="last@example.com", role="viewer")
