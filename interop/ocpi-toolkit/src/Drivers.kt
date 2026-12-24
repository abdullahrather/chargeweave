/** The side of the network that has drivers: what a partner tells it of stations and charging. */

import com.izivia.ocpi.toolkit.common.OcpiClientUnknownTokenException
import com.izivia.ocpi.toolkit.common.SearchResult
import com.izivia.ocpi.toolkit.common.toSearchResult
import com.izivia.ocpi.toolkit.modules.cdr.CdrsEmspInterface
import com.izivia.ocpi.toolkit.modules.cdr.domain.Cdr
import com.izivia.ocpi.toolkit.modules.commands.CommandEmspInterface
import com.izivia.ocpi.toolkit.modules.commands.domain.CommandResult
import com.izivia.ocpi.toolkit.modules.locations.domain.Connector
import com.izivia.ocpi.toolkit.modules.locations.domain.ConnectorPartial
import com.izivia.ocpi.toolkit.modules.locations.domain.Evse
import com.izivia.ocpi.toolkit.modules.locations.domain.EvsePartial
import com.izivia.ocpi.toolkit.modules.locations.domain.Location
import com.izivia.ocpi.toolkit.modules.locations.domain.LocationPartial
import com.izivia.ocpi.toolkit.modules.locations.repositories.LocationsEmspRepository
import com.izivia.ocpi.toolkit.modules.sessions.domain.Session
import com.izivia.ocpi.toolkit.modules.sessions.domain.SessionPartial
import com.izivia.ocpi.toolkit.modules.sessions.repositories.SessionsEmspRepository
import com.izivia.ocpi.toolkit.modules.tariff.domain.Tariff
import com.izivia.ocpi.toolkit.modules.tariff.repositories.TariffEmspRepository
import com.izivia.ocpi.toolkit.modules.tokens.TokensEmspInterface
import com.izivia.ocpi.toolkit.modules.tokens.domain.AllowedType
import com.izivia.ocpi.toolkit.modules.tokens.domain.AuthorizationInfo
import com.izivia.ocpi.toolkit.modules.tokens.domain.LocationReferences
import com.izivia.ocpi.toolkit.modules.tokens.domain.Token
import com.izivia.ocpi.toolkit.modules.tokens.domain.TokenType
import java.time.Instant
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.CopyOnWriteArrayList

class Locations : LocationsEmspRepository {
    val all = ConcurrentHashMap<String, Location>()

    override suspend fun getLocation(countryCode: String, partyId: String, locationId: String) = all[locationId]

    override suspend fun getEvse(countryCode: String, partyId: String, locationId: String, evseUid: String) =
        all[locationId]?.evses?.find { it.uid == evseUid }

    override suspend fun getConnector(
        countryCode: String,
        partyId: String,
        locationId: String,
        evseUid: String,
        connectorId: String,
    ) = getEvse(countryCode, partyId, locationId, evseUid)?.connectors?.find { it.id == connectorId }

    override suspend fun putLocation(countryCode: String, partyId: String, locationId: String, location: Location) =
        location.also { all[locationId] = it }

    override suspend fun putEvse(
        countryCode: String,
        partyId: String,
        locationId: String,
        evseUid: String,
        evse: Evse,
    ) = evse.also {
        all.computeIfPresent(locationId) { _, location ->
            location.copy(evses = location.evses.orEmpty().filter { it.uid != evseUid } + evse)
        } ?: error("a charging point of a location that nobody has told us of")
    }

    // Chargeweave sends whole objects.
    override suspend fun putConnector(
        countryCode: String,
        partyId: String,
        locationId: String,
        evseUid: String,
        connectorId: String,
        connector: Connector,
    ) = TODO()

    override suspend fun patchLocation(
        countryCode: String,
        partyId: String,
        locationId: String,
        location: LocationPartial,
    ) = TODO()

    override suspend fun patchEvse(
        countryCode: String,
        partyId: String,
        locationId: String,
        evseUid: String,
        evse: EvsePartial,
    ) = TODO()

    override suspend fun patchConnector(
        countryCode: String,
        partyId: String,
        locationId: String,
        evseUid: String,
        connectorId: String,
        connector: ConnectorPartial,
    ) = TODO()
}

class Tariffs : TariffEmspRepository {
    val all = ConcurrentHashMap<String, Tariff>()

    override suspend fun getTariff(countryCode: String, partyId: String, tariffId: String) = all[tariffId]
    override suspend fun putTariff(countryCode: String, partyId: String, tariffId: String, tariff: Tariff) =
        tariff.also { all[tariffId] = it }

    override suspend fun deleteTariff(countryCode: String, partyId: String, tariffId: String) = all.remove(tariffId)
}

class Sessions : SessionsEmspRepository {
    val all = ConcurrentHashMap<String, Session>()

    override suspend fun getSession(countryCode: String, partyId: String, sessionId: String) = all[sessionId]
    override suspend fun putSession(countryCode: String, partyId: String, sessionId: String, session: Session) =
        session.also { all[sessionId] = it }

    override suspend fun patchSession(
        countryCode: String,
        partyId: String,
        sessionId: String,
        session: SessionPartial,
    ) = TODO()
}

class Bills(private val url: String) : CdrsEmspInterface<String> {
    val all = ConcurrentHashMap<String, Cdr>()

    override suspend fun getCdr(param: String) = all[param]
    override suspend fun postCdr(cdr: Cdr) = "$url/2.2.1/cdrs/${cdr.id}".also { all[cdr.id] = cdr }
}

/** The network has one driver, and wants to be asked each time. */
class Cards(private val token: Token) : TokensEmspInterface {
    val asked = CopyOnWriteArrayList<String>()

    override suspend fun getTokens(
        dateFrom: Instant?,
        dateTo: Instant?,
        offset: Int,
        limit: Int?,
    ): SearchResult<Token> = listOf(token).drop(offset).toSearchResult(1, limit ?: 50, offset)

    override suspend fun postToken(
        tokenUid: String,
        type: TokenType?,
        locationReferences: LocationReferences?,
    ): AuthorizationInfo {
        asked += tokenUid
        if (tokenUid != token.uid) throw OcpiClientUnknownTokenException()
        return AuthorizationInfo(AllowedType.ALLOWED, token, locationReferences, authorizationReference = "ASKED-1")
    }
}

/** What became of our commands. */
class Results : CommandEmspInterface {
    val all = ConcurrentHashMap<String, CommandResult>()

    override suspend fun postCallbackStartSession(callbackReference: String, result: CommandResult) {
        all[callbackReference] = result
    }

    override suspend fun postCallbackStopSession(callbackReference: String, result: CommandResult) {
        all[callbackReference] = result
    }

    override suspend fun postCallbackReserveNow(callbackReference: String, result: CommandResult) = TODO()
    override suspend fun postCallbackCancelReservation(callbackReference: String, result: CommandResult) = TODO()
    override suspend fun postCallbackUnlockConnector(callbackReference: String, result: CommandResult) = TODO()
}
