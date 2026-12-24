/**
 * A roaming network that has drivers and stations. OCPI is spoken by IZIVIA's toolkit, which also
 * checks everything that comes in. Under /test, the test says what should happen and asks what did.
 */

import com.fasterxml.jackson.databind.ObjectMapper
import com.izivia.ocpi.toolkit.common.checkToken
import com.izivia.ocpi.toolkit.common.parseAuthorizationHeader
import com.izivia.ocpi.toolkit.modules.cdr.CdrsCpoServer
import com.izivia.ocpi.toolkit.modules.cdr.CdrsEmspClient
import com.izivia.ocpi.toolkit.modules.cdr.CdrsEmspServer
import com.izivia.ocpi.toolkit.modules.cdr.services.CdrsEmspValidator
import com.izivia.ocpi.toolkit.modules.commands.CommandCpoServer
import com.izivia.ocpi.toolkit.modules.commands.CommandEmspClient
import com.izivia.ocpi.toolkit.modules.commands.CommandEmspServer
import com.izivia.ocpi.toolkit.modules.credentials.CredentialsServer
import com.izivia.ocpi.toolkit.modules.credentials.domain.CredentialRole
import com.izivia.ocpi.toolkit.modules.credentials.domain.Role
import com.izivia.ocpi.toolkit.modules.credentials.repositories.CredentialsRoleRepository
import com.izivia.ocpi.toolkit.modules.credentials.services.CredentialsClientService
import com.izivia.ocpi.toolkit.modules.credentials.services.CredentialsServerService
import com.izivia.ocpi.toolkit.modules.credentials.services.PartnerProvider
import com.izivia.ocpi.toolkit.modules.credentials.services.RequiredEndpoints
import com.izivia.ocpi.toolkit.modules.locations.LocationsCpoServer
import com.izivia.ocpi.toolkit.modules.locations.LocationsEmspClient
import com.izivia.ocpi.toolkit.modules.locations.LocationsEmspServer
import com.izivia.ocpi.toolkit.modules.locations.domain.BusinessDetails
import com.izivia.ocpi.toolkit.modules.locations.services.LocationsEmspService
import com.izivia.ocpi.toolkit.modules.locations.services.LocationsEmspValidator
import com.izivia.ocpi.toolkit.modules.sessions.SessionsEmspClient
import com.izivia.ocpi.toolkit.modules.sessions.SessionsEmspServer
import com.izivia.ocpi.toolkit.modules.sessions.services.SessionsEmspService
import com.izivia.ocpi.toolkit.modules.sessions.services.SessionsEmspValidator
import com.izivia.ocpi.toolkit.modules.tariff.TariffCpoServer
import com.izivia.ocpi.toolkit.modules.tariff.TariffEmspClient
import com.izivia.ocpi.toolkit.modules.tariff.TariffEmspServer
import com.izivia.ocpi.toolkit.modules.tariff.services.TariffEmspService
import com.izivia.ocpi.toolkit.modules.tariff.services.TariffEmspValidator
import com.izivia.ocpi.toolkit.modules.tokens.TokensCpoClient
import com.izivia.ocpi.toolkit.modules.tokens.TokensCpoServer
import com.izivia.ocpi.toolkit.modules.tokens.TokensEmspServer
import com.izivia.ocpi.toolkit.modules.tokens.domain.Token
import com.izivia.ocpi.toolkit.modules.tokens.domain.TokenType
import com.izivia.ocpi.toolkit.modules.tokens.domain.WhitelistType
import com.izivia.ocpi.toolkit.modules.tokens.services.TokensCpoService
import com.izivia.ocpi.toolkit.modules.tokens.services.TokensCpoValidator
import com.izivia.ocpi.toolkit.modules.tokens.services.TokensEmspValidator
import com.izivia.ocpi.toolkit.modules.versions.VersionsServer
import com.izivia.ocpi.toolkit.modules.versions.domain.ModuleID
import com.izivia.ocpi.toolkit.modules.versions.repositories.InMemoryVersionsRepository
import com.izivia.ocpi.toolkit.modules.versions.services.VersionsService
import com.izivia.ocpi.toolkit.serialization.mapper
import com.izivia.ocpi.toolkit.serialization.serializeObject
import com.izivia.ocpi.toolkit.transport.context.RequestMessageRoutingHeaders
import java.time.Instant
import java.util.UUID
import java.util.concurrent.CopyOnWriteArrayList
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withContext

