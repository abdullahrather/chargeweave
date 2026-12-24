/** What the toolkit leaves to its users: HTTP, here with nothing but Java. */

import com.izivia.ocpi.toolkit.common.OcpiException
import com.izivia.ocpi.toolkit.common.TransportClientBuilder
import com.izivia.ocpi.toolkit.common.messageRoutingHeaders
import com.izivia.ocpi.toolkit.common.toHttpResponse
import com.izivia.ocpi.toolkit.modules.credentials.services.PartnerProvider
import com.izivia.ocpi.toolkit.modules.versions.domain.InterfaceRole
import com.izivia.ocpi.toolkit.modules.versions.domain.ModuleID
import com.izivia.ocpi.toolkit.transport.AbstractTransportClient
import com.izivia.ocpi.toolkit.transport.AbstractTransportClientBuilder
import com.izivia.ocpi.toolkit.transport.TransportClient
import com.izivia.ocpi.toolkit.transport.TransportServer
import com.izivia.ocpi.toolkit.transport.context.HttpStatusOverride
import com.izivia.ocpi.toolkit.transport.context.ResponseMessageRoutingHeaders
import com.izivia.ocpi.toolkit.transport.domain.FixedPathSegment
import com.izivia.ocpi.toolkit.transport.domain.HttpException
import com.izivia.ocpi.toolkit.transport.domain.HttpMethod
import com.izivia.ocpi.toolkit.transport.domain.HttpRequest
import com.izivia.ocpi.toolkit.transport.domain.HttpResponse
import com.izivia.ocpi.toolkit.transport.domain.HttpStatus
import com.izivia.ocpi.toolkit.transport.domain.PathSegment
import com.izivia.ocpi.toolkit.transport.domain.VariablePathSegment
import com.izivia.ocpi.toolkit.transport.domain.parseHttpStatus
import com.sun.net.httpserver.HttpExchange
import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import java.net.URI
import java.net.URLDecoder
import java.net.URLEncoder
import java.net.http.HttpClient
import java.time.Instant
import java.util.concurrent.Executors
import kotlinx.coroutines.runBlocking

private fun decoded(text: String) = URLDecoder.decode(text, Charsets.UTF_8)

private fun encoded(text: String) = URLEncoder.encode(text, Charsets.UTF_8)

