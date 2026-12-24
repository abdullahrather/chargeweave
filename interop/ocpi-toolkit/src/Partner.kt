import com.izivia.ocpi.toolkit.modules.credentials.domain.CredentialRole
import com.izivia.ocpi.toolkit.modules.credentials.repositories.PartnerRepository
import com.izivia.ocpi.toolkit.modules.versions.domain.Endpoint
import com.izivia.ocpi.toolkit.modules.versions.domain.Version

/** What is known of the only partner that there is. */
class Partner : PartnerRepository {
    var url: String? = null
    var tokenA: String? = null
    var theirToken: String? = null
    var ourToken: String? = null
    var roles = emptyList<CredentialRole>()
    private var version: Version? = null
    private var endpoints = emptyList<Endpoint>()

    override suspend fun getCredentialsTokenA(partnerId: String) = tokenA
    override suspend fun getCredentialsClientToken(partnerId: String) = theirToken
    override suspend fun isCredentialsTokenAValid(credentialsTokenA: String) = credentialsTokenA == tokenA
    override suspend fun isCredentialsServerTokenValid(credentialsServerToken: String) =
        credentialsServerToken == ourToken

    override suspend fun getPartnerUrl(partnerId: String) = url
    override suspend fun getPartnerUrlByCredentialsServerToken(credentialsServerToken: String) =
        url.takeIf { credentialsServerToken == ourToken }

    override suspend fun getPartnerIdByCredentialsServerToken(credentialsServerToken: String) =
        ID.takeIf { credentialsServerToken == ourToken }

    override suspend fun getPartnerIdByCredentialsTokenA(credentialsTokenA: String) =
        ID.takeIf { credentialsTokenA == tokenA }

    override suspend fun getEndpoints(partnerId: String) = endpoints
    override suspend fun getVersion(partnerId: String) = version

    override suspend fun savePartnerUrlForTokenA(tokenA: String, partnerUrl: String) = partnerUrl.also { url = it }
    override suspend fun saveCredentialsRoles(partnerId: String, credentialsRoles: List<CredentialRole>) =
        credentialsRoles.also { roles = it }

    override suspend fun saveVersion(partnerId: String, version: Version) = version.also { this.version = it }
    override suspend fun saveEndpoints(partnerId: String, endpoints: List<Endpoint>) =
        endpoints.also { this.endpoints = it }

    override suspend fun saveCredentialsClientToken(partnerId: String, credentialsClientToken: String) =
        credentialsClientToken.also { theirToken = it }

    override suspend fun saveCredentialsServerToken(partnerId: String, credentialsServerToken: String) =
        credentialsServerToken.also { ourToken = it }

    override suspend fun invalidateCredentialsTokenA(partnerId: String) = true.also { tokenA = null }
    override suspend fun invalidateCredentialsClientToken(partnerId: String) = true.also { theirToken = null }
    override suspend fun invalidateCredentialsServerToken(partnerId: String) = true.also { ourToken = null }

    companion object {
        const val ID = "partner"
    }
}