fun main() = runBlocking {
    // Where Chargeweave reaches this program.
    val url = System.getenv("URL")
    val country = System.getenv("COUNTRY")
    val party = System.getenv("PARTY")

    val partner = Partner()
    val clients = Clients(PartnerProvider(partner))
    val versions = InMemoryVersionsRepository()
    val refused = CopyOnWriteArrayList<String>()
    val json = ObjectMapper()

    val server = Server(url, 8500, partner::checkToken) { request, response ->
        val status = response.body?.let { json.readTree(it).path("status_code").asInt() }
        if (response.status.code >= 400 || status != 1000) {
            refused += "${request.method} ${request.path} ${request.body}: ${response.status.code} ${response.body}"
        }
    }

    val roles = object : CredentialsRoleRepository {
        override suspend fun getCredentialsRoles(partnerId: String) = listOf(Role.EMSP, Role.CPO).map {
            CredentialRole(it, BusinessDetails("Westwind Laden", null, null), party, country)
        }
    }
    val needed = RequiredEndpoints(
        receiver = listOf(
            ModuleID.commands, ModuleID.tokens, ModuleID.locations, ModuleID.tariffs, ModuleID.sessions, ModuleID.cdrs,
        ),
        sender = listOf(
            ModuleID.locations, ModuleID.tariffs, ModuleID.sessions, ModuleID.cdrs, ModuleID.tokens,
        ),
    )
    val card = Token(
        countryCode = country,
        partyId = party,
        uid = "04D1E2F3",
        type = TokenType.RFID,
        contractId = "$country-$party-C00000001",
        issuer = "Westwind Laden",
        valid = true,
        whitelist = WhitelistType.NEVER,
        lastUpdated = now(),
    )

    val locations = Locations()
    val tariffs = Tariffs()
    val sessions = Sessions()
    val bills = Bills(url)
    val cards = Cards(card)
    val results = Results()
    val stations = Stations(country, party, clients)
    val theirCards = TheirCards()

    VersionsServer(VersionsService(versions, { url })).registerOn(server)
    CredentialsServer(
        CredentialsServerService(partner, roles, clients, { "$url/versions" }, needed),
        versionsRepository = versions,
    ).registerOn(server)
    // Drivers. Both sides of a module would have the same address otherwise.
    LocationsEmspServer(LocationsEmspValidator(LocationsEmspService(locations)), versionsRepository = versions)
        .registerOn(server)
    TariffEmspServer(TariffEmspValidator(TariffEmspService(tariffs)), versionsRepository = versions)
        .registerOn(server)
    SessionsEmspServer(SessionsEmspValidator(SessionsEmspService(sessions)), versionsRepository = versions)
        .registerOn(server)
    CdrsEmspServer(CdrsEmspValidator(bills), versionsRepository = versions).registerOn(server)
    TokensEmspServer(TokensEmspValidator(cards), versionsRepository = versions).registerOn(server)
    CommandEmspServer(results, versionsRepository = versions, basePathOverride = "/2.2.1/results").registerOn(server)
    // Stations.
    LocationsCpoServer(stations.locations, versionsRepository = versions, basePathOverride = "/2.2.1/own/locations")
        .registerOn(server)
    TariffCpoServer(stations.tariffs, versionsRepository = versions, basePathOverride = "/2.2.1/own/tariffs")
        .registerOn(server)
    CdrsCpoServer(stations.bills, versionsRepository = versions, basePathOverride = "/2.2.1/own/cdrs")
        .registerOn(server)
    TokensCpoServer(
        TokensCpoValidator(TokensCpoService(theirCards)),
        versionsRepository = versions,
        basePathOverride = "/2.2.1/their/tokens",
    ).registerOn(server)
    CommandCpoServer(
        { request -> partner.getPartnerIdByCredentialsServerToken(request.parseAuthorizationHeader())!! },
        stations,
        versionsRepository = versions,
    ).registerOn(server)

    /** Says from whom to whom a message is, as a network with several parties behind it would need. */
    suspend fun <T> toPartner(ask: suspend () -> T): T {
        val them = partner.roles.first()
        return withContext(RequestMessageRoutingHeaders(them.partyId, them.countryCode, party, country)) { ask() }
    }

    server.forTheTest("/test/invite") {
        partner.tokenA = UUID.randomUUID().toString()
        mapper.serializeObject(mapOf("url" to "$url/versions", "token" to partner.tokenA))
    }
    server.forTheTest("/test/register") { body ->
        val invitation = json.readTree(body)
        partner.url = invitation["url"].asText()
        partner.tokenA = invitation["token"].asText()
        CredentialsClientService("$url/versions", partner, versions, roles, Partner.ID, clients, needed).register()
        "{}"
    }
    server.forTheTest("/test/end") {
        CredentialsClientService("$url/versions", partner, versions, roles, Partner.ID, clients, needed).delete()
        "{}"
    }
    server.forTheTest("/test/told") {
        mapper.serializeObject(
            mapOf(
                "locations" to locations.all.values,
                "tariffs" to tariffs.all.values,
                "sessions" to sessions.all.values,
                "bills" to bills.all.values,
                "cards" to theirCards.all.values,
                "asked" to cards.asked,
                "results" to results.all,
                "refused" to refused,
            ),
        )
    }
    // Two at a time, so that there are pages where there are more.
    server.forTheTest("/test/read") {
        val long = Instant.EPOCH
        toPartner {
            val told = mapOf(
                "locations" to LocationsEmspClient(clients, Partner.ID).run {
                    generateSequence(getLocations(null, null, 0, 2)) { runBlocking { getLocationsNextPage(it) } }
                },
                "tariffs" to TariffEmspClient(clients, Partner.ID).run {
                    generateSequence(getTariffs(null, null, 0, 2)) { runBlocking { getTariffsNextPage(it) } }
                },
                "sessions" to SessionsEmspClient(clients, Partner.ID).run {
                    generateSequence(getSessions(long, null, 0, 2)) { runBlocking { getSessionsNextPage(it) } }
                },
                "bills" to CdrsEmspClient(clients, Partner.ID).run {
                    generateSequence(getCdrs(null, null, 0, 2)) { runBlocking { getCdrsNextPage(it) } }
                },
                "cards" to TokensCpoClient(clients, Partner.ID).run {
                    generateSequence(getTokens(null, null, 0, 2)) { runBlocking { getTokensNextPage(it) } }
                },
            )
            mapper.serializeObject(told.mapValues { (_, pages) -> pages.flatMap { it.list }.toList() })
        }
    }
    server.forTheTest("/test/authorize") { uid ->
        toPartner { mapper.serializeObject(TokensCpoClient(clients, Partner.ID).postToken(uid, null, null)) }
    }
    server.forTheTest("/test/start") { body ->
        val at = json.readTree(body)
        toPartner {
            mapper.serializeObject(
                CommandEmspClient(clients, Partner.ID, "$url/2.2.1/results").postStartSession(
                    card,
                    at["location"].asText(),
                    at["evse"].asText(),
                    at["connector"].asText(),
                    "START-1",
                ),
            )
        }
    }
    server.forTheTest("/test/stop") { session ->
        toPartner {
            mapper.serializeObject(
                CommandEmspClient(clients, Partner.ID, "$url/2.2.1/results").postStopSession(session, "STOP-1"),
            )
        }
    }
    server.start()
    println("ready")
}