class Server(
    private val url: String,
    port: Int,
    /** Throws if the request doesn't show a token that is good for it. */
    private val check: suspend (HttpRequest) -> Unit,
    /** Is told of each answer. */
    private val answered: (HttpRequest, HttpResponse) -> Unit,
) : TransportServer {
    private class Path(
        val method: HttpMethod,
        val segments: List<PathSegment>,
        val callback: suspend (HttpRequest) -> HttpResponse,
    ) {
        val template = "/" + segments.joinToString("/") { if (it is VariablePathSegment) "{${it.path}}" else it.path }

        fun fits(asked: List<String>) = asked.size == segments.size &&
            segments.zip(asked).all { (segment, part) -> segment is VariablePathSegment || segment.path == part }
    }

    private val paths = mutableListOf<Path>()
    private val server = HttpServer.create(InetSocketAddress(port), 0)

    override suspend fun handle(
        method: HttpMethod,
        path: List<PathSegment>,
        queryParams: List<String>,
        filters: List<(HttpRequest) -> Unit>,
        callback: suspend (HttpRequest) -> HttpResponse,
    ) {
        // One of the toolkit's segments may be several, or none.
        val segments = path.flatMap { segment ->
            if (segment is FixedPathSegment) {
                segment.path.split("/").filter(String::isNotEmpty).map(::FixedPathSegment)
            } else {
                listOf(segment)
            }
        }
        paths += Path(method, segments, callback)
    }

    /** What the test asks, without a token: it isn't OCPI. */
    fun forTheTest(path: String, answer: suspend (String) -> String) {
        server.createContext(path) { exchange ->
            val body = exchange.requestBody.readAllBytes().decodeToString()
            val (status, said) = try {
                200 to runBlocking { answer(body) }
            } catch (error: Exception) {
                error.printStackTrace()
                500 to error.toString()
            }
            exchange.send(status, said)
        }
    }

    override fun start() {
        server.executor = Executors.newVirtualThreadPerTaskExecutor()
        server.createContext("/") { exchange ->
            val request = exchange.request()
            val response = try {
                respond(request, exchange)
            } catch (error: Exception) {
                error.printStackTrace()
                HttpResponse(HttpStatus.INTERNAL_SERVER_ERROR)
            }
            answered(request, response)
            response.headers.forEach { (name, value) -> exchange.responseHeaders.set(name, value) }
            exchange.send(response.status.code, response.body ?: "")
        }
        server.start()
    }

    private fun respond(request: HttpRequest, exchange: HttpExchange): HttpResponse {
        val asked = exchange.requestURI.rawPath.split("/").filter(String::isNotEmpty).map(::decoded)
        val path = paths
            .filter { it.method == request.method && it.fits(asked) }
            // "versions" fits a version's number, too.
            .minByOrNull { path -> path.segments.count { it is VariablePathSegment } }
            ?: return HttpResponse(HttpStatus.NOT_FOUND)
        val names = path.segments.zip(asked).filter { it.first is VariablePathSegment }
        val full = request.copy(
            path = path.template,
            pathParams = names.associate { (segment, part) -> segment.path to part },
        )
        val routing = full.messageRoutingHeaders()
        val back = ResponseMessageRoutingHeaders.invertFromRequest(routing)
        return runBlocking(routing + back + HttpStatusOverride()) {
            try {
                check(full)
                path.callback(full)
            } catch (error: OcpiException) {
                error.toHttpResponse(Instant.now())
            } catch (error: HttpException) {
                HttpResponse(error.status)
            }
        }
    }

    private fun HttpExchange.request() = HttpRequest(
        method = HttpMethod.valueOf(requestMethod),
        baseUrl = url,
        path = requestURI.rawPath,
        queryParams = requestURI.rawQuery.orEmpty().split("&").filter { "=" in it }
            .associate { decoded(it.substringBefore("=")) to decoded(it.substringAfter("=")) },
        headers = requestHeaders.mapValues { it.value.first() },
        body = requestBody.readAllBytes().decodeToString(),
    )

    private fun HttpExchange.send(status: Int, body: String) {
        val bytes = body.encodeToByteArray()
        responseHeaders.set("Content-Type", "application/json")
        sendResponseHeaders(status, if (bytes.isEmpty()) -1 else bytes.size.toLong())
        responseBody.use { if (bytes.isNotEmpty()) it.write(bytes) }
    }

    override fun stop() = server.stop(0)

    override fun baseUrl() = url
}

private val http: HttpClient = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).build()

class Client(private val url: String, token: String) : AbstractTransportClient(token) {
    override suspend fun doSend(request: HttpRequest): HttpResponse {
        val query = request.queryParams.entries.filter { it.value != null }
            .joinToString("&") { (name, value) -> "$name=${encoded(value!!)}" }
        // The address of a next page has a query already.
        val address = url + request.path + if (query.isEmpty()) "" else "?$query"
        val body = request.body?.let(java.net.http.HttpRequest.BodyPublishers::ofString)
            ?: java.net.http.HttpRequest.BodyPublishers.noBody()
        val asked = java.net.http.HttpRequest.newBuilder(URI(address)).method(request.method.name, body)
        request.headers.forEach(asked::header)
        val answer = http.send(asked.build(), java.net.http.HttpResponse.BodyHandlers.ofString())
        return HttpResponse(
            parseHttpStatus(answer.statusCode()),
            answer.body(),
            answer.headers().map().mapValues { it.value.first() },
        )
    }
}

class Clients(partners: PartnerProvider) :
    AbstractTransportClientBuilder<ModuleID, InterfaceRole>(partners),
    TransportClientBuilder {
    override suspend fun build(baseUrl: String, authToken: String): TransportClient = Client(baseUrl, authToken)
}
