/** The side of the network that has stations: one, with one price. */

import com.izivia.ocpi.toolkit.common.TransportClientBuilder
import com.izivia.ocpi.toolkit.common.toSearchResult
import com.izivia.ocpi.toolkit.modules.cdr.CdrsCpoClient
import com.izivia.ocpi.toolkit.modules.cdr.CdrsCpoInterface
import com.izivia.ocpi.toolkit.modules.cdr.domain.AuthMethod
import com.izivia.ocpi.toolkit.modules.cdr.domain.Cdr
import com.izivia.ocpi.toolkit.modules.cdr.domain.CdrDimension
import com.izivia.ocpi.toolkit.modules.cdr.domain.CdrDimensionType
import com.izivia.ocpi.toolkit.modules.cdr.domain.CdrLocation
import com.izivia.ocpi.toolkit.modules.cdr.domain.CdrToken
import com.izivia.ocpi.toolkit.modules.cdr.domain.ChargingPeriod
import com.izivia.ocpi.toolkit.modules.commands.CommandCpoClient
import com.izivia.ocpi.toolkit.modules.commands.CommandCpoInterface
import com.izivia.ocpi.toolkit.modules.commands.domain.CancelReservation
import com.izivia.ocpi.toolkit.modules.commands.domain.CommandResponse
import com.izivia.ocpi.toolkit.modules.commands.domain.CommandResponseType
import com.izivia.ocpi.toolkit.modules.commands.domain.CommandResult
import com.izivia.ocpi.toolkit.modules.commands.domain.CommandResultType
import com.izivia.ocpi.toolkit.modules.commands.domain.ReserveNow
import com.izivia.ocpi.toolkit.modules.commands.domain.StartSession
import com.izivia.ocpi.toolkit.modules.commands.domain.StopSession
import com.izivia.ocpi.toolkit.modules.commands.domain.UnlockConnector
import com.izivia.ocpi.toolkit.modules.locations.LocationsCpoInterface
import com.izivia.ocpi.toolkit.modules.locations.domain.Connector
import com.izivia.ocpi.toolkit.modules.locations.domain.ConnectorFormat
import com.izivia.ocpi.toolkit.modules.locations.domain.ConnectorType
import com.izivia.ocpi.toolkit.modules.locations.domain.Evse
import com.izivia.ocpi.toolkit.modules.locations.domain.GeoLocation
import com.izivia.ocpi.toolkit.modules.locations.domain.Location
import com.izivia.ocpi.toolkit.modules.locations.domain.PowerType
import com.izivia.ocpi.toolkit.modules.locations.domain.Status
import com.izivia.ocpi.toolkit.modules.sessions.SessionsCpoClient
import com.izivia.ocpi.toolkit.modules.sessions.domain.Session
import com.izivia.ocpi.toolkit.modules.sessions.domain.SessionStatusType
import com.izivia.ocpi.toolkit.modules.tariff.TariffCpoInterface
import com.izivia.ocpi.toolkit.modules.tariff.domain.PriceComponent
import com.izivia.ocpi.toolkit.modules.tariff.domain.Tariff
import com.izivia.ocpi.toolkit.modules.tariff.domain.TariffDimensionType
import com.izivia.ocpi.toolkit.modules.tariff.domain.TariffElement
import com.izivia.ocpi.toolkit.modules.tokens.domain.Token
import com.izivia.ocpi.toolkit.modules.tokens.domain.TokenPartial
import com.izivia.ocpi.toolkit.modules.tokens.domain.TokenType
import com.izivia.ocpi.toolkit.modules.tokens.repositories.TokensCpoRepository
import com.izivia.ocpi.toolkit.modules.types.Price
import java.time.Instant
import java.time.temporal.ChronoUnit
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

fun now(): Instant = Instant.now().truncatedTo(ChronoUnit.SECONDS)

class Stations(
    private val country: String,
    private val party: String,
    private val clients: TransportClientBuilder,
) : CommandCpoInterface {
    private val since = now()
    private val scope = CoroutineScope(Dispatchers.IO)
    private var going: Session? = null

    private val tariff = Tariff(
        id = "USUAL",
        partyId = party,
        countryCode = country,
        currency = "EUR",
        elements = listOf(
            TariffElement(
                listOf(PriceComponent(TariffDimensionType.ENERGY, "0.50".toBigDecimal(), "19".toBigDecimal(), 1)),
            ),
        ),
        lastUpdated = since,
    )

    private val connector = Connector(
        id = "1",
        standard = ConnectorType.IEC_62196_T2,
        format = ConnectorFormat.SOCKET,
        powerType = PowerType.AC_3_PHASE,
        maxVoltage = 230,
        maxAmperage = 32,
        maxElectricPower = 22_000,
        tariffIds = listOf(tariff.id),
        lastUpdated = since,
    )

    private val evse = Evse(
        uid = "QUAY-1",
        evseId = "$country*$party*E1",
        status = Status.AVAILABLE,
        connectors = listOf(connector),
        lastUpdated = since,
    )

    private val location = Location(
        countryCode = country,
        partyId = party,
        id = "HARBOUR",
        publish = true,
        name = "Old harbour",
        address = "Am Alten Hafen 1",
        city = "Bremerhaven",
        postalCode = "27568",
        country = "DEU",
        coordinates = GeoLocation("53.5410", "8.5790"),
        evses = listOf(evse),
        timeZone = "Europe/Berlin",
        lastUpdated = since,
    )

    val locations = object : LocationsCpoInterface {
        override suspend fun getLocations(dateFrom: Instant?, dateTo: Instant?, offset: Int, limit: Int?) =
            listOf(location).drop(offset).toSearchResult(1, limit ?: 50, offset)

        override suspend fun getLocation(locationId: String) = location.takeIf { it.id == locationId }
        override suspend fun getEvse(locationId: String, evseUid: String) = evse.takeIf { it.uid == evseUid }
        override suspend fun getConnector(locationId: String, evseUid: String, connectorId: String) =
            connector.takeIf { it.id == connectorId }
    }

    val tariffs = object : TariffCpoInterface {
        override suspend fun getTariffs(dateFrom: Instant?, dateTo: Instant?, offset: Int, limit: Int?) =
            listOf(tariff).drop(offset).toSearchResult(1, limit ?: 50, offset)
    }

    /** Everything is pushed. */
    val bills = object : CdrsCpoInterface {
        override suspend fun getCdrs(dateFrom: Instant?, dateTo: Instant?, offset: Int, limit: Int?) =
            emptyList<Cdr>().toSearchResult(0, limit ?: 50, offset)
    }

    override suspend fun postStartSession(partnerId: String, startSession: StartSession): CommandResponse {
        if (startSession.locationId != location.id || startSession.evseUid != evse.uid || going != null) {
            return CommandResponse(CommandResponseType.REJECTED, 30, null)
        }
        val token = startSession.token
        val session = Session(
            countryCode = country,
            partyId = party,
            id = UUID.randomUUID().toString(),
            startDateTime = now(),
            kwh = "0".toBigDecimal(),
            cdrToken = CdrToken(token.countryCode, token.partyId, token.uid, token.type, token.contractId),
            authMethod = AuthMethod.COMMAND,
            authorizationReference = startSession.authorizationReference,
            locationId = location.id,
            evseUid = evse.uid,
            connectorId = connector.id,
            currency = tariff.currency,
            status = SessionStatusType.ACTIVE,
            lastUpdated = now(),
        )
        going = session
        afterwards(startSession.responseUrl) { tell(session) }
        return CommandResponse(CommandResponseType.ACCEPTED, 30, null)
    }

    override suspend fun postStopSession(partnerId: String, stopSession: StopSession): CommandResponse {
        val session = going?.takeIf { it.id == stopSession.sessionId }
            ?: return CommandResponse(CommandResponseType.UNKNOWN_SESSION, 30, null)
        going = null
        afterwards(stopSession.responseUrl) { finish(session) }
        return CommandResponse(CommandResponseType.ACCEPTED, 30, null)
    }

    /** The station does it a moment after the command was taken. */
    private fun afterwards(responseUrl: String, what: suspend () -> Unit) = scope.launch {
        delay(300)
        CommandCpoClient(clients)
            .postCommandCallback(CommandResult(CommandResultType.ACCEPTED, null), Partner.ID, responseUrl)
        what()
    }

    private suspend fun tell(session: Session) {
        SessionsCpoClient(clients, Partner.ID).putSession(country, party, session.id, session)
    }

    /** With 10 kWh, whatever the time says. */
    private suspend fun finish(session: Session) {
        val end = maxOf(now(), session.startDateTime.plusSeconds(1))
        val cost = Price("5.00".toBigDecimal(), "5.95".toBigDecimal())
        val kwh = "10".toBigDecimal()
        val periods = listOf(
            ChargingPeriod(session.startDateTime, listOf(CdrDimension(CdrDimensionType.ENERGY, kwh)), tariff.id),
        )
        tell(
            session.copy(
                endDateTime = end,
                kwh = kwh,
                chargingPeriods = periods,
                totalCost = cost,
                status = SessionStatusType.COMPLETED,
                lastUpdated = end,
            ),
        )
        val bill = Cdr(
            id = "BILL-${session.id.take(8)}",
            countryCode = country,
            partyId = party,
            startDateTime = session.startDateTime,
            endDateTime = end,
            sessionId = session.id,
            cdrToken = session.cdrToken,
            authMethod = session.authMethod,
            authorizationReference = session.authorizationReference,
            cdrLocation = CdrLocation(
                id = location.id,
                name = location.name,
                address = location.address,
                city = location.city,
                postalCode = location.postalCode,
                country = location.country,
                coordinates = location.coordinates,
                evseUid = evse.uid,
                evseId = evse.evseId!!,
                connectorId = connector.id,
                connectorStandard = connector.standard,
                connectorFormat = connector.format,
                connectorPowerType = connector.powerType,
            ),
            currency = tariff.currency,
            tariffs = listOf(tariff),
            chargingPeriods = periods,
            totalCost = cost,
            totalEnergy = kwh,
            totalTime = "0.01".toBigDecimal(),
            lastUpdated = end,
        )
        checkNotNull(CdrsCpoClient(clients, Partner.ID).postCdr(bill)) { "it didn't say where the bill is" }
    }

    override suspend fun postReserveNow(partnerId: String, reserveNow: ReserveNow) = notSupported
    override suspend fun postCancelReservation(partnerId: String, cancelReservation: CancelReservation) = notSupported
    override suspend fun postUnlockConnector(partnerId: String, unlockConnector: UnlockConnector) = notSupported

    private val notSupported = CommandResponse(CommandResponseType.NOT_SUPPORTED, 30, null)
}

/** The cards of the partner's drivers. */
class TheirCards : TokensCpoRepository {
    val all = ConcurrentHashMap<String, Token>()

    override suspend fun getToken(countryCode: String, partyId: String, tokenUid: String, type: TokenType?) =
        all[tokenUid]

    override suspend fun putToken(
        countryCode: String,
        partyId: String,
        tokenUid: String,
        type: TokenType?,
        token: Token,
    ) = token.also { all[tokenUid] = it }

    override suspend fun patchToken(
        countryCode: String,
        partyId: String,
        tokenUid: String,
        type: TokenType?,
        token: TokenPartial,
    ) = TODO()
}
