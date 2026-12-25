// Made by `npm run generate` from ../api/openapi.json. Don't change it by hand.
export interface paths {
    "/healthz": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Whether the server can reach its database */
        get: operations["getHealth"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/sign-up": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create an account; the answer is the same if the address has one */
        post: operations["signUp"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/verify-email": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Confirm an email address with the link sent to it */
        post: operations["verifyEmail"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/resend-verification": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Send a new link to confirm an email address */
        post: operations["resendVerification"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/sign-in": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sign in and get a token */
        post: operations["signIn"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/sign-out": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** End this session */
        post: operations["signOut"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/forgot-password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Send a link to choose a new password, if the address has an account */
        post: operations["forgotPassword"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/reset-password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Choose a new password with the link; every device is signed out */
        post: operations["resetPassword"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Who is signed in */
        get: operations["getMe"];
        put?: never;
        post?: never;
        /**
         * Delete your account
         * @description Only within 10 minutes of signing in or `/me/confirm`, else 403 `confirm_first`. While you are the only owner of an organisation it is 409 `last_owner`. What you did for an organisation stays there, without your name.
         */
        delete: operations["deleteMe"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/passkey-options": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** What the browser needs to sign in with a passkey */
        post: operations["askForPasskey"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/passkey": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sign in with a passkey and get a token */
        post: operations["signInWithPasskey"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/me/confirm-options": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** What the browser needs to say again with a passkey who is there */
        post: operations["askToConfirm"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/me/confirm": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Say again who you are, with the password or a passkey
         * @description Good for 10 minutes of changing how one signs in.
         */
        post: operations["confirm"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/me/passkeys": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Your passkeys */
        get: operations["listPasskeys"];
        put?: never;
        /**
         * Add a passkey
         * @description Only within 10 minutes of signing in or `/me/confirm`, else 403 `confirm_first`. At most 20 (409 `too_many_passkeys`).
         */
        post: operations["addPasskey"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/me/passkey-options": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * What the browser needs to make a passkey
         * @description Only within 10 minutes of signing in or `/me/confirm`, else 403 `confirm_first`.
         */
        post: operations["askForNewPasskey"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/me/passkeys/{passkey_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Delete a passkey; signing in with it isn't possible any more
         * @description Only within 10 minutes of signing in or `/me/confirm`, else 403 `confirm_first`.
         */
        delete: operations["deletePasskey"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/me/copy": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Everything that is stored about you
         * @description Of organisations that you have left, nothing is in it.
         */
        get: operations["copyMyData"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/sso": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Where to sign in with the accounts of one's organisation
         * @description 404 `sso_unknown` if there is no such way for the address.
         */
        post: operations["startSso"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/sso/saml": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Give what a SAML provider sent for a code to finish with
         * @description Providers send it from their own website, and then browsers keep back what shows that they are who went there. So this signs nobody in yet.
         */
        post: operations["takeSamlAnswer"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/sso/finish": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Sign in with what the provider gave the browser, and get a token
         * @description The token is good for 12 hours.
         */
        post: operations["finishSso"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The organisations the person is in */
        get: operations["listOrganisations"];
        put?: never;
        /** Create an organisation and become its owner */
        post: operations["createOrganisation"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One organisation */
        get: operations["getOrganisation"];
        put?: never;
        post?: never;
        /**
         * Delete the organisation with all it has stored (owners)
         * @description Only within 10 minutes of signing in or `/me/confirm`, else 403 `confirm_first`. 409 `payments_open` while a guest's payment isn't settled, and `partners_connected` while there are roaming partners. Export it first: only the ledger, invoices, payments and statements stay, where nobody reaches them, until 10 whole years have passed.
         */
        delete: operations["deleteOrganisation"];
        options?: never;
        head?: never;
        /** Change an organisation's name and settings (owners) */
        patch: operations["changeOrganisation"];
        trace?: never;
    };
    "/organisations/{organisation_id}/members": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Who is in the organisation */
        get: operations["listMembers"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/members/{user_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Remove a member (owners), or leave */
        delete: operations["removeMember"];
        options?: never;
        head?: never;
        /** Change a member's role (owners) */
        patch: operations["setMemberRole"];
        trace?: never;
    };
    "/organisations/{organisation_id}/invitations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Invitations nobody has accepted yet (owners) */
        get: operations["listInvitations"];
        put?: never;
        /** Invite someone by email (owners); a new invitation replaces the last one */
        post: operations["invite"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/invitations/{invitation_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Take an invitation back (owners) */
        delete: operations["revokeInvitation"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/invitations/accept": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Join an organisation with the link from the invitation */
        post: operations["acceptInvitation"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/audit-log": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Who did what, newest first (owners) */
        get: operations["listAuditLog"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/export": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * All that the organisation has stored, as a ZIP file (owners)
         * @description One file per table, with a JSON object per line, and the photos. Secrets are left out. At most 10 a day.
         */
        get: operations["exportOrganisation"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/branding": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** How the organisation looks to its guests */
        get: operations["getBranding"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/branding/colour": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Choose the colour that guests see (owners)
         * @description Any colour will do. The answer says how it is used so that all texts can be read.
         */
        put: operations["setColour"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/branding/logo": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Give the organisation a logo (owners)
         * @description At most 2 MB. It is cut to its edges and made smaller. Invoices keep the logo that they were issued with.
         */
        put: operations["setLogo"];
        post?: never;
        /** Show the organisation's name instead of a logo (owners) */
        delete: operations["deleteLogo"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/guests/logos/{logo_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** A logo as a PNG file */
        get: operations["getLogo"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/roles": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The usual roles, then the organisation's own by name (who gives them) */
        get: operations["listRoles"];
        put?: never;
        /** Make a role (who manages members) */
        post: operations["addRole"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/roles/{role_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Change a role, for everybody who has it (who manages members) */
        put: operations["changeRole"];
        post?: never;
        /** Delete a role that nobody has (who manages members) */
        delete: operations["deleteRole"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/api-keys": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Keys for programs (who manages integrations) */
        get: operations["listApiKeys"];
        put?: never;
        /**
         * Make a key for a program (who manages integrations)
         * @description Send it like the token from signing in. Whatever its role allows, it can't manage members, roles or keys.
         */
        post: operations["addApiKey"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/api-keys/{key_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Delete a key; it stops working at once (who manages integrations)
         * @description Also one that may do more than the person, because a key that got out has to go.
         */
        delete: operations["deleteApiKey"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/webhooks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Addresses that are told what happens (who manages integrations) */
        get: operations["listWebhooks"];
        put?: never;
        /**
         * Have an address told what happens (who manages integrations)
         * @description Messages have the form of https://www.standardwebhooks.com. They say what happened and to what, by id; the rest is in the API. An answer with a status from 200 to 299 within 30 seconds counts as taken. An organisation has at most 10 (409 `too_many_webhooks`), and there are none on a server without `SECRETS_KEY` (409 `no_webhooks`).
         */
        post: operations["addWebhook"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/webhooks/{webhook_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete a webhook and its deliveries (who manages integrations) */
        delete: operations["deleteWebhook"];
        options?: never;
        head?: never;
        /**
         * Change a webhook, pause it or let it go on (who manages integrations)
         * @description What still waited when it was paused is sent once it goes on. The secret stays: for another one, add a second webhook and delete the first.
         */
        patch: operations["changeWebhook"];
        trace?: never;
    };
    "/organisations/{organisation_id}/webhooks/{webhook_id}/deliveries": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What a webhook was told in the last 30 days, newest first (who manages integrations) */
        get: operations["listDeliveries"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/webhooks/{webhook_id}/test": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Send a webhook a message of the type webhook.test (who manages integrations)
         * @description Not while it is paused (409 `webhook_paused`).
         */
        post: operations["testWebhook"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/webhooks/{webhook_id}/deliveries/{delivery_id}/send-again": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Send a message again, with the same id (who manages integrations)
         * @description Also one that was taken. Not while the webhook is paused (409 `webhook_paused`).
         */
        post: operations["sendDeliveryAgain"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sso": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** How single sign-on is set up (owners) */
        get: operations["getSso"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sso/domains": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Say that a domain is the organisation's (owners)
         * @description Until the DNS has shown it, it is good for nothing.
         */
        post: operations["addDomain"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sso/domains/{domain_id}/check": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Look whether the DNS shows that the domain is the organisation's (owners) */
        post: operations["checkDomain"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sso/domains/{domain_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Take a domain away; its people can't sign in with the provider any more (owners) */
        delete: operations["deleteDomain"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sso/provider": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Say where people sign in (owners)
         * @description With another issuer, everybody is connected anew by their address, and whoever is signed in with the old one is signed out.
         */
        put: operations["setIdentityProvider"];
        post?: never;
        /** End single sign-on; people need a password again (owners) */
        delete: operations["deleteIdentityProvider"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sso/required": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Let members in only with single sign-on, or also with a password (owners)
         * @description Owners always get in with their password as well, and API keys with their key. The others get 403 `sso_required`. Only once it has worked (409 `sso_not_tried`).
         */
        put: operations["requireSso"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sso/scim-token": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Let the provider say who the members are, with SCIM 2.0 (owners)
         * @description It gives and takes away memberships and roles, but never makes anybody an owner. From then on, single sign-on alone lets in nobody new. A new token replaces the one before.
         */
        post: operations["makeScimToken"];
        /** The provider doesn't say any more who the members are; they all stay (owners) */
        delete: operations["deleteScimToken"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** All sites */
        get: operations["listSites"];
        put?: never;
        /** Add a site (owners and operators) */
        post: operations["createSite"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One site */
        get: operations["getSite"];
        put?: never;
        post?: never;
        /** Delete a site without stations (owners and operators) */
        delete: operations["deleteSite"];
        options?: never;
        head?: never;
        /** Change a site's name and address (owners and operators) */
        patch: operations["changeSite"];
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/stay": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Say how long cars usually stay and what they need (owners and operators) */
        put: operations["setStay"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/plan": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Say where the stations are on the plan of the site (owners and operators) */
        put: operations["arrangeSite"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/tariff": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Say what electricity costs besides, and what solar power earns (owners and operators) */
        put: operations["setTariff"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/guests": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Say whether guests can pay with a card of their bank (owners and operators)
         * @description Who the invoices are from has to be known first.
         */
        put: operations["setGuests"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/roaming": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Say whether roaming partners see the site (owners and operators)
         * @description 409 `no_position` if it isn't on the map. Partners see those of its stations that have connected before and whose plug and power are known.
         */
        put: operations["shareSite"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/stations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** All charging stations, or those at some sites */
        get: operations["listStations"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/stations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Add a charging station (owners and operators) */
        post: operations["createStation"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/stations/{station_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One charging station */
        get: operations["getStation"];
        put?: never;
        post?: never;
        /** Remove a charging station (owners and operators) */
        delete: operations["deleteStation"];
        options?: never;
        head?: never;
        /** Rename a charging station (owners and operators) */
        patch: operations["renameStation"];
        trace?: never;
    };
    "/organisations/{organisation_id}/stations/{station_id}/outlet": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Say how much its charging points give, and with which plug (owners and operators)
         * @description Drivers see it on the map.
         */
        put: operations["setOutlet"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/stations/{station_id}/password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Give a charging station a new password (owners and operators) */
        post: operations["replaceStationPassword"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/plug-and-charge": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The certificates of the stations for ISO 15118 */
        get: operations["getPlugAndCharge"];
        put?: never;
        /**
         * Make a root for the organisation and give every station a certificate (owners and operators)
         * @description For the organisation's own stations and cars, not for the public: the root has to be put into every car. The stations need OCPP 2.0.1 or 2.1. It takes a server with `SECRETS_KEY` (409 `no_plug_and_charge`), and is only done once (409 `plug_and_charge_is_on`).
         */
        post: operations["turnOnPlugAndCharge"];
        /**
         * Give up the root, for good (owners and operators)
         * @description Nothing can be signed with it any more. The certificates that the stations have count until they end, and turning it on again makes another root. The contracts of the cars are deleted.
         */
        delete: operations["turnOffPlugAndCharge"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/contracts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Make a contract for a car (owners and operators)
         * @description It is a card whose number is the contract's eMAID. The certificate, the key and the root of the stations have to be put into the car. It is good for two years at the organisation's own stations with OCPP 2.0.1 or 2.1. 409 `plug_and_charge_is_off` if there is no root yet.
         */
        post: operations["addContract"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/contracts/{card_id}/renew": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Give a contract a new key and certificate (owners and operators)
         * @description The ones before stop counting at once.
         */
        post: operations["renewContract"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/circuits": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** A site's circuits */
        get: operations["listCircuits"];
        put?: never;
        /** Add a circuit (owners and operators) */
        post: operations["addCircuit"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/circuits/{circuit_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete a circuit that nothing hangs on (owners and operators) */
        delete: operations["deleteCircuit"];
        options?: never;
        head?: never;
        /** Change a circuit's name and limit (owners and operators) */
        patch: operations["changeCircuit"];
        trace?: never;
    };
    "/organisations/{organisation_id}/circuits/{circuit_id}/building": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Say what else a circuit feeds besides charging stations (owners and operators) */
        put: operations["setBuilding"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/circuits/{circuit_id}/meter-key": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Make a key for the building's meter; the last one stops working (owners and operators) */
        post: operations["replaceMeterKey"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/circuits/{circuit_id}/measurements": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Report what the building takes (its meter, every 10 to 60 seconds) */
        post: operations["measureBuilding"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/stations/{station_id}/wiring": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Say which circuit a station hangs on (owners and operators) */
        put: operations["wireStation"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/batteries": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The batteries at a site */
        get: operations["listBatteries"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/circuits/{circuit_id}/battery": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Say what battery hangs on a circuit, if any (owners and operators) */
        put: operations["setBattery"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/circuits/{circuit_id}/battery/key": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Make a key for the battery's controller; the last one stops working (owners and operators) */
        post: operations["replaceBatteryKey"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/circuits/{circuit_id}/battery/reports": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Say how the battery is, and hear what it should do (its controller, every 10 seconds) */
        post: operations["reportBattery"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/power": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What a site's circuits carry right now */
        get: operations["getSitePower"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/what-if": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * What a past day would have cost if the cars had charged differently
         * @description With exchange prices and what the site pays on top. Cars that come within a quarter of an hour begin with the next one, and take as much as they took at most. What a battery gave costs 4 ct for each kWh, for its wear. `was` doesn't count the battery. Circuits and prices on top count as they are today.
         */
        get: operations["whatIf"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/prices": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Exchange prices of today and tomorrow
         * @description German day-ahead prices for every quarter of an hour, without grid fees and taxes. Tomorrow's are there once they are published, in the early afternoon. Days begin at midnight in Berlin. Source: Bundesnetzagentur | SMARD.de, CC BY 4.0.
         */
        get: operations["listPrices"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/price-lists": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** All price lists */
        get: operations["listPriceLists"];
        put?: never;
        /**
         * Add a price list (owners and operators)
         * @description The first one becomes the usual one.
         */
        post: operations["addPriceList"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/price-lists/{price_list_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One price list */
        get: operations["getPriceList"];
        /** Rename a price list (owners and operators) */
        put: operations["renamePriceList"];
        post?: never;
        /**
         * Delete a price list (owners and operators)
         * @description Where it was chosen, the usual one counts then. The usual one can't be deleted while there are others.
         */
        delete: operations["deletePriceList"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/price-lists/{price_list_id}/versions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Set new prices, now or later (owners and operators)
         * @description What counted before stays as it was, for everything charged until then.
         */
        post: operations["changePrices"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/price-lists/{price_list_id}/versions/{version_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Take back prices that don't count yet (owners and operators) */
        delete: operations["withdrawPrices"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/usual-price-list": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Say what counts wherever nothing else is chosen (owners and operators) */
        put: operations["setUsualPriceList"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/price-list": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Choose the price list of a site (owners and operators) */
        put: operations["setPriceListOfSite"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/stations/{station_id}/price-list": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Choose the price list of a station (owners and operators) */
        put: operations["setPriceListOfStation"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/price-example": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * What a stop would cost
         * @description Changes nothing. The car charges evenly, and then only stands there.
         */
        post: operations["workOutPrice"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/cards": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The cards that may charge, newest first (owners and operators) */
        get: operations["listCards"];
        put?: never;
        /** Add a card (owners and operators) */
        post: operations["addCard"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/cards/{card_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Change, block or unblock a card (owners and operators) */
        put: operations["changeCard"];
        post?: never;
        /** Delete a card, and its label in past sessions (owners and operators) */
        delete: operations["deleteCard"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/vehicles": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** All vehicles, or those of one site */
        get: operations["listVehicles"];
        put?: never;
        /** Add a vehicle (owners and operators) */
        post: operations["addVehicle"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/vehicles/{vehicle_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One vehicle */
        get: operations["getVehicle"];
        /** Change a vehicle (owners and operators) */
        put: operations["changeVehicle"];
        post?: never;
        /**
         * Delete a vehicle (owners and operators)
         * @description Its cards and its charging sessions stay, without a vehicle.
         */
        delete: operations["deleteVehicle"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/vehicles/{vehicle_id}/timetable": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Say when a vehicle leaves and what it needs by then (owners and operators) */
        put: operations["setTimetable"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/readiness": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Which vehicles will have enough when they leave, by departure
         * @description Those that usually charge at the site, and others that charge there right now.
         */
        get: operations["getReadiness"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/charging-sessions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Charging sessions, newest first, of everything or one site, station or vehicle */
        get: operations["listChargingSessions"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/charging-sessions/{session_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One charging session */
        get: operations["getChargingSession"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/charging-sessions/{session_id}/wish": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Say when a car leaves and what it needs until then (owners and operators) */
        put: operations["setWish"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/charging-sessions/{session_id}/readings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * What the meter said during a session, oldest first, at most about 300
         * @description Of longer sessions, readings are left out evenly. The first and the last stay.
         */
        get: operations["listReadings"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/charging-sessions/{session_id}/reasons": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Why the car got the power it got, oldest first
         * @description Empty if its station was never on a circuit.
         */
        get: operations["listPowerReasons"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/charging-sessions/{session_id}/costs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What a charging session costs, and how that comes about */
        get: operations["getSessionCosts"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/ledger": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What was booked, newest first */
        get: operations["listLedger"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/ledger/balances": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What is on each account by now */
        get: operations["listBalances"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/ledger/export": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * What was booked in a month, as a table for other programs
         * @description CSV in UTF-8, the oldest first. Amounts have a point and two decimals.
         */
        get: operations["exportLedger"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/revenue": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What each site earned in each month of a year */
        get: operations["listRevenue"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/payments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What guests have paid, newest first */
        get: operations["listPayments"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/payments/reconciliation": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Whether Stripe's own books say the same as the ledger */
        get: operations["reconcilePayments"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/invoice-details": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Who the invoices are from
         * @description Null as long as nobody has said so. Guests can't pay until then.
         */
        get: operations["getInvoiceDetails"];
        /**
         * Say who the invoices are from (owners)
         * @description It counts for the next invoices. Those that were issued stay as they are.
         */
        put: operations["setInvoiceDetails"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/invoices/{invoice_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** An invoice as a PDF file */
        get: operations["getInvoice"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/agreement": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * What the owner of a site gets, and how much that is so far this month
         * @description Null if nothing is agreed.
         */
        get: operations["getAgreement"];
        /**
         * Say what the owner of a site gets (owners)
         * @description It counts from the month on that isn't settled yet, for all of that month.
         */
        put: operations["setAgreement"];
        post?: never;
        /**
         * The owner of a site gets nothing any more (owners)
         * @description Months that aren't settled yet are not settled any more.
         */
        delete: operations["deleteAgreement"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/statements": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What owners of sites got, newest first */
        get: operations["listStatements"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/statements/{statement_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** A statement as a PDF file */
        get: operations["getStatement"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/guests/sites": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Where guests can pay, in a section of the map */
        get: operations["findGuestSites"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/guests/sites/{site_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** A site where guests can pay, with its stations and prices */
        get: operations["getGuestSite"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/guests/points/{code}/{evse}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** A charging point, for those who stand in front of it */
        get: operations["getGuestPoint"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/guests/points/{code}/{evse}/payments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Have an amount reserved, so that charging can begin */
        post: operations["payAsGuest"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/guests/payments/{token}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What became of a payment, and of the car */
        get: operations["getGuestPayment"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/guests/payments/{token}/stop": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Stop charging, or don't begin at all */
        post: operations["stopAsGuest"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/guests/payments/{token}/phone": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Tell a phone what becomes of the car
         * @description When to hurry, when the car takes nothing any more, and when it is over. The phone is forgotten after the last message.
         */
        put: operations["tellGuestPhone"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/guests/payments/{token}/invoices/{invoice_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** An invoice as a PDF file */
        get: operations["getGuestInvoice"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/guests/payments/{token}/invoices/email": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Send the invoices by email
         * @description The address isn't stored.
         */
        post: operations["emailGuestInvoices"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/stations/{station_id}/commands": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Tell a station to do something (everyone but viewers) */
        post: operations["commandStation"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/stations/{station_id}/commands/{command_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What became of a command */
        get: operations["getStationCommand"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/stations/{station_id}/reservations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Keep a charging point for a card, from now on (owners and operators)
         * @description What the station says to it is in the command. It keeps nothing that is in use.
         */
        post: operations["reserve"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/reservations/{reservation_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Let everyone charge there again (owners and operators) */
        post: operations["cancelReservation"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/reservations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What is kept right now, by when it ends */
        get: operations["listReservations"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/stations/{station_id}/messages": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * What a station and the gateway said in the last 30 days, newest first (everyone but viewers)
         * @description Each message comes with its answer. Signs of life are not kept.
         */
        get: operations["listMessages"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/changes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Which stations have news, as it happens
         * @description Server-sent events such as `{"stations": ["…"]}`, at most one a second. They don't say what happened. The stream ends after ten minutes, and clients connect again.
         */
        get: operations["followChanges"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/alarms": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Alarms, newest first */
        get: operations["listAlarms"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/alarms/count": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** How many alarms are open */
        get: operations["countAlarms"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/alarms/{alarm_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One alarm */
        get: operations["getAlarm"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/alarms/{alarm_id}/take": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Take care of an alarm (everyone but viewers)
         * @description Then it isn't emailed any more. The first to take it has it.
         */
        post: operations["takeAlarm"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/alarm-settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** When something becomes an alarm, and who is emailed */
        get: operations["getAlarmSettings"];
        /** Change when something becomes an alarm (owners) */
        put: operations["setAlarmRules"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/alarm-emails": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Choose whether to get emails about alarms (everyone but viewers) */
        put: operations["emailMeAlarms"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/checklists": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** All checklists that tickets can get */
        get: operations["listChecklists"];
        put?: never;
        /** Add a checklist (owners and operators) */
        post: operations["addChecklist"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/checklists/{checklist_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Change a checklist (owners and operators)
         * @description Tickets that have it already keep it as it was.
         */
        put: operations["changeChecklist"];
        post?: never;
        /**
         * Delete a checklist (owners and operators)
         * @description Tickets that have it already keep it.
         */
        delete: operations["deleteChecklist"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/parts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** All spare parts, and how many are where */
        get: operations["listParts"];
        put?: never;
        /** Add a spare part (owners and operators) */
        post: operations["addPart"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/parts/{part_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Change a spare part (owners and operators) */
        put: operations["changePart"];
        post?: never;
        /**
         * Delete a spare part of which there are none left (owners and operators)
         * @description What was done with it stays.
         */
        delete: operations["deletePart"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/part-places": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** All places where spare parts are */
        get: operations["listPartPlaces"];
        put?: never;
        /** Add a place for spare parts (owners and operators) */
        post: operations["addPartPlace"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/part-places/{place_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Rename a place for spare parts (owners and operators) */
        put: operations["changePartPlace"];
        post?: never;
        /**
         * Delete a place where no spare parts are left (owners and operators)
         * @description What was done there stays.
         */
        delete: operations["deletePartPlace"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/part-movements": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What was done with spare parts, the newest first */
        get: operations["listPartMovements"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/part-movements/{movement_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Add, move, remove or count spare parts (everyone but viewers)
         * @description Whoever sends it makes its id, a new UUID. The same id once more changes nothing, so it can be sent again if no answer came. Gives the part as it is now.
         */
        put: operations["movePart"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/tickets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Tickets that are not done, the most urgent first, or those that are, newest first */
        get: operations["listTickets"];
        put?: never;
        /** Make a ticket (everyone but viewers) */
        post: operations["addTicket"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/tickets/{ticket_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** A ticket and what has happened to it */
        get: operations["getTicket"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Change a ticket or say something about it (everyone but viewers)
         * @description It can't be done while a required step of its checklists has no answer.
         */
        patch: operations["changeTicket"];
        trace?: never;
    };
    "/organisations/{organisation_id}/tickets/{ticket_id}/checklists": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Give a ticket a copy of a checklist (everyone but viewers) */
        post: operations["useChecklist"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/tickets/{ticket_id}/checklists/{copy_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Take a checklist without answers from a ticket (everyone but viewers) */
        delete: operations["dropChecklist"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/tickets/{ticket_id}/steps/{step_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Answer a step of a ticket's checklists (everyone but viewers) */
        put: operations["answerStep"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/tickets/{ticket_id}/photos/{photo_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** A photo of a ticket */
        get: operations["getPhoto"];
        /**
         * Add a photo to a ticket (everyone but viewers)
         * @description Whoever sends it makes its id, a new UUID. The same id once more changes nothing, so it can be sent again if no answer came. At most 8 MB and 40 for a ticket. It is made smaller, and only the picture is kept, not where or with what it was taken.
         */
        put: operations["addPhoto"];
        post?: never;
        /** Take a photo from a ticket (everyone but viewers) */
        delete: operations["deletePhoto"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/tickets/{ticket_id}/parts/{use_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Note that a ticket used a spare part (everyone but viewers)
         * @description Whoever sends it makes its id, a new UUID. The same id once more changes nothing, so it can be sent again if no answer came. It counts even if there shouldn't be that many.
         */
        put: operations["usePart"];
        post?: never;
        /** Put a spare part back that a ticket didn't use after all (everyone but viewers) */
        delete: operations["giveBackPart"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/bulk-commands": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The last 20 bulk commands (owners and operators) */
        get: operations["listBulkCommands"];
        put?: never;
        /**
         * Tell many stations the same (owners and operators)
         * @description They are told a few at a time. Those that aren't connected are left out.
         */
        post: operations["commandStations"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/bulk-commands/{bulk_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** How far a bulk command is (owners and operators) */
        get: operations["getBulkCommand"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/bulk-commands/{bulk_id}/stations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What became of a bulk command at each station (owners and operators) */
        get: operations["listBulkStations"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/bulk-commands/{bulk_id}/stop": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Don't tell the stations that still wait for their turn (owners and operators) */
        post: operations["stopBulkCommand"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/firmware": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Which models there are, and which firmware their stations have (owners and operators)
         * @description Only stations that have been connected once.
         */
        get: operations["listFirmware"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/firmware-campaigns": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The last 20 firmware campaigns (owners and operators) */
        get: operations["listFirmwareCampaigns"];
        put?: never;
        /**
         * Give all stations of a model a new firmware (owners and operators)
         * @description In waves, and to each station only while nobody charges there. Stations that have this version already are left out.
         */
        post: operations["startFirmwareCampaign"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/firmware-campaigns/{campaign_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** How far a firmware campaign is (owners and operators) */
        get: operations["getFirmwareCampaign"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/firmware-campaigns/{campaign_id}/stations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What became of a firmware campaign at each station (owners and operators) */
        get: operations["listFirmwareUpdates"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/firmware-campaigns/{campaign_id}/changes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Pause a firmware campaign, let it go on, or stop it (owners and operators) */
        post: operations["changeFirmwareCampaign"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/station-settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * What the settings of each model should be, and what they are (owners and operators)
         * @description Only models of stations that have been connected once.
         */
        get: operations["listModelSettings"];
        /**
         * Say what the settings of a model should be (owners and operators)
         * @description The stations are asked what they are now. Nothing is changed at them yet.
         */
        put: operations["setModelSettings"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/station-settings/stations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The stations of a model with other settings than they should have (owners and operators) */
        get: operations["listDifferentStations"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/stations/{station_id}/settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What the settings of a station should be, and what they are */
        get: operations["listStationSettings"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/station-settings/set-back": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Have settings set back to what they should be (owners and operators)
         * @description Only those that are different. A station that isn't connected now gets it once it is.
         */
        post: operations["setStationSettingsBack"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/uptime": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** How much of a month the charging points could be used, for each site */
        get: operations["getUptime"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/uptime": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** How much of a month each charging point of a site could be used */
        get: operations["getSiteUptime"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/stations/{station_id}/uptime": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** How much of a month each charging point of a station could be used */
        get: operations["getStationUptime"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/stations/{station_id}/downtimes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * When a station or its connectors were out of use in a month, as they reported it
         * @description The latest first, 500 at most. The export has all of them.
         */
        get: operations["listDowntimes"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/uptime/export": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * The uptime of a month, as a table for other programs
         * @description CSV in UTF-8.
         */
        get: operations["exportUptime"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/maintenance": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Maintenance that is planned, or was in a month
         * @description Without a month: what isn't over yet, the next first.
         */
        get: operations["listMaintenance"];
        put?: never;
        /**
         * Plan maintenance of a site or a station (owners and operators)
         * @description What is down during it doesn't count as down. That's why it can't begin in the past (409 `not_planned_ahead`).
         */
        post: operations["planMaintenance"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/maintenance/{maintenance_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Call off planned maintenance, or end it now (owners and operators)
         * @description What is over stays as it was (409 `over`).
         */
        delete: operations["endMaintenance"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/usage": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** How the stations did: use, revenue and uptime */
        get: operations["getUsage"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/usage/export": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * The usage of each site on each day, as a table for other programs
         * @description CSV in UTF-8. Days without a session have no line.
         */
        get: operations["exportUsage"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/forecast": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * How much energy a site will probably need in the next days
         * @description From its own past weeks only. It knows nothing of holidays, the weather or stations that are still to come. Hours are those of the clock in Germany.
         */
        get: operations["getForecast"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/sites/{site_id}/growth": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * What a site would need if more cars came
         * @description The cars of the last four weeks come once more, some of them several times. Every car can use every charging point, charges at once and stays as long as it did. Cars that found no free charging point in the past are unknown, so for a site that is full today this is rather too little. The same question gets the same answer.
         */
        get: operations["planGrowth"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/assistant": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Whether questions about the network can be asked, and who answers them */
        get: operations["getAssistant"];
        /**
         * Turn the assistant on or off (owners)
         * @description Off at first, because questions and what is looked up for them go to whoever runs the model.
         */
        put: operations["setAssistant"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/conversations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * The person's last 50 conversations with the assistant, newest first
         * @description Nobody else sees them. They are deleted after 90 days without a new question.
         */
        get: operations["listConversations"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/conversations/{conversation_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One of the person's conversations with the assistant */
        get: operations["getConversation"];
        put?: never;
        post?: never;
        /** Delete one of the person's conversations with the assistant */
        delete: operations["deleteConversation"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/questions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Ask the assistant something about the network
         * @description Answers with server-sent events, each an AnswerEvent as JSON, until one of the kind done or failed. The assistant sees what the person asking may see, without card numbers and names of people, and can't change anything. Who stops reading stops it, and then nothing is kept. 409: `no_assistant` (the server has no AI model), `assistant_is_off` (the organisation doesn't want it) or `conversation_is_over` (begin a new one).
         */
        post: operations["askQuestion"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/investigations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * What the assistant found out about an alarm or a ticket, newest first
         * @description A ticket also has what was found out about the alarm it was made for. Without either, the last 20 of all.
         */
        get: operations["listInvestigations"];
        put?: never;
        /**
         * Have the assistant find out why something is wrong at a station (not viewers)
         * @description Answers with server-sent events, each an AnswerEvent as JSON, until one of the kind done or failed. It reads the station's messages and what happened there before, and changes nothing. The ticket in the report is a draft for a person to change and save. It counts as a question. 409: `no_assistant`, `assistant_is_off`, or `not_about_a_station` (an alarm about a vehicle).
         */
        post: operations["investigate"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/roaming": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Who the organisation is to roaming partners (owners) */
        get: operations["getRoaming"];
        /**
         * Say who the organisation is to roaming partners (owners)
         * @description Not while there are partners, because they know it by the old one (409 `has_partners`), and not what another organisation has already (409 `party_taken`).
         */
        put: operations["setRoaming"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/partners": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** The roaming partners, by name (owners) */
        get: operations["listPartners"];
        put?: never;
        /**
         * Invite a roaming partner (owners)
         * @description Gives an address and a token to hand to the partner, who registers with them.
         */
        post: operations["invitePartner"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/partners/join": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Take up the invitation of a roaming partner (owners)
         * @description Registers with the partner's server at once. 409 `partner_unreachable` if that can't be reached or refuses, and `no_common_version` if it speaks neither OCPI 2.3.0 nor 2.2.1.
         */
        post: operations["joinPartner"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/partners/{partner_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** End a partnership, or take one that isn't any more off the list (owners) */
        delete: operations["endPartner"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/partner-commands": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Have a partner start or stop charging for one of our cards (owners and operators)
         * @description Waits for the partner's first answer. What its station says comes later: see `getPartnerCommand`. 409 `no_commands` if the partner takes none, `card_not_allowed` if the card may not charge at partners' stations, and `session_over`.
         */
        post: operations["commandPartner"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/partner-commands/{order_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** What became of a command to a partner */
        get: operations["getPartnerCommand"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/partner-sites": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Where partners have stations, by city */
        get: operations["listPartnerSites"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/partners/{partner_id}/site": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** A partner's charging points at one place, and their prices */
        get: operations["getPartnerSite"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/partner-sessions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * What our cards do at partners' stations and there is no bill for yet, newest first
         * @description Those that go on come first. At most 100.
         */
        get: operations["listPartnerSessions"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/partner-bills": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * What partners want for our cards' charging, the last that came first
         * @description They stay as they came. What is wrong with one is for the partner to put right, with a bill that takes it back.
         */
        get: operations["listPartnerBills"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/organisations/{organisation_id}/search": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Stations, sites, tickets, vehicles and cards that have all the words
         * @description Looks at names, identities, serial numbers, addresses, plates and card numbers. Viewers don't get cards, technicians neither those nor vehicles.
         */
        get: operations["search"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export interface webhooks {
    "session.started": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** A charging session has started */
        post: operations["onSessionStarted"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "session.ended": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** A charging session has ended */
        post: operations["onSessionEnded"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "session.billed": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** The cost of a charging session is known */
        post: operations["onSessionBilled"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "alarm.raised": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** There is a new alarm */
        post: operations["onAlarmRaised"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "alarm.closed": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** An alarm is over */
        post: operations["onAlarmClosed"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "ticket.added": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** There is a new ticket */
        post: operations["onTicketAdded"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "ticket.changed": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Something about a ticket has changed */
        post: operations["onTicketChanged"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "invoice.issued": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** An invoice was issued */
        post: operations["onInvoiceIssued"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "webhook.test": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Somebody tries the webhook */
        post: operations["onWebhookTest"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export interface components {
    schemas: {
        /** AcceptInvitation */
        AcceptInvitation: {
            /** Token */
            token: string;
        };
        /** @enum {string} */
        Action: "organisation.created" | "organisation.renamed" | "member.invited" | "member.joined" | "member.role_changed" | "member.removed" | "member.left" | "member.deleted_account" | "invitation.revoked" | "domain.added" | "domain.proven" | "domain.deleted" | "sso.changed" | "sso.removed" | "sso.required" | "sso.optional" | "directory.on" | "directory.off" | "directory.added" | "directory.role_changed" | "directory.removed" | "role.added" | "role.renamed" | "role.changed" | "role.deleted" | "key.added" | "key.deleted" | "plug_and_charge.turned_on" | "plug_and_charge.turned_off" | "contract.added" | "contract.renewed" | "webhook.added" | "webhook.changed" | "webhook.paused" | "webhook.went_on" | "webhook.given_up" | "webhook.deleted" | "site.created" | "site.changed" | "site.deleted" | "site.arranged" | "site.shared" | "site.unshared" | "stay.changed" | "stay.removed" | "tariff.changed" | "guests.allowed" | "guests.refused" | "invoices.changed" | "branding.changed" | "assistant.turned_on" | "assistant.turned_off" | "agreement.changed" | "agreement.removed" | "station.created" | "station.renamed" | "station.outlet_changed" | "station.password_replaced" | "station.deleted" | "station.commanded" | "station.wired" | "station.unwired" | "circuit.added" | "circuit.changed" | "circuit.deleted" | "building.changed" | "building.removed" | "building.key_replaced" | "battery.changed" | "battery.removed" | "battery.key_replaced" | "stations.commanded" | "firmware.started" | "firmware.paused" | "firmware.went_on" | "firmware.stopped" | "card.added" | "card.changed" | "card.blocked" | "card.unblocked" | "card.deleted" | "vehicle.added" | "vehicle.changed" | "vehicle.deleted" | "timetable.changed" | "timetable.removed" | "checklist.added" | "checklist.changed" | "checklist.deleted" | "part.added" | "part.changed" | "part.deleted" | "part_place.added" | "part_place.changed" | "part_place.deleted" | "price_list.added" | "price_list.renamed" | "price_list.deleted" | "price_list.usual" | "price_list.chosen" | "price_list.unchosen" | "prices.changed" | "prices.withdrawn" | "unknown_cards.accepted" | "unknown_cards.refused" | "drivers.forgotten" | "drivers.kept" | "alarms.changed" | "settings.changed" | "settings.set_back" | "maintenance.planned" | "maintenance.ended" | "maintenance.called_off" | "roaming.changed" | "partner.invited" | "partner.connected" | "partner.ended" | "partner.accepted" | "partner.left" | "partner.deleted" | "partner.start_asked" | "partner.stop_asked";
        /** AddedWebhook */
        AddedWebhook: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Url */
            url: string;
            /** Events */
            events: components["schemas"]["EventType"][];
            /**
             * Paused
             * @description By a person, because the address said that it is gone (410), or because it took nothing for three days.
             */
            paused: ("person" | "gone" | "failing") | null;
            /** Failing Since */
            failing_since: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Created By
             * @description Null once their account is deleted.
             */
            created_by: string | null;
            /**
             * Secret
             * @description Only shown now. Every message is signed with it.
             */
            secret: string;
        };
        /** AgreementIn */
        AgreementIn: {
            /**
             * Name
             * @description Who the owner of the site is.
             */
            name: string;
            /** Address */
            address: string;
            /**
             * Percent
             * @description Of the revenue without the tax.
             */
            percent: number | string;
            /**
             * Per Kwh
             * @description For each kWh, in whole euros or whatever the prices are in.
             */
            per_kwh: number | string;
        };
        /** AgreementOut */
        AgreementOut: {
            /** Name */
            name: string;
            /** Address */
            address: string;
            /** Percent */
            percent: number;
            /** Per Kwh */
            per_kwh: number;
            /**
             * So Far
             * @description This month, one for each currency.
             */
            so_far: components["schemas"]["Share"][];
        };
        /** AlarmCount */
        AlarmCount: {
            /** Open */
            open: number;
            /**
             * Waiting
             * @description Open, and nobody has taken them.
             */
            waiting: number;
        };
        /** AlarmOut */
        AlarmOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** @description Not connected, faulty, connected but without a charging session for days, or a vehicle there won't have enough when it leaves. */
            kind: components["schemas"]["chargeweave__alarms__Kind"];
            /**
             * Site Id
             * Format: uuid
             */
            site_id: string;
            /** Site */
            site: string;
            /**
             * Station Id
             * @description Null if the whole site isn't connected.
             */
            station_id: string | null;
            /** Station */
            station: string | null;
            /**
             * Detail
             * @description What the station calls the fault, or the name of the vehicle, which technicians don't see.
             */
            detail: string | null;
            /**
             * Since
             * Format: date-time
             * @description How long it has been like this.
             */
            since: string;
            /**
             * Raised At
             * Format: date-time
             */
            raised_at: string;
            /**
             * Closed At
             * @description When it was over.
             */
            closed_at: string | null;
            /** Taken At */
            taken_at: string | null;
            /**
             * Taken By
             * @description Who takes care of it.
             */
            taken_by: string | null;
            /**
             * Ticket Id
             * @description The ticket that was made for it, if there is one.
             */
            ticket_id: string | null;
            /** Ticket Number */
            ticket_number: number | null;
        };
        /**
         * AlarmRules
         * @description Null means never, and zero minutes at once.
         */
        AlarmRules: {
            /**
             * Offline Minutes
             * @description Raise one after this long offline.
             */
            offline_minutes: number | null;
            /**
             * Fault Minutes
             * @description Raise one after this long faulty.
             */
            fault_minutes: number | null;
            /**
             * Unused Days
             * @description Raise one if a connected station has had no session for this long.
             */
            unused_days: number | null;
            /**
             * At Risk Minutes
             * @description Raise one this long before a vehicle leaves without enough.
             */
            at_risk_minutes: number | null;
            /**
             * Email Minutes
             * @description Email owners and operators about an alarm nobody has taken for this long.
             */
            email_minutes: number | null;
        };
        /** AlarmSettings */
        AlarmSettings: {
            /**
             * Offline Minutes
             * @description Raise one after this long offline.
             */
            offline_minutes: number | null;
            /**
             * Fault Minutes
             * @description Raise one after this long faulty.
             */
            fault_minutes: number | null;
            /**
             * Unused Days
             * @description Raise one if a connected station has had no session for this long.
             */
            unused_days: number | null;
            /**
             * At Risk Minutes
             * @description Raise one this long before a vehicle leaves without enough.
             */
            at_risk_minutes: number | null;
            /**
             * Email Minutes
             * @description Email owners and operators about an alarm nobody has taken for this long.
             */
            email_minutes: number | null;
            /**
             * Email Me
             * @description Whether the person asking wants these emails.
             */
            email_me: boolean;
        };
        Amps: number;
        Answer: boolean | number | string;
        /** AnswerEvent */
        AnswerEvent: {
            /**
             * Kind
             * @description lookup: something is looked up. text: more of the answer. again: what came as text so far was not the answer. done: that was all. failed: there is no answer.
             * @enum {string}
             */
            kind: "lookup" | "text" | "again" | "done" | "failed";
            /** Text */
            text?: string | null;
            lookup?: components["schemas"]["Lookup"] | null;
            /**
             * Conversation Id
             * @description When it is done, if it was a question.
             */
            conversation_id?: string | null;
            /**
             * Investigation Id
             * @description When it is done, if it was an investigation.
             */
            investigation_id?: string | null;
            /**
             * Reason
             * @description Why it failed. refused: the model doesn't want to answer that. too_long: it took too long or too much. went_on: another question of the same conversation was answered meanwhile.
             */
            reason?: ("refused" | "too_long" | "busy" | "unreachable" | "not_set_up" | "failed" | "went_on") | null;
        };
        /** @enum {string} */
        AnswerKind: "check" | "number" | "text" | "photo";
        /** AnswerOut */
        AnswerOut: {
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** Error */
            error: boolean;
            /** Content */
            content: string;
        };
        /**
         * Answered
         * @description A step of a ticket's checklist.
         */
        Answered: {
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** Ticket */
            ticket: number;
            /** Step */
            step: string;
            /** Answer */
            answer: boolean | number | string;
        };
        AnyCommand: components["schemas"]["StartCharging"] | components["schemas"]["StopCharging"] | components["schemas"]["Unlock"] | components["schemas"]["Restart"] | components["schemas"]["SetAvailability"] | components["schemas"]["Reserve"] | components["schemas"]["CancelReservation"] | components["schemas"]["UpdateFirmware"];
        /** ApiKeyIn */
        ApiKeyIn: {
            role: components["schemas"]["Role"];
            /**
             * Own Role Id
             * @description Which one, if it is `own`.
             */
            own_role_id?: string | null;
            /** Name */
            name: string;
            /**
             * Days
             * @description So long it is valid.
             */
            days: number;
        };
        /** ApiKeyOut */
        ApiKeyOut: {
            role: components["schemas"]["Role"];
            /** @description Which one, if it is `own`. */
            own_role: components["schemas"]["OwnRoleName"] | null;
            /**
             * Permissions
             * @description What it allows, besides seeing the network.
             */
            permissions: components["schemas"]["Permission"][];
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /**
             * Begins
             * @description How the key begins, to tell it from others.
             */
            begins: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Created By
             * @description Null once their account is deleted.
             */
            created_by: string | null;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
            /** Expired */
            expired: boolean;
            /**
             * Last Used At
             * @description To the minute.
             */
            last_used_at: string | null;
        };
        /** Assistant */
        Assistant: {
            /**
             * Set Up
             * @description Whether this server has an AI model at all.
             */
            set_up: boolean;
            /**
             * On
             * @description Whether the organisation wants it.
             */
            on: boolean;
            /**
             * Provider
             * @description Who runs the model. Questions and what is looked up for them go there.
             */
            provider: string | null;
            /** Model */
            model: string | null;
        };
        /** AssistantChoice */
        AssistantChoice: {
            /** On */
            on: boolean;
        };
        /** AuditEntryOut */
        AuditEntryOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * At
             * Format: date-time
             */
            at: string;
            /**
             * Actor
             * @description Their name; null once their account is deleted.
             */
            actor: string | null;
            /**
             * By Key
             * @description Whether it was an API key of this name.
             */
            by_key: boolean;
            action: components["schemas"]["Action"];
            /** Details */
            details: {
                [key: string]: string;
            };
        };
        /**
         * Balance
         * @description Everything on an account so far. Those of a currency add up to zero.
         */
        Balance: {
            currency: components["schemas"]["Currency"];
            /** @description `drivers`: what they still owe. `provider`: what lies with Stripe. `owners`: what is owed to the owners of sites. */
            account: components["schemas"]["chargeweave__ledger__Account"];
            /**
             * Amount
             * @description In hundredths. Above zero is debit, below is credit.
             */
            amount: number;
        };
        /** BatteryIn */
        BatteryIn: {
            /** @description Null if there is none. */
            battery: components["schemas"]["BatterySize"] | null;
        };
        /** BatteryKey */
        BatteryKey: {
            /**
             * Key
             * @description For the controller's settings. It can't be shown again.
             */
            key: string;
        };
        /** BatteryOut */
        BatteryOut: {
            /**
             * Kwh
             * @description How much it holds.
             */
            kwh: number;
            /**
             * Kw
             * @description The most power that it takes or gives, on all three phases.
             */
            kw: number;
            /**
             * Circuit Id
             * Format: uuid
             */
            circuit_id: string;
            /**
             * Has Key
             * @description Whether there is a key for its controller.
             */
            has_key: boolean;
            /**
             * Percent
             * @description How full it is, if it ever reported.
             */
            percent: number | null;
            /**
             * Watts
             * @description What it takes. Below zero when it gives power.
             */
            watts: number | null;
            /** Reported At */
            reported_at: string | null;
        };
        /**
         * BatterySize
         * @description It hangs on this circuit itself, and the meter of the building there doesn't count it.
         */
        BatterySize: {
            /**
             * Kwh
             * @description How much it holds.
             */
            kwh: number;
            /**
             * Kw
             * @description The most power that it takes or gives, on all three phases.
             */
            kw: number;
        };
        /** @enum {string} */
        BillProblem: "card" | "time" | "energy" | "prices" | "total" | "takes_back_nothing" | "twice";
        /** BilledCard */
        BilledCard: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Label */
            label: string;
        };
        /** BothBooks */
        BothBooks: {
            currency: components["schemas"]["Currency"];
            /**
             * Provider
             * @description What lies with Stripe by its own list, in hundredths, less its fees.
             */
            provider: number;
            /**
             * Ledger
             * @description The same by the ledger.
             */
            ledger: number;
        };
        /** Brand */
        Brand: {
            /** Name */
            name: string;
            /** @description Null if none was chosen. */
            colours: components["schemas"]["Colours"] | null;
            logo: components["schemas"]["LogoOut"] | null;
        };
        /** BuildingIn */
        BuildingIn: {
            /** @description The most that everything on this circuit takes from each phase, without the charging stations and without circuits further down. Null if there is nothing. */
            amps: components["schemas"]["Amps"] | null;
        };
        /** BulkIn */
        BulkIn: {
            command: components["schemas"]["ForMany"];
            /** Station Ids */
            station_ids: string[];
        };
        /** BulkOut */
        BulkOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            command: components["schemas"]["ForMany"];
            /**
             * Asked By
             * @description Their name; null once their account is deleted.
             */
            asked_by: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Stopped At
             * @description When someone stopped it half-way.
             */
            stopped_at: string | null;
            /** Finished At */
            finished_at: string | null;
            /**
             * Counts
             * @description How many stations are how far.
             */
            counts: {
                [key: string]: number;
            };
        };
        /** BulkStation */
        BulkStation: {
            /**
             * Station Id
             * Format: uuid
             */
            station_id: string;
            /** Name */
            name: string;
            /** Site */
            site: string;
            status: components["schemas"]["CommandStatus"];
            /**
             * Answer
             * @description The station's own word for it.
             */
            answer: string | null;
        };
        /** BusyHour */
        BusyHour: {
            /**
             * Weekday
             * @description 1 is Monday.
             */
            weekday: number;
            /**
             * Hour
             * @description From 0 to 23, by the clock in Germany.
             */
            hour: number;
            /**
             * Cars
             * @description How many were there at the same time, on average.
             */
            cars: number;
        };
        /** CampaignChange */
        CampaignChange: {
            /**
             * Do
             * @description `try_again` goes on too, and gives those that failed another turn, also once it has finished, unless the model has had a newer campaign. After `stop` it can't go on. Stations that were asked already finish in any case.
             * @enum {string}
             */
            do: "pause" | "go_on" | "try_again" | "stop";
        };
        /** CampaignIn */
        CampaignIn: {
            /**
             * Vendor
             * @description As its stations say it.
             */
            vendor: string;
            /** Model */
            model: string;
            /**
             * Version
             * @description What a station says once it has the new firmware, to the letter.
             */
            version: string;
            /**
             * Address
             * Format: uri
             * @description Where the stations get the file. They have to reach it themselves.
             */
            address: string;
            /**
             * Waves
             * @description How many percent of the stations have had their turn after each wave.
             * @default [
             *       1,
             *       10,
             *       50,
             *       100
             *     ]
             */
            waves: number[];
            /**
             * Wait Hours
             * @description Between two waves, to see whether the stations work well.
             * @default 24
             */
            wait_hours: number;
            /**
             * Most Failures
             * @description With so many failures it pauses by itself.
             * @default 3
             */
            most_failures: number;
        };
        /** CampaignOut */
        CampaignOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Vendor */
            vendor: string;
            /** Model */
            model: string;
            /** Version */
            version: string;
            /** Address */
            address: string;
            /** Waves */
            waves: number[];
            /** Wait Hours */
            wait_hours: number;
            /** Most Failures */
            most_failures: number;
            /**
             * Wave
             * @description The wave that is going on. The first one is 0.
             */
            wave: number;
            /**
             * Next Wave At
             * @description If it waits for the next wave.
             */
            next_wave_at: string | null;
            /**
             * Started By
             * @description Null once their account is deleted.
             */
            started_by: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Paused At */
            paused_at: string | null;
            /** Paused For */
            paused_for: ("person" | "failures") | null;
            /** Stopped At */
            stopped_at: string | null;
            /** Finished At */
            finished_at: string | null;
            /**
             * Counts
             * @description How many stations are how far.
             */
            counts: {
                [key: string]: number;
            };
        };
        /** CancelReservation */
        CancelReservation: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "cancel_reservation";
            /**
             * Reservation Id
             * Format: uuid
             */
            reservation_id: string;
        };
        /** CardChange */
        CardChange: {
            /**
             * Label
             * @description Whose it is, or what for.
             */
            label: string;
            /**
             * Blocked
             * @default false
             */
            blocked: boolean;
            /**
             * Expires At
             * @description Null if it doesn't.
             */
            expires_at?: string | null;
            /**
             * Vehicle Id
             * @description The vehicle it belongs to, if any.
             */
            vehicle_id?: string | null;
            /**
             * At Partners
             * @description Whether it may also charge at the stations of roaming partners, who are told its number for that.
             * @default false
             */
            at_partners: boolean;
        };
        /** CardIn */
        CardIn: {
            /**
             * Label
             * @description Whose it is, or what for.
             */
            label: string;
            /**
             * Blocked
             * @default false
             */
            blocked: boolean;
            /**
             * Expires At
             * @description Null if it doesn't.
             */
            expires_at?: string | null;
            /**
             * Vehicle Id
             * @description The vehicle it belongs to, if any.
             */
            vehicle_id?: string | null;
            /**
             * At Partners
             * @description Whether it may also charge at the stations of roaming partners, who are told its number for that.
             * @default false
             */
            at_partners: boolean;
            /**
             * Number
             * @description As the station reads it from the card.
             */
            number: string;
        };
        /** CardOut */
        CardOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Number */
            number: string;
            /** Label */
            label: string;
            /** Blocked */
            blocked: boolean;
            /** Expires At */
            expires_at: string | null;
            /** Expired */
            expired: boolean;
            /** Vehicle Id */
            vehicle_id: string | null;
            /**
             * Vehicle
             * @description The vehicle's name.
             */
            vehicle: string | null;
            /** At Partners */
            at_partners: boolean;
            /**
             * Contract Ends At
             * @description When the certificate of a car's contract ends. Null for other cards.
             */
            contract_ends_at: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        Cents: number | string;
        /** ChargingSessionOut */
        ChargingSessionOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Station Id
             * Format: uuid
             */
            station_id: string;
            /**
             * Station
             * @description The station's name.
             */
            station: string;
            /** Evse */
            evse: number | null;
            /** Connector */
            connector: number | null;
            /**
             * Card
             * @description The label of the card it was started with, if known.
             */
            card: string | null;
            /**
             * Card Number
             * @description Its number, if the card is not known. Only for owners and operators.
             */
            card_number: string | null;
            /**
             * Vehicle Id
             * @description The vehicle the card belonged to then.
             */
            vehicle_id: string | null;
            /**
             * Vehicle
             * @description The vehicle's name.
             */
            vehicle: string | null;
            /**
             * Person
             * @description Who started it on the website.
             */
            person: string | null;
            /**
             * Partner
             * @description The roaming partner whose driver it is.
             */
            partner: string | null;
            /**
             * Started At
             * Format: date-time
             */
            started_at: string;
            /**
             * Ended At
             * @description Null while it goes on.
             */
            ended_at: string | null;
            /**
             * Stop Reason
             * @description In the words of OCPP, such as EVDisconnected.
             */
            stop_reason: string | null;
            /**
             * Energy Wh
             * @description What the car got so far.
             */
            energy_wh: number | null;
            /**
             * Power W
             * @description The last reading, while it goes on.
             */
            power_w: number | null;
            /**
             * Returned Wh
             * @description What the car gave back so far. It isn't taken off `energy_wh`.
             */
            returned_wh: number;
            /**
             * Returned W
             * @description With how much power it gives something back, while the session goes on.
             */
            returned_w: number | null;
            /**
             * Soc
             * @description How full the car's battery is, in percent.
             */
            soc: number | null;
            /**
             * Doubt
             * @description end_unknown: the next car came, but the station never reported the end. reports_missing: not all of the station's reports have arrived.
             */
            doubt: ("end_unknown" | "reports_missing") | null;
            /** @description Null while it goes on, for a moment after its end, and without prices. */
            cost: components["schemas"]["Money"] | null;
            /** @description Null when it is over, or when the car doesn't wait for cheap electricity. */
            wish: components["schemas"]["WishOut"] | null;
            /**
             * Waits Until
             * @description When it is expected to go on, while it waits for cheap electricity.
             */
            waits_until: string | null;
        };
        /** ChecklistChoice */
        ChecklistChoice: {
            /**
             * Checklist Id
             * Format: uuid
             */
            checklist_id: string;
        };
        /** ChecklistIn */
        ChecklistIn: {
            /** Name */
            name: string;
            /** Steps */
            steps: components["schemas"]["Step"][];
        };
        /** ChecklistOut */
        ChecklistOut: {
            /** Name */
            name: string;
            /** Steps */
            steps: components["schemas"]["Step"][];
            /**
             * Id
             * Format: uuid
             */
            id: string;
        };
        /** Chosen */
        Chosen: {
            /**
             * Price List Id
             * @description Null: what counts anyway.
             */
            price_list_id: string | null;
        };
        /** CircuitChange */
        CircuitChange: {
            /** Name */
            name: string;
            /** @description The most that each phase may carry. */
            amps: components["schemas"]["Amps"];
        };
        /** CircuitIn */
        CircuitIn: {
            /** Name */
            name: string;
            /** @description The most that each phase may carry. */
            amps: components["schemas"]["Amps"];
            /**
             * Parent Id
             * @description The circuit that feeds it. It can't be changed later.
             */
            parent_id?: string | null;
        };
        /** CircuitOut */
        CircuitOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Parent Id */
            parent_id: string | null;
            /** Name */
            name: string;
            /** Amps */
            amps: number;
            /**
             * Building Amps
             * @description The most that everything but charging stations takes from each phase.
             */
            building_amps: number | null;
            /**
             * Has Meter
             * @description Whether there is a key for the building's meter.
             */
            has_meter: boolean;
            /** @description The last reading of the building's meter. */
            measured: components["schemas"]["Measured"] | null;
        };
        /** CircuitPower */
        CircuitPower: {
            /**
             * Circuit Id
             * Format: uuid
             */
            circuit_id: string;
            /**
             * Used
             * @description What L1, L2 and L3 carry, by the last readings: cars, buildings, batteries and all circuits further down.
             */
            used: number[];
            /**
             * Given
             * @description What they could carry if everyone took all they may. Below `used` only when something takes more than it may.
             */
            given: number[];
        };
        /** Format: time */
        Clock: string;
        /** ColourIn */
        ColourIn: {
            /**
             * Colour
             * @description Such as `#0a7d4b`. Null for the usual one.
             */
            colour: string | null;
        };
        /** Colours */
        Colours: {
            /**
             * Fill
             * @description As it was chosen, for areas such as buttons.
             */
            fill: string;
            /**
             * On Fill
             * @description For texts on it: black or white.
             */
            on_fill: string;
            /**
             * Light
             * @description For texts and lines on light pages.
             */
            light: string;
            /**
             * Dark
             * @description For texts and lines on dark pages.
             */
            dark: string;
        };
        /** CommandOut */
        CommandOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            command: components["schemas"]["AnyCommand"];
            status: components["schemas"]["CommandStatus"];
            /**
             * Answer
             * @description The station's own word for it.
             */
            answer: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** @enum {string} */
        CommandStatus: "queued" | "cancelled" | "offline" | "waiting" | "sent" | "accepted" | "scheduled" | "rejected" | "not_supported" | "unanswered";
        /**
         * Confirmation
         * @description One of both.
         */
        Confirmation: {
            /** Password */
            password?: string | null;
            /**
             * Credential
             * @description From a passkey, for options of /me/confirm-options.
             */
            credential?: {
                [key: string]: unknown;
            } | null;
        };
        /** ConnectionOption */
        ConnectionOption: {
            /**
             * Amps
             * @description For charging alone, on each of three phases.
             */
            amps: number;
            /** Kw */
            kw: number;
            /**
             * Short Percent
             * @description Of the cars that charged: those that would leave with less than they would without a limit.
             */
            short_percent: number;
            /**
             * Lacked Kwh
             * @description What they would lack together, in an average week.
             */
            lacked_kwh: number;
        };
        /** ConnectorOut */
        ConnectorOut: {
            /**
             * Evse
             * @description The charging point: it serves one car at a time.
             */
            evse: number;
            /**
             * Connector
             * @description The cable or socket of the charging point.
             */
            connector: number;
            status: components["schemas"]["Status"];
            /** Error */
            error: string | null;
            /**
             * Updated At
             * Format: date-time
             * @description When its status last changed.
             */
            updated_at: string;
        };
        /** ContractIn */
        ContractIn: {
            /**
             * Label
             * @description Whose it is, or what for.
             */
            label: string;
            /**
             * Vehicle Id
             * @description The vehicle it belongs to, if any.
             */
            vehicle_id?: string | null;
        };
        /** ContractOut */
        ContractOut: {
            card: components["schemas"]["CardOut"];
            /**
             * Certificate
             * @description PEM: the car's own, then that of who signed it.
             */
            certificate: string;
            /**
             * Key
             * @description PEM. It is shown only this once, and isn't kept.
             */
            key: string;
            /**
             * Root
             * @description PEM: what the certificate leads up to.
             */
            root: string;
        };
        /** ConversationOut */
        ConversationOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Title
             * @description How the first question begins.
             */
            title: string;
            /**
             * Changed At
             * Format: date-time
             */
            changed_at: string;
        };
        /** ConversationStory */
        ConversationStory: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Title
             * @description How the first question begins.
             */
            title: string;
            /**
             * Changed At
             * Format: date-time
             */
            changed_at: string;
            /** Questions */
            questions: components["schemas"]["QuestionOut"][];
            /**
             * Goes On
             * @description Whether another question can be asked in it. Not if it has become too long, or if the model or the person's permissions have changed since.
             */
            goes_on: boolean;
        };
        /** CostLine */
        CostLine: {
            /**
             * Part
             * @description Which of the prices, counted from 0.
             */
            part: number;
            kind: components["schemas"]["PartKind"];
            /** Price */
            price: number;
            /**
             * Quantity
             * @description Kilowatt-hours, hours, or 1 for the start.
             */
            quantity: number;
            /**
             * Amount
             * @description In hundredths of the currency, with the tax.
             */
            amount: number;
            /**
             * Spans
             * @description When how much of the quantity came together.
             */
            spans: components["schemas"]["CostSpan"][];
        };
        /** CostOut */
        CostOut: {
            currency: components["schemas"]["Currency"];
            /** Lines */
            lines: components["schemas"]["CostLine"][];
            /**
             * Total
             * @description In hundredths of the currency, with the tax.
             */
            total: number;
            /**
             * Tax
             * @description What of that is tax.
             */
            tax: number;
        };
        /** CostSpan */
        CostSpan: {
            /**
             * Begins
             * Format: date-time
             */
            begins: string;
            /**
             * Ends
             * Format: date-time
             */
            ends: string;
            /** Quantity */
            quantity: number;
        };
        Count: number;
        /** @enum {string} */
        Currency: "EUR" | "CHF" | "CZK" | "DKK" | "GBP" | "NOK" | "PLN" | "SEK" | "USD";
        /**
         * Day
         * @description A day of any year.
         */
        Day: {
            /** Month */
            month: number;
            /** Day */
            day: number;
        };
        /** DeliveryOut */
        DeliveryOut: {
            /**
             * Id
             * Format: uuid
             * @description The `webhook-id` of the message, the same with every try.
             */
            id: string;
            /** Type */
            type: components["schemas"]["EventType"] | "webhook.test";
            /** Data */
            data: {
                [key: string]: unknown;
            };
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            state: components["schemas"]["DeliveryState"];
            /** Tries */
            tries: number;
            /** Tried At */
            tried_at: string | null;
            /**
             * Next At
             * @description When it is tried again.
             */
            next_at: string | null;
            /**
             * Status
             * @description What the address answered the last time.
             */
            status: number | null;
            /** @description Why there was no answer. */
            problem: components["schemas"]["Trouble"] | null;
        };
        /** @enum {string} */
        DeliveryState: "waiting" | "delivered" | "failed";
        /** Did */
        Did: {
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** Action */
            action: string;
        };
        /** Difference */
        Difference: {
            currency: components["schemas"]["Currency"];
            /**
             * Provider
             * @description What lies with Stripe by its own list, in hundredths, less its fees.
             */
            provider: number;
            /**
             * Ledger
             * @description The same by the ledger.
             */
            ledger: number;
            /**
             * Payment Id
             * Format: uuid
             */
            payment_id: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Site
             * @description As it was called then, like the station.
             */
            site: string;
            /** Station */
            station: string;
            /**
             * Session Id
             * @description Null if it was deleted.
             */
            session_id: string | null;
            /**
             * Last
             * @description What Stripe booked last for it, such as `charge`, `refund_failure` or `adjustment`. Null if it has nothing.
             */
            last: string | null;
        };
        /** DifferentStation */
        DifferentStation: {
            /**
             * Station Id
             * Format: uuid
             */
            station_id: string;
            /** Name */
            name: string;
            /** Site */
            site: string;
            /** Online */
            online: boolean;
            /** Different */
            different: components["schemas"]["StationSettingOut"][];
        };
        /** DomainOut */
        DomainOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Domain */
            domain: string;
            /** Proven At */
            proven_at: string | null;
            /**
             * Record Name
             * @description Where the DNS has to have the TXT record.
             */
            record_name: string;
            /**
             * Record Text
             * @description What it has to say.
             */
            record_text: string;
        };
        /** Downtime */
        Downtime: {
            state: components["schemas"]["chargeweave__uptime__State"];
            /**
             * Evse
             * @description Null if it was the whole station.
             */
            evse: number | null;
            /** Connector */
            connector: number | null;
            /**
             * Error
             * @description What the station said about it at first.
             */
            error: string | null;
            /**
             * Began At
             * Format: date-time
             */
            began_at: string;
            /** Ended At */
            ended_at: string | null;
        };
        /** Draft */
        Draft: {
            /** Title */
            title: string;
            description: components["schemas"]["Text"];
            kind: components["schemas"]["chargeweave__tickets__Kind"];
            priority: components["schemas"]["Priority"];
        };
        /** Earned */
        Earned: {
            /**
             * Total
             * @description In hundredths, with the tax.
             * @default 0
             */
            total: number;
            /**
             * Tax
             * @default 0
             */
            tax: number;
        };
        /** EarnedIn */
        EarnedIn: {
            /**
             * Total
             * @description In hundredths, with the tax.
             * @default 0
             */
            total: number;
            /**
             * Tax
             * @default 0
             */
            tax: number;
            currency: components["schemas"]["Currency"];
            before: components["schemas"]["Earned"];
            /**
             * Periods
             * @description The same ones as for the sessions.
             */
            periods: components["schemas"]["PeriodEarned"][];
            /**
             * Sites
             * @description What earned most without tax comes first.
             */
            sites: components["schemas"]["SiteEarned"][];
        };
        /** EmailMe */
        EmailMe: {
            /** Email Me */
            email_me: boolean;
        };
        /** EmailOnly */
        EmailOnly: {
            /**
             * Email
             * Format: email
             */
            email: string;
        };
        /** @enum {string} */
        EventType: "session.started" | "session.ended" | "session.billed" | "alarm.raised" | "alarm.closed" | "ticket.added" | "ticket.changed" | "invoice.issued";
        /** Evidence */
        Evidence: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Station Id
             * @description Whose it is.
             */
            station_id?: string | null;
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** From Station */
            from_station: boolean;
            /** Action */
            action: string | null;
            /**
             * Content
             * @description With *** for card numbers, and cut off if it is very long.
             */
            content: string;
            /**
             * Answer
             * @description What the other side said to it.
             */
            answer: string | null;
        };
        /** Example */
        Example: {
            prices: components["schemas"]["Prices-Input"];
            /**
             * Begins At
             * Format: date-time
             * @description By the clock in Germany.
             */
            begins_at: string;
            /** Kwh */
            kwh: number;
            /** Charging Minutes */
            charging_minutes: number;
            /**
             * Idle Minutes
             * @default 0
             */
            idle_minutes: number;
        };
        /** ExceptionalDay */
        ExceptionalDay: {
            /**
             * Day
             * Format: date
             */
            day: string;
            /**
             * Leaves At
             * @description Null: it doesn't leave that day.
             */
            leaves_at: string | null;
        };
        /** @enum {string} */
        Failure: "refused" | "not_supported" | "unanswered" | "download" | "install" | "signature" | "gone" | "old_version";
        /** @enum {string} */
        FieldProblem: "required" | "invalid" | "too_short" | "too_long";
        /** Finding */
        Finding: {
            text: components["schemas"]["Line"];
            /**
             * Message Ids
             * @description The messages of the station that show it, if any do.
             */
            message_ids: string[];
        };
        /** FinishSso */
        FinishSso: {
            /** State */
            state: string;
            /** Code */
            code: string;
            /** Browser Token */
            browser_token: string;
            /**
             * Device Name
             * @default
             */
            device_name: string;
        };
        ForMany: components["schemas"]["Restart"] | components["schemas"]["SetAvailability"];
        /** Forecast */
        Forecast: {
            /**
             * Weeks
             * @description How many whole weeks up to yesterday it could look at.
             */
            weeks: number;
            /**
             * Weeks Needed
             * @description With fewer there is no forecast.
             */
            weeks_needed: number;
            /** @description `mean`: of up to eight weeks, the latest counting most. `last_week`: each hour as a week before, because that was closer. Null if there is no forecast. */
            method?: components["schemas"]["Method"] | null;
            /**
             * Tried On Weeks
             * @description The latest ones, told only what came before them.
             * @default 0
             */
            tried_on_weeks: number;
            /**
             * Mean Off Kwh
             * @description How far off an hour was on average by `mean`.
             */
            mean_off_kwh?: number | null;
            /**
             * Last Week Off Kwh
             * @description The same by `last_week`.
             */
            last_week_off_kwh?: number | null;
            /**
             * Days
             * @description Seven from today, or none without a forecast.
             * @default []
             */
            days: components["schemas"]["ForecastDay"][];
        };
        /** ForecastDay */
        ForecastDay: {
            /**
             * Day
             * Format: date
             */
            day: string;
            /** Kwh */
            kwh: number;
            /**
             * Hours
             * @description The kWh of each hour from 0:00, always 24 of them.
             */
            hours: number[];
        };
        /** GrowthPlan */
        GrowthPlan: {
            /**
             * Days
             * @description So many past days, up to yesterday, were looked at.
             */
            days: number;
            /**
             * Days Needed
             * @description With fewer there is no plan.
             */
            days_needed: number;
            /**
             * Cars
             * @description In an average week of them.
             */
            cars: number;
            /**
             * Cars Then
             * @description In an average week with the growth.
             */
            cars_then: number;
            /**
             * Points Now
             * @description Charging points that the site has.
             */
            points_now: number;
            /**
             * Points Needed
             * @description With them at most 2 % of the cars drive on. Null without a plan.
             */
            points_needed: number | null;
            /**
             * Points
             * @description With so many the connection was worked out.
             */
            points: number | null;
            /** Points Options */
            points_options: components["schemas"]["PointsOption"][];
            /**
             * Peak Kw
             * @description The most at once without a limit.
             */
            peak_kw: number | null;
            /**
             * Amps Needed
             * @description The smallest fuse with which at most 2 % of the cars leave short. Null without a plan, or if even the largest isn't enough.
             */
            amps_needed: number | null;
            /** Connections */
            connections: components["schemas"]["ConnectionOption"][];
        };
        /** GuestPayment */
        GuestPayment: {
            /** @description Of who runs the station. */
            brand: components["schemas"]["Brand"];
            step: components["schemas"]["GuestStep"];
            /** Site */
            site: string;
            /**
             * Address
             * @description Null if the site is gone.
             */
            address: string | null;
            /** Station */
            station: string;
            /** Evse */
            evse: number;
            /**
             * Code
             * @description For the page of the station. Null if it is gone.
             */
            code: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            currency: components["schemas"]["Currency"];
            /**
             * Reserved
             * @description In hundredths, like the other amounts.
             */
            reserved: number;
            /**
             * Captured
             * @description What was taken.
             */
            captured: number;
            /**
             * Refunded
             * @description What was given back of that.
             */
            refunded: number;
            /**
             * Plug In Until
             * @description While it is `starting`.
             */
            plug_in_until: string | null;
            session: components["schemas"]["GuestSession"] | null;
            /**
             * Can Tell Phone
             * @description Whether this server can send messages to the app about this payment.
             */
            can_tell_phone: boolean;
            /**
             * Invoices
             * @description The oldest first.
             */
            invoices: components["schemas"]["InvoiceOut"][];
        };
        /**
         * GuestPoint
         * @description A charging point as a guest sees it.
         */
        GuestPoint: {
            /**
             * Organisation
             * @description Who runs it.
             */
            organisation: string;
            /** @description How that organisation looks. */
            brand: components["schemas"]["Brand"];
            /** Site */
            site: string;
            /** Address */
            address: string;
            /** Station */
            station: string;
            /** Evse */
            evse: number;
            state: components["schemas"]["PointState"];
            /** @description Null if there are none. */
            prices: components["schemas"]["Prices-Output"] | null;
            /**
             * Reserve
             * @description What has to be reserved on the card, in hundredths. Null if guests can't pay.
             */
            reserve: number | null;
        };
        /** GuestSession */
        GuestSession: {
            /**
             * Started At
             * Format: date-time
             */
            started_at: string;
            /** Ended At */
            ended_at: string | null;
            /** Kwh */
            kwh: number;
            /**
             * Power W
             * @description Null once it is over.
             */
            power_w: number | null;
            /**
             * Soc
             * @description How full the car's battery is, in percent.
             */
            soc: number | null;
            /** @description So far, while it goes on. Null without prices. */
            cost: components["schemas"]["CostOut"] | null;
        };
        /**
         * GuestSite
         * @description A site on the map, where guests can pay.
         */
        GuestSite: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Address */
            address: string;
            position: components["schemas"]["Position"];
            /**
             * Points
             * @description How many cars can charge there at once.
             */
            points: number;
            /**
             * Free
             * @description How many of the points are free now.
             */
            free: number;
            /**
             * Kilowatts
             * @description Of its fastest point. Null if nobody said so.
             */
            kilowatts: number | null;
            /** Plugs */
            plugs: components["schemas"]["Plug"][];
        };
        /** GuestSiteDetails */
        GuestSiteDetails: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Organisation
             * @description Who runs it.
             */
            organisation: string;
            /** @description How that organisation looks. */
            brand: components["schemas"]["Brand"];
            /** Name */
            name: string;
            /** Address */
            address: string;
            position: components["schemas"]["Position"] | null;
            /**
             * Reserve
             * @description What has to be reserved on the card, in hundredths.
             */
            reserve: number;
            /** Stations */
            stations: components["schemas"]["GuestStation"][];
        };
        /** GuestSites */
        GuestSites: {
            /**
             * Sites
             * @description Those nearest to the middle first.
             */
            sites: components["schemas"]["GuestSite"][];
            /**
             * More
             * @description Whether there are others in this section of the map.
             */
            more: boolean;
        };
        /** GuestStation */
        GuestStation: {
            /**
             * Code
             * @description Of its pages, with which a guest pays.
             */
            code: string;
            /** Name */
            name: string;
            /**
             * Kilowatts
             * @description Of each point. Null if nobody said so.
             */
            kilowatts: number | null;
            plug: components["schemas"]["Plug"] | null;
            prices: components["schemas"]["Prices-Output"];
            /** Points */
            points: components["schemas"]["PointInList"][];
        };
        /** @enum {string} */
        GuestStep: "paying" | "expired" | "starting" | "charging" | "stopping" | "settling" | "paid" | "not_charged" | "failed";
        /** GuestsIn */
        GuestsIn: {
            /**
             * Reserve
             * @description What guests have to reserve on their card, in whole euros or whatever the prices are in. Null: only cards that are known can charge.
             */
            reserve: number | null;
        };
        /** Health */
        Health: {
            /**
             * Database
             * @enum {string}
             */
            database: "ok" | "unreachable";
        };
        /** Hit */
        Hit: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "station" | "site" | "ticket" | "vehicle" | "card";
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /**
             * About
             * @description The station's site and identity, an address, a ticket's number and place, a plate, or a card number.
             */
            about: string;
        };
        Id: string;
        /** InOrganisationCopy */
        InOrganisationCopy: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            role: components["schemas"]["Role"];
            /** Own Role */
            own_role: string | null;
            /**
             * Member Since
             * Format: date-time
             */
            member_since: string;
            /** Alarm Emails */
            alarm_emails: boolean;
            /**
             * Did
             * @description From the organisation's log.
             */
            did: components["schemas"]["Did"][];
            /** Notes */
            notes: components["schemas"]["Wrote"][];
            /** Answers */
            answers: components["schemas"]["Answered"][];
            /** Photos */
            photos: components["schemas"]["Photographed"][];
            /** Parts */
            parts: components["schemas"]["Moved"][];
            /** Questions */
            questions: components["schemas"]["chargeweave__personal_data__Asked"][];
        };
        /** InvestigationOut */
        InvestigationOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Alarm Id */
            alarm_id: string | null;
            /** Ticket Id */
            ticket_id: string | null;
            report: components["schemas"]["Report"];
            /**
             * Messages
             * @description Those the findings name.
             */
            messages: components["schemas"]["Evidence"][];
            /**
             * Lookups
             * @description All that was looked up.
             */
            lookups: components["schemas"]["Lookup"][];
            /** Model */
            model: string;
            /**
             * Made At
             * Format: date-time
             */
            made_at: string;
            /**
             * Made By
             * @description Who asked for it.
             */
            made_by: string | null;
        };
        /** InvitationOut */
        InvitationOut: {
            role: components["schemas"]["Role"];
            /** @description Which one, if it is `own`. */
            own_role: components["schemas"]["OwnRoleName"] | null;
            /**
             * Permissions
             * @description What it allows, besides seeing the network.
             */
            permissions: components["schemas"]["Permission"][];
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Email */
            email: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
        };
        /** Invite */
        Invite: {
            role: components["schemas"]["Role"];
            /**
             * Own Role Id
             * @description Which one, if it is `own`.
             */
            own_role_id?: string | null;
            /**
             * Email
             * Format: email
             */
            email: string;
        };
        /** InvitedBy */
        InvitedBy: {
            /** Name */
            name: string;
            /**
             * Url
             * @description The partner's address for OCPI versions.
             */
            url: string;
            /** Token */
            token: string;
        };
        /**
         * InvoiceDetailsIO
         * @description Who the invoices are from.
         */
        InvoiceDetailsIO: {
            /**
             * Name
             * @description The full name of the company.
             */
            name: string;
            /** Address */
            address: string;
            /**
             * Tax Number
             * @description The tax number or the VAT identification number.
             */
            tax_number: string;
            /**
             * Prefix
             * @description What the invoice numbers begin with. It doesn't end with a digit, so that no two numbers can look the same.
             */
            prefix: string;
        };
        /** InvoiceOut */
        InvoiceOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Number */
            number: string;
            /**
             * Cancels
             * @description The number of the invoice that it takes back.
             */
            cancels: string | null;
        };
        /** @enum {string} */
        "Kind-Input": "repair" | "maintenance" | "installation";
        /** LedgerTransactionOut */
        LedgerTransactionOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** @description What a session costs, money that was paid or given back, or what the owner of a site gets for a month. */
            kind: components["schemas"]["chargeweave__ledger__Kind"];
            /**
             * Booked At
             * Format: date-time
             */
            booked_at: string;
            /**
             * Charged At
             * Format: date-time
             * @description When the session began, or the month that was settled.
             */
            charged_at: string;
            /**
             * Session Id
             * @description Null for settlements, and if the session was deleted.
             */
            session_id: string | null;
            /**
             * Site
             * @description As it was called then, like the station.
             */
            site: string;
            /**
             * Station
             * @description Null for settlements.
             */
            station: string | null;
            currency: components["schemas"]["Currency"];
            /**
             * Total
             * @description What the driver owes, in hundredths. Below zero if it takes a booking back, and for what was paid.
             */
            total: number;
            /**
             * Revenue
             * @description What of that is left without the tax. Only for sessions.
             */
            revenue: number;
            /** Tax */
            tax: number;
            /**
             * Fee
             * @description What the payment provider kept of what was paid.
             */
            fee: number;
            /**
             * Share
             * @description What the owner of the site gets.
             */
            share: number;
            /**
             * Takes Back
             * @description The booking that this one is the opposite of.
             */
            takes_back: string | null;
            /**
             * Taken Back
             * @description Whether there is an opposite of this one.
             */
            taken_back: boolean;
        };
        Line: string;
        /** @enum {string} */
        Locale: "en" | "de";
        /** LogoOut */
        LogoOut: {
            /**
             * Id
             * Format: uuid
             * @description Another one with each new logo.
             */
            id: string;
            /** Width */
            width: number;
            /** Height */
            height: number;
            /**
             * On Dark
             * @description Whether it needs something dark behind it to be seen.
             */
            on_dark: boolean;
        };
        /** Lookup */
        Lookup: {
            /**
             * Operation
             * @description The operation of this API, such as getUsage.
             */
            operation: string;
            /**
             * Arguments
             * @description What it was asked with.
             */
            arguments: {
                [key: string]: unknown;
            };
        };
        /** MaintenanceOut */
        MaintenanceOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Site Id
             * Format: uuid
             */
            site_id: string;
            /** Site */
            site: string;
            /** Station Id */
            station_id: string | null;
            /** Station */
            station: string | null;
            /**
             * Begins At
             * Format: date-time
             */
            begins_at: string;
            /**
             * Ends At
             * Format: date-time
             */
            ends_at: string;
            /** Reason */
            reason: string;
        };
        /** Me */
        Me: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            locale: components["schemas"]["Locale"];
            /** Email */
            email: string;
        };
        /** Measured */
        Measured: {
            /**
             * At
             * Format: date-time
             */
            at: string;
            /**
             * Amps
             * @description From L1, L2 and L3.
             */
            amps: number[];
        };
        /** MeasurementIn */
        MeasurementIn: {
            /**
             * Amps
             * @description What the building takes from L1, L2 and L3 right now, without the charging stations and without circuits further down. Less than 0 when it feeds power back.
             */
            amps: components["schemas"]["ReadAmps"][];
        };
        /** MemberOut */
        MemberOut: {
            role: components["schemas"]["Role"];
            /** @description Which one, if it is `own`. */
            own_role: components["schemas"]["OwnRoleName"] | null;
            /**
             * Permissions
             * @description What it allows, besides seeing the network.
             */
            permissions: components["schemas"]["Permission"][];
            /**
             * User Id
             * Format: uuid
             */
            user_id: string;
            /** Name */
            name: string;
            /** Email */
            email: string;
        };
        /** MessageOut */
        MessageOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * At
             * Format: date-time
             * @description When the gateway got or sent it, by the server's clock.
             */
            at: string;
            /** From Station */
            from_station: boolean;
            /**
             * Action
             * @description Null if it isn't a valid OCPP message.
             */
            action: string | null;
            /**
             * Content
             * @description Exactly as it was sent, but with *** for card numbers if a technician asks.
             */
            content: string;
            /** @description What the other side said to it. */
            answer: components["schemas"]["AnswerOut"] | null;
        };
        /** MeterKey */
        MeterKey: {
            /**
             * Key
             * @description For the meter's settings. It can't be shown again.
             */
            key: string;
        };
        /** @enum {string} */
        Method: "mean" | "last_week";
        /** ModelOut */
        ModelOut: {
            /** Vendor */
            vendor: string;
            /** Model */
            model: string;
            /** Versions */
            versions: components["schemas"]["VersionCount"][];
        };
        /** ModelSettingOut */
        ModelSettingOut: {
            /** Name */
            name: string;
            /** Value */
            value: string;
            /**
             * As Wanted
             * @description So many stations have this value.
             */
            as_wanted: number;
            /** Different */
            different: number;
            /**
             * Unknown
             * @description So many don't have such a setting.
             */
            unknown: number;
            /**
             * Not Read
             * @description So many haven't been asked yet.
             */
            not_read: number;
            /**
             * Others
             * @description The most frequent other values, at most five.
             */
            others: components["schemas"]["SaidValue"][];
        };
        /** ModelSettingsIn */
        ModelSettingsIn: {
            /**
             * Vendor
             * @description As its stations say it.
             */
            vendor: string;
            /** Model */
            model: string;
            /**
             * Settings
             * @description All of them. Those that are left out aren't looked after any more.
             */
            settings: components["schemas"]["SettingIn"][];
        };
        /** ModelSettingsOut */
        ModelSettingsOut: {
            /** Vendor */
            vendor: string;
            /** Model */
            model: string;
            /** Stations */
            stations: number;
            /** Ocpp Versions */
            ocpp_versions: string[];
            /** Settings */
            settings: components["schemas"]["ModelSettingOut"][];
        };
        /** Money */
        Money: {
            currency: components["schemas"]["Currency"];
            /**
             * Amount
             * @description In hundredths of the currency, with the tax.
             */
            amount: number;
        };
        /**
         * Moved
         * @description Spare parts.
         */
        Moved: {
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** Kind */
            kind: string;
            /** Change */
            change: number;
            /** Note */
            note: string | null;
        };
        /** MovementOut */
        MovementOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * At
             * Format: date-time
             */
            at: string;
            /**
             * By
             * @description Null if the person has no account any more.
             */
            by: string | null;
            kind: components["schemas"]["chargeweave__parts__Kind"];
            /**
             * Part Id
             * Format: uuid
             */
            part_id: string;
            /** Part */
            part: string;
            /** Place */
            place: string;
            /** To Place */
            to_place: string | null;
            /**
             * Change
             * @description At the place. A move adds the same number to the other one.
             */
            change: number;
            /** Ticket Id */
            ticket_id: string | null;
            /** Ticket Number */
            ticket_number: number | null;
            /** Note */
            note: string | null;
        };
        /** NewApiKey */
        NewApiKey: {
            role: components["schemas"]["Role"];
            /** @description Which one, if it is `own`. */
            own_role: components["schemas"]["OwnRoleName"] | null;
            /**
             * Permissions
             * @description What it allows, besides seeing the network.
             */
            permissions: components["schemas"]["Permission"][];
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /**
             * Begins
             * @description How the key begins, to tell it from others.
             */
            begins: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Created By
             * @description Null once their account is deleted.
             */
            created_by: string | null;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
            /** Expired */
            expired: boolean;
            /**
             * Last Used At
             * @description To the minute.
             */
            last_used_at: string | null;
            /**
             * Key
             * @description Only shown now. The server keeps no more than a hash.
             */
            key: string;
        };
        /** NewDomain */
        NewDomain: {
            /**
             * Domain
             * @description What comes after the @ in people's addresses.
             */
            domain: string;
        };
        /** NewInvestigation */
        NewInvestigation: {
            /** Alarm Id */
            alarm_id?: string | null;
            /** Ticket Id */
            ticket_id?: string | null;
            /** @default en */
            language: components["schemas"]["Locale"];
        };
        /** NewMaintenance */
        NewMaintenance: {
            /**
             * Site Id
             * @description If it is for the site as a whole.
             */
            site_id?: string | null;
            /** Station Id */
            station_id?: string | null;
            /**
             * Begins At
             * @description Not in the past. Null: now.
             */
            begins_at?: string | null;
            /**
             * Ends At
             * Format: date-time
             */
            ends_at: string;
            /** Reason */
            reason: string;
        };
        /** NewMovement */
        NewMovement: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "arrived" | "moved" | "removed" | "counted";
            /**
             * Part Id
             * Format: uuid
             */
            part_id: string;
            /**
             * Place Id
             * Format: uuid
             */
            place_id: string;
            /**
             * To Place Id
             * @description Only of a move.
             */
            to_place_id?: string | null;
            /**
             * Count
             * @description How many. If counted: how many there are now.
             */
            count: number;
            /** Note */
            note?: string | null;
        };
        /** NewPartner */
        NewPartner: {
            /** Name */
            name: string;
        };
        /** NewPasskey */
        NewPasskey: {
            /**
             * Credential
             * @description What toJSON of the browser's credential gives.
             */
            credential: {
                [key: string]: unknown;
            };
            /**
             * Name
             * @description Such as Work laptop.
             */
            name: string;
        };
        /** NewPeopleOut */
        NewPeopleOut: {
            role: components["schemas"]["Role"];
            /** @description Which one, if it is `own`. */
            own_role: components["schemas"]["OwnRoleName"] | null;
        };
        /** NewQuestion */
        NewQuestion: {
            /** Question */
            question: string;
            /**
             * Conversation Id
             * @description To go on with a conversation. Without it, a new one begins.
             */
            conversation_id?: string | null;
        };
        /** NewRoamingParty */
        NewRoamingParty: {
            /**
             * Country
             * @description As in ISO 3166, such as DE.
             */
            country: string;
            /**
             * Party
             * @description Three letters or digits, such as NLD.
             */
            party: string;
        };
        /** NewScimToken */
        NewScimToken: {
            /**
             * Token
             * @description Only shown now. The server keeps no more than a hash.
             */
            token: string;
        };
        /** NewStation */
        NewStation: {
            /**
             * Password
             * @description For the charger's settings. It can't be shown again.
             */
            password: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Site Id
             * Format: uuid
             */
            site_id: string;
            /** Name */
            name: string;
            /** Identity */
            identity: string;
            /** Online */
            online: boolean;
            /** Last Seen At */
            last_seen_at: string | null;
            /** Ocpp Version */
            ocpp_version: string | null;
            /** Vendor */
            vendor: string | null;
            /** Model */
            model: string | null;
            /** Serial Number */
            serial_number: string | null;
            /** Firmware Version */
            firmware_version: string | null;
            /** @description Of the station as a whole, if it reports one. */
            status: components["schemas"]["Status"] | null;
            /** Error */
            error: string | null;
            /**
             * Keeps Cards
             * @description Whether it has the organisation's current cards itself, so that they can charge without a connection.
             */
            keeps_cards: boolean;
            /** @description Null while it hangs on no circuit. */
            wiring: components["schemas"]["Wiring"] | null;
            /** @description Where it is on the plan of the site, if it is there. */
            spot: components["schemas"]["Spot"] | null;
            /** @description Null as long as nobody has said so. */
            outlet: components["schemas"]["Outlet"] | null;
            /**
             * Guest Code
             * @description What the addresses of its pages for guests contain.
             */
            guest_code: string;
            /** Connectors */
            connectors: components["schemas"]["ConnectorOut"][];
        };
        /** NewTicket */
        NewTicket: {
            /** Title */
            title: string;
            description?: components["schemas"]["Text"] | null;
            /** @default repair */
            kind: components["schemas"]["Kind-Input"];
            /** @default normal */
            priority: components["schemas"]["Priority"];
            /** Due On */
            due_on?: string | null;
            /**
             * Assigned To
             * @description A member who isn't a viewer.
             */
            assigned_to?: string | null;
            /**
             * Site Id
             * @description If it is about a site as a whole.
             */
            site_id?: string | null;
            /** Station Id */
            station_id?: string | null;
            /**
             * Alarm Id
             * @description Then it is about the station or site of the alarm, and takes it.
             */
            alarm_id?: string | null;
            /**
             * Checklist Id
             * @description The ticket gets a copy of it.
             */
            checklist_id?: string | null;
        };
        /** NewWebhook */
        NewWebhook: {
            /**
             * Url
             * @description Begins with https:// and can be reached from everywhere.
             */
            url: string;
            /** Events */
            events: components["schemas"]["EventType"][];
        };
        Number: number;
        /**
         * OidcProviderIn
         * @description OpenID Connect.
         */
        OidcProviderIn: {
            /** @description The role of people who come for the first time without an invitation, never owner. Without one they aren't let in. */
            new_people?: components["schemas"]["RoleChoice"] | null;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "oidc";
            /** @description Its address, to which `/.well-known/openid-configuration` is added. */
            issuer: components["schemas"]["_Address"];
            /** Client Id */
            client_id: string;
            /**
             * Client Secret
             * @description Left out, it stays as it is, if the other two do too.
             */
            client_secret?: string | null;
        };
        /** Order */
        Order: {
            /**
             * Watts
             * @description The most that it may take from now on, or give if below zero. When it gives more than the site uses, it should give less, so that nothing is fed into the grid.
             */
            watts: number;
            /**
             * Seconds
             * @description After so long without a new answer it has to stop.
             */
            seconds: number;
        };
        /**
         * OrganisationChange
         * @description What is left out stays as it is.
         */
        OrganisationChange: {
            /** Name */
            name?: string | null;
            /** Accept Unknown Cards */
            accept_unknown_cards?: boolean | null;
            /**
             * Forget Drivers After
             * @description In months. `null` is never.
             */
            forget_drivers_after?: number | null;
        };
        /** OrganisationName */
        OrganisationName: {
            /** Name */
            name: string;
        };
        /** OrganisationOut */
        OrganisationOut: {
            role: components["schemas"]["Role"];
            /** @description Which one, if it is `own`. */
            own_role: components["schemas"]["OwnRoleName"] | null;
            /**
             * Permissions
             * @description What it allows, besides seeing the network.
             */
            permissions: components["schemas"]["Permission"][];
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /**
             * Accept Unknown Cards
             * @description Whether every card may charge, or only those that were added.
             */
            accept_unknown_cards: boolean;
            /**
             * Forget Drivers After
             * @description After so many months, sessions no longer say which card or vehicle it was. `null` is never.
             */
            forget_drivers_after: number | null;
            /**
             * Roaming
             * @description Whether it has said who it is to roaming partners.
             */
            roaming: boolean;
            /**
             * Needs Sso
             * @description Whether the person has to sign in with its single sign-on to get in.
             * @default false
             */
            needs_sso: boolean;
        };
        /**
         * Outlet
         * @description What the charging points of a station have for cars.
         */
        Outlet: {
            /**
             * Kilowatts
             * @description The most that each gives, to one decimal.
             */
            kilowatts: number;
            /**
             * Plug
             * @enum {string}
             */
            plug: "type_2" | "ccs" | "chademo";
        };
        /** OutletIn */
        OutletIn: {
            outlet: components["schemas"]["Outlet"] | null;
        };
        /** OwnRoleIn */
        OwnRoleIn: {
            /** Name */
            name: string;
            /**
             * Permissions
             * @description Those that others need, such as `business.see`, are added.
             */
            permissions: components["schemas"]["Permission"][];
        };
        /** OwnRoleName */
        OwnRoleName: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
        };
        /**
         * Part
         * @description One price. Of several of a kind, the first that counts at a moment is taken.
         */
        "Part-Input": {
            /** @description `start`: once. `energy`: for a kWh. `charging`: for an hour in which the car charges. `idle`: for an hour in which it only stands there. */
            kind: components["schemas"]["PartKind"];
            /** Price */
            price: number | string;
            /** @default {} */
            times: components["schemas"]["Times"];
        };
        /**
         * Part
         * @description One price. Of several of a kind, the first that counts at a moment is taken.
         */
        "Part-Output": {
            /** @description `start`: once. `energy`: for a kWh. `charging`: for an hour in which the car charges. `idle`: for an hour in which it only stands there. */
            kind: components["schemas"]["PartKind"];
            /** Price */
            price: string;
            /** @default {} */
            times: components["schemas"]["Times"];
        };
        /** PartIn */
        PartIn: {
            /** Name */
            name: string;
            /**
             * Number
             * @description The manufacturer's number for it.
             */
            number?: string | null;
            /**
             * Few
             * @description With this many or fewer left in all, it is running out. Null: never.
             */
            few?: number | null;
        };
        /** @enum {string} */
        PartKind: "start" | "energy" | "charging" | "idle";
        /** PartOut */
        PartOut: {
            /** Name */
            name: string;
            /**
             * Number
             * @description The manufacturer's number for it.
             */
            number?: string | null;
            /**
             * Few
             * @description With this many or fewer left in all, it is running out. Null: never.
             */
            few?: number | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Count
             * @description In all places together.
             */
            count: number;
            /** Running Out */
            running_out: boolean;
            /**
             * Stock
             * @description Only places where there are some, or below zero.
             */
            stock: components["schemas"]["PartStock"][];
        };
        /** PartStock */
        PartStock: {
            /**
             * Place Id
             * Format: uuid
             */
            place_id: string;
            /**
             * Count
             * @description Below zero if tickets used more than there should have been. Then count again.
             */
            count: number;
        };
        /** PartUse */
        PartUse: {
            /**
             * Part Id
             * Format: uuid
             */
            part_id: string;
            /**
             * Place Id
             * Format: uuid
             * @description Where it was taken from.
             */
            place_id: string;
            /** @default 1 */
            count: components["schemas"]["Count"];
        };
        /** PartnerBillOut */
        PartnerBillOut: {
            /**
             * Partner Id
             * @description None once the partner is deleted.
             */
            partner_id: string | null;
            /** Partner */
            partner: string;
            /** Country Code */
            country_code: string;
            /** Party Id */
            party_id: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Number */
            number: string;
            place: components["schemas"]["PartnerPlace"];
            /**
             * Started At
             * Format: date-time
             */
            started_at: string;
            /**
             * Ended At
             * Format: date-time
             */
            ended_at: string;
            /** Kwh */
            kwh: string;
            card: components["schemas"]["BilledCard"] | null;
            /** Currency */
            currency: string;
            /** Net */
            net: string;
            /** Gross */
            gross: string | null;
            /**
             * Problems
             * @description `twice` is on each bill for a session that an earlier one is for already.
             */
            problems: components["schemas"]["BillProblem"][];
            /**
             * Expected Net
             * @description What it should be by the prices in it.
             */
            expected_net: string | null;
            /** @description Why that can't be said. */
            unchecked: components["schemas"]["Why"] | null;
            /**
             * Takes Back
             * @description The number of the bill that this one cancels.
             */
            takes_back: string | null;
            /** Taken Back */
            taken_back: boolean;
        };
        PartnerCommandIn: components["schemas"]["StartThere"] | components["schemas"]["StopThere"];
        /** PartnerCommandOut */
        PartnerCommandOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            command: components["schemas"]["PartnerCommandIn"];
            /** @description `unanswered` doesn't mean that nothing happened, only that we weren't told. */
            status: components["schemas"]["PartnerCommandStatus"];
            /**
             * Answer
             * @description OCPI's word for what the partner or its station said.
             */
            answer: string | null;
            /**
             * Message
             * @description What the partner said about it.
             */
            message: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** @enum {string} */
        PartnerCommandStatus: "waiting" | "done" | "refused" | "unanswered";
        /** PartnerConnector */
        PartnerConnector: {
            /** Id */
            id: string;
            /**
             * Plug
             * @description Our word for it, or OCPI's if we have none.
             */
            plug: string;
            /** Kilowatts */
            kilowatts: string;
            /** Tariff Ids */
            tariff_ids: string[];
        };
        /** PartnerInvitation */
        PartnerInvitation: {
            partner: components["schemas"]["PartnerOut"];
            /**
             * Url
             * @description Where the partner begins.
             */
            url: string;
            /**
             * Token
             * @description Only shown now. Good for one registration.
             */
            token: string;
        };
        /** PartnerOut */
        PartnerOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            state: components["schemas"]["PartnerState"];
            /** Roles */
            roles: components["schemas"]["PartnerRole"][];
            /**
             * Version
             * @description Of OCPI.
             */
            version: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Connected At */
            connected_at: string | null;
            /**
             * Reachable
             * @description False if it couldn't be told lately what changed. It is told once it can.
             */
            reachable: boolean;
        };
        /** PartnerPlace */
        PartnerPlace: {
            /** Name */
            name: string | null;
            /** Address */
            address: string;
            /** Postal Code */
            postal_code: string | null;
            /** City */
            city: string;
            /**
             * Country
             * @description Three letters.
             */
            country: string;
        };
        /** PartnerPoint */
        PartnerPoint: {
            /** Uid */
            uid: string;
            /**
             * Number
             * @description What stands on the station.
             */
            number: string | null;
            state: components["schemas"]["PartnerPointState"];
            /** Connectors */
            connectors: components["schemas"]["PartnerConnector"][];
        };
        /** @enum {string} */
        PartnerPointState: "free" | "taken" | "out_of_order" | "unknown";
        /** PartnerPrice */
        PartnerPrice: {
            kind: components["schemas"]["PriceKind"];
            /**
             * Net
             * @description For a kWh or an hour, or once.
             */
            net: string | null;
            /**
             * Gross
             * @description One of them is none if the tax isn't known.
             */
            gross: string | null;
            /** @description When it counts. The first that fits does. */
            limits: components["schemas"]["Restrictions"] | null;
        };
        /** PartnerRole */
        PartnerRole: {
            /**
             * Role
             * @description Such as CPO, who has stations, or EMSP, who has drivers.
             */
            role: string;
            /** Country Code */
            country_code: string;
            /** Party Id */
            party_id: string;
            /** Name */
            name: string;
        };
        /** PartnerSessionOut */
        PartnerSessionOut: {
            /**
             * Partner Id
             * @description None once the partner is deleted.
             */
            partner_id: string | null;
            /** Partner */
            partner: string;
            /** Country Code */
            country_code: string;
            /** Party Id */
            party_id: string;
            /** Id */
            id: string;
            /** @description None if the partner hasn't told us of it. */
            place: components["schemas"]["PartnerPlace"] | null;
            /**
             * Started At
             * Format: date-time
             */
            started_at: string;
            /** Ended At */
            ended_at: string | null;
            /** Goes On */
            goes_on: boolean;
            /** Kwh */
            kwh: string;
            card: components["schemas"]["BilledCard"] | null;
            /** Currency */
            currency: string;
            /**
             * Net
             * @description So far, if the partner says it.
             */
            net: string | null;
        };
        /** PartnerSite */
        PartnerSite: {
            /** Name */
            name: string | null;
            /** Address */
            address: string;
            /** Postal Code */
            postal_code: string | null;
            /** City */
            city: string;
            /**
             * Country
             * @description Three letters.
             */
            country: string;
            /**
             * Partner Id
             * @description None once the partner is deleted.
             */
            partner_id: string | null;
            /** Partner */
            partner: string;
            /** Country Code */
            country_code: string;
            /** Party Id */
            party_id: string;
            /** Id */
            id: string;
            /** Points */
            points: number;
            /** Free */
            free: number;
        };
        /** PartnerSiteDetails */
        PartnerSiteDetails: {
            /** Name */
            name: string | null;
            /** Address */
            address: string;
            /** Postal Code */
            postal_code: string | null;
            /** City */
            city: string;
            /**
             * Country
             * @description Three letters.
             */
            country: string;
            /**
             * Partner Id
             * @description None once the partner is deleted.
             */
            partner_id: string | null;
            /** Partner */
            partner: string;
            /** Country Code */
            country_code: string;
            /** Party Id */
            party_id: string;
            /** Id */
            id: string;
            /** Points */
            points: number;
            /** Free */
            free: number;
            /** Latitude */
            latitude: number;
            /** Longitude */
            longitude: number;
            /** Time Zone */
            time_zone: string;
            /** Charging Points */
            charging_points: components["schemas"]["PartnerPoint"][];
            /** Tariffs */
            tariffs: components["schemas"]["PartnerTariff"][];
        };
        /** @enum {string} */
        PartnerState: "invited" | "connecting" | "connected" | "ended";
        /** PartnerTariff */
        PartnerTariff: {
            /** Id */
            id: string;
            /** Currency */
            currency: string;
            /**
             * Texts
             * @description The partner's own words, by language.
             */
            texts: {
                [key: string]: string;
            };
            /** Prices */
            prices: components["schemas"]["PartnerPrice"][];
            /** Least Net */
            least_net: string | null;
            /** Most Net */
            most_net: string | null;
        };
        /** PasskeyCopy */
        PasskeyCopy: {
            /** Name */
            name: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Last Used At */
            last_used_at: string | null;
        };
        /** PasskeyOut */
        PasskeyOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Last Used At */
            last_used_at: string | null;
        };
        /** PasskeySignIn */
        PasskeySignIn: {
            /**
             * Credential
             * @description What toJSON of the browser's credential gives.
             */
            credential: {
                [key: string]: unknown;
            };
            /**
             * Device Name
             * @default
             */
            device_name: string;
        };
        /** PayIn */
        PayIn: {
            /**
             * Language
             * @description For the invoice, too.
             * @enum {string}
             */
            language: "en" | "de";
            /**
             * Bill To
             * @description A name and address for the invoice, if the guest needs that.
             */
            bill_to?: string | null;
            /**
             * App
             * @description Paid from the app. The website then shows the way back to it.
             * @default false
             */
            app: boolean;
        };
        /** PayOut */
        PayOut: {
            /**
             * Url
             * @description Where the guest pays.
             */
            url: string;
            /**
             * Token
             * @description Stands for the payment from now on. Whoever has it can stop the car.
             */
            token: string;
        };
        /** PaymentOut */
        PaymentOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** @description `open`: the guest hasn't paid yet. `failed`: nothing could be taken. */
            state: components["schemas"]["PaymentState"];
            /**
             * Site
             * @description As it was called then, like the station.
             */
            site: string;
            /** Station */
            station: string;
            /** Evse */
            evse: number;
            /**
             * Session Id
             * @description Null before it begins, or if it was deleted.
             */
            session_id: string | null;
            currency: components["schemas"]["Currency"];
            /**
             * Reserved
             * @description In hundredths, like all amounts.
             */
            reserved: number;
            /**
             * Captured
             * @description What was taken of it.
             */
            captured: number;
            /**
             * Refunded
             * @description What was given back of that.
             */
            refunded: number;
            /**
             * Fee
             * @description What the payment provider kept.
             */
            fee: number;
            /**
             * Invoices
             * @description The oldest first.
             */
            invoices: components["schemas"]["InvoiceOut"][];
            /**
             * Problem
             * @description What went wrong last, in the provider's words.
             */
            problem: string | null;
        };
        /** @enum {string} */
        PaymentState: "open" | "expired" | "reserved" | "released" | "captured" | "failed";
        /** PeriodEarned */
        PeriodEarned: {
            /**
             * Total
             * @description In hundredths, with the tax.
             * @default 0
             */
            total: number;
            /**
             * Tax
             * @default 0
             */
            tax: number;
            /**
             * Begins On
             * Format: date
             */
            begins_on: string;
        };
        /** PeriodUsage */
        PeriodUsage: {
            /**
             * Sessions
             * @description Those that began then.
             * @default 0
             */
            sessions: number;
            /**
             * Energy Wh
             * @description What their cars got, also after that time.
             * @default 0
             */
            energy_wh: number;
            /**
             * Returned Wh
             * @description What they gave back. It isn't taken off the rest.
             * @default 0
             */
            returned_wh: number;
            /**
             * Connected Seconds
             * @description How long their cars were there.
             * @default 0
             */
            connected_seconds: number;
            /**
             * Begins On
             * Format: date
             * @description Its first day in the report.
             */
            begins_on: string;
        };
        /** @enum {string} */
        Permission: "business.see" | "tickets.work" | "stations.operate" | "network.manage" | "firmware.manage" | "fleet.manage" | "prices.manage" | "upkeep.manage" | "billing.manage" | "partners.manage" | "organisation.manage" | "integrations.manage" | "members.manage" | "audit.see";
        /**
         * PersonalData
         * @description Everything that is stored about a person and their work.
         */
        PersonalData: {
            account: components["schemas"]["chargeweave__personal_data__Account"];
            /** Sign Ins */
            sign_ins: components["schemas"]["SignInCopy"][];
            /** Passkeys */
            passkeys: components["schemas"]["PasskeyCopy"][];
            /** Organisations */
            organisations: components["schemas"]["InOrganisationCopy"][];
        };
        /** @enum {string} */
        Phases: "L1L2L3" | "L2L3L1" | "L3L1L2" | "L1L3L2" | "L2L1L3" | "L3L2L1" | "L1" | "L2" | "L3";
        /** PhoneIn */
        PhoneIn: {
            /**
             * Phone
             * @description Firebase's name for the app on that phone. Null: tell it nothing.
             */
            phone: string | null;
        };
        /** Photographed */
        Photographed: {
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** Ticket */
            ticket: number;
        };
        /** PlaceIn */
        PlaceIn: {
            /**
             * Name
             * @description Such as a store or a van.
             */
            name: string;
        };
        /** PlaceOut */
        PlaceOut: {
            /**
             * Name
             * @description Such as a store or a van.
             */
            name: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
        };
        /** Placed */
        Placed: {
            /** Column */
            column: number;
            /** Row */
            row: number;
            /**
             * Station Id
             * Format: uuid
             */
            station_id: string;
        };
        /** @enum {string} */
        Plug: "type_2" | "ccs" | "chademo";
        /** PlugAndCharge */
        PlugAndCharge: {
            /** @description Null while it is turned off. */
            root: components["schemas"]["RootOut"] | null;
            /**
             * Stations
             * @description Those that speak OCPP 2.0.1 or 2.1 and have been asked.
             */
            stations: components["schemas"]["StationCertificateOut"][];
        };
        /** PointInList */
        PointInList: {
            /** Evse */
            evse: number;
            state: components["schemas"]["PointState"];
        };
        /** PointPower */
        PointPower: {
            /**
             * Station Id
             * Format: uuid
             */
            station_id: string;
            /** Evse */
            evse: number;
            /** @description `asked`: it hasn't agreed to a limit yet. `waits`: its car gets its turn later. `saves`: its car waits for cheaper electricity. `gives`: its car gives something back. `refuses` and `ignores`: it doesn't keep limits, so it counts with all it can take. */
            state: components["schemas"]["chargeweave__power__State"];
            /**
             * Limit
             * @description The amps it may take from each phase. Null without a limit it agreed to.
             */
            limit: number | null;
            /**
             * In Use
             * @description Whether a car is there.
             */
            in_use: boolean;
            /**
             * Amps
             * @description What its car takes from the circuit's L1, L2 and L3. Below zero when it gives something back. Null without a car, or if the station doesn't say.
             */
            amps: number[] | null;
        };
        /** @enum {string} */
        PointState: "free" | "in_use" | "out_of_order" | "offline";
        /** PointUptime */
        PointUptime: {
            /** Up Seconds */
            up_seconds: number;
            /** Down Seconds */
            down_seconds: number;
            /**
             * Maintenance Seconds
             * @description Down while maintenance was planned. Counts neither as up nor as down.
             */
            maintenance_seconds: number;
            /**
             * Percent
             * @description Up, of the time that was up or down. Always rounded down, so 100 means all of it. Null if nothing was measured.
             */
            percent: string | null;
            /**
             * Station Id
             * Format: uuid
             */
            station_id: string;
            /** Station */
            station: string;
            /** Evse */
            evse: number;
            /**
             * Since
             * Format: date-time
             * @description It is measured from here on, in this month.
             */
            since: string;
        };
        /**
         * Points
         * @description Charging points of connected stations by what they do, and stations that aren't connected.
         */
        Points: {
            /**
             * Free
             * @default 0
             */
            free: number;
            /**
             * Charging
             * @default 0
             */
            charging: number;
            /**
             * Busy
             * @description In use, but no energy flows.
             * @default 0
             */
            busy: number;
            /**
             * Out Of Order
             * @default 0
             */
            out_of_order: number;
            /**
             * Offline
             * @description Stations, not charging points.
             * @default 0
             */
            offline: number;
        };
        /** PointsOption */
        PointsOption: {
            /** Points */
            points: number;
            /**
             * Turned Away Percent
             * @description Of all cars: those that wouldn't wait so long.
             */
            turned_away_percent: number;
            /**
             * Waited Percent
             * @description Of all cars: those that waited and then charged.
             */
            waited_percent: number;
            /**
             * Mean Wait Minutes
             * @description Of those that waited.
             */
            mean_wait_minutes: number;
        };
        /** Position */
        Position: {
            /** Latitude */
            latitude: number;
            /** Longitude */
            longitude: number;
        };
        /**
         * PowerReasonOut
         * @description What the car could take for some time, and what kept it from getting more.
         */
        PowerReasonOut: {
            /**
             * Since
             * Format: date-time
             */
            since: string;
            /**
             * Until
             * @description Null while it is so.
             */
            until: string | null;
            /** @description `station`: it gives no more. `car`: it takes no more. `price`: so much is enough to get what it needs while electricity is cheap, with 0 it waits. `circuit`: one is full. `turn`: other cars charge first. `uncontrolled`: the station doesn't keep limits or can't be asked. `free`: it isn't on any circuit. */
            reason: components["schemas"]["Reason"];
            /**
             * Least Amps
             * @description The least of what it could take from each phase in that time. Null if nobody limits it.
             */
            least_amps: number | null;
            /** Most Amps */
            most_amps: number | null;
            /**
             * Phases
             * @description How many phases the car uses, as far as it has shown.
             */
            phases: number;
            /**
             * Circuit
             * @description The one that is full, for `circuit` and `turn`.
             */
            circuit: string | null;
            /**
             * Cars
             * @description How many cars charge on it, at the end of that time.
             */
            cars: number;
            /**
             * Others
             * @description The amps that everything else on it counts with.
             */
            others: number;
            /**
             * Comes First
             * @description Whether it got power before others, because it would have left without enough.
             */
            comes_first: boolean;
            /**
             * First
             * @description How many of the cars on it came before this one for that.
             */
            first: number;
        };
        /** Price */
        Price: {
            /**
             * Starts At
             * Format: date-time
             * @description When its quarter of an hour begins.
             */
            starts_at: string;
            /** Euros Per Mwh */
            euros_per_mwh: number;
        };
        /** @enum {string} */
        PriceKind: "energy" | "charging_time" | "parking_time" | "flat";
        /** PriceListIn */
        PriceListIn: {
            /** Name */
            name: string;
            /** @description They count from now on. */
            prices: components["schemas"]["Prices-Input"];
        };
        /** PriceListName */
        PriceListName: {
            /** Name */
            name: string;
        };
        /** PriceListOut */
        PriceListOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /**
             * Usual
             * @description It counts wherever no other one is chosen.
             */
            usual: boolean;
            /**
             * Sites
             * @description Those that have chosen it.
             */
            sites: components["schemas"]["UsedAt"][];
            /**
             * Stations
             * @description Those that have, whatever their site has.
             */
            stations: components["schemas"]["UsedAt"][];
            /**
             * Versions
             * @description The newest first.
             */
            versions: components["schemas"]["PriceListVersionOut"][];
        };
        /** PriceListVersionOut */
        PriceListVersionOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Valid From
             * Format: date-time
             */
            valid_from: string;
            prices: components["schemas"]["Prices-Output"];
        };
        /** Prices */
        "Prices-Input": {
            currency: components["schemas"]["Currency"];
            /**
             * Tax Percent
             * @description The prices contain it.
             */
            tax_percent: number | string;
            /**
             * Parts
             * @description Nothing is charged for what has no price.
             */
            parts: components["schemas"]["Part-Input"][];
            /**
             * Idle Free Minutes
             * @description So long a car may stand there after or between charging.
             * @default 0
             */
            idle_free_minutes: number;
        };
        /** Prices */
        "Prices-Output": {
            currency: components["schemas"]["Currency"];
            /**
             * Tax Percent
             * @description The prices contain it.
             */
            tax_percent: string;
            /**
             * Parts
             * @description Nothing is charged for what has no price.
             */
            parts: components["schemas"]["Part-Output"][];
            /**
             * Idle Free Minutes
             * @description So long a car may stand there after or between charging.
             * @default 0
             */
            idle_free_minutes: number;
        };
        /** @enum {string} */
        Priority: "urgent" | "high" | "normal" | "low";
        /** ProblemBody */
        ProblemBody: {
            /** Code */
            code: string;
            /** Message */
            message: string;
            /** Fields */
            fields?: {
                [key: string]: components["schemas"]["FieldProblem"];
            } | null;
        };
        /** ProviderOut */
        ProviderOut: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "oidc" | "saml";
            /**
             * Issuer
             * @description What it calls itself.
             */
            issuer: string;
            /**
             * Client Id
             * @description Only with OpenID Connect.
             */
            client_id: string | null;
            /** Metadata Url */
            metadata_url: string | null;
            /** Metadata Text */
            metadata_text: string | null;
            new_people: components["schemas"]["NewPeopleOut"] | null;
            /**
             * Worked At
             * @description When somebody signed in with it first.
             */
            worked_at: string | null;
        };
        /** QuestionOut */
        QuestionOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Question */
            question: string;
            /**
             * Answer
             * @description Markdown.
             */
            answer: string;
            /**
             * Lookups
             * @description What the answer rests on, in this order.
             */
            lookups: components["schemas"]["Lookup"][];
            /** Model */
            model: string;
            /**
             * Asked At
             * Format: date-time
             */
            asked_at: string;
        };
        ReadAmps: number;
        /** ReadinessOut */
        ReadinessOut: {
            /**
             * Vehicle Id
             * Format: uuid
             */
            vehicle_id: string;
            /** Vehicle */
            vehicle: string;
            /**
             * Leaves At
             * @description Null if nobody knows, or not within the next week.
             */
            leaves_at: string | null;
            /** @description ready: it has enough. on_track: it will. at_risk: it won't. unknown: nobody can tell yet, or it needs nothing in particular. away: it isn't plugged in. */
            state: components["schemas"]["chargeweave__readiness__State"];
            /**
             * Ready At
             * @description When it has enough, for `on_track`.
             */
            ready_at: string | null;
            /**
             * Short Kwh
             * @description What it will miss when it leaves, for `at_risk`.
             */
            short_kwh: number;
            /**
             * Comes First
             * @description Whether it gets power before others, or it wouldn't have enough.
             */
            comes_first: boolean;
            /**
             * Percent
             * @description How full it should be, if its timetable says that.
             */
            percent: number | null;
            /**
             * Level Unknown
             * @description The station doesn't say how full the battery is, so it counts as empty.
             */
            level_unknown: boolean;
            /**
             * Soc
             * @description How full its battery is, in percent.
             */
            soc: number | null;
            /** Session Id */
            session_id: string | null;
            /** Station Id */
            station_id: string | null;
            /** Station */
            station: string | null;
        };
        /** ReadingOut */
        ReadingOut: {
            /**
             * At
             * Format: date-time
             */
            at: string;
            /**
             * Energy Wh
             * @description What the car got up to here.
             */
            energy_wh: number | null;
            /** Power W */
            power_w: number | null;
            /**
             * Returned Wh
             * @description What it gave back up to here.
             */
            returned_wh: number | null;
            /** Returned W */
            returned_w: number | null;
            /**
             * Soc
             * @description How full the car's battery was, in percent.
             */
            soc: number | null;
        };
        /** @enum {string} */
        Reason: "station" | "car" | "price" | "circuit" | "turn" | "gives" | "uncontrolled" | "free";
        /** Reconciliation */
        Reconciliation: {
            /**
             * Read Until
             * Format: date-time
             * @description Payments that had something booked after that aren't compared yet, nor are those that something is still to happen to.
             */
            read_until: string;
            /**
             * Payments
             * @description How many were compared.
             */
            payments: number;
            /**
             * Sums
             * @description Of all payments that were compared.
             */
            sums: components["schemas"]["BothBooks"][];
            /**
             * Differing
             * @description How many payments differ.
             */
            differing: number;
            /**
             * Differences
             * @description The newest 100 of them.
             */
            differences: components["schemas"]["Difference"][];
        };
        /** @enum {string} */
        Refused: "root" | "request" | "certificate" | "look";
        /** Report */
        Report: {
            /** @description What is wrong and the most likely cause, in two or three sentences. */
            summary: components["schemas"]["Line"];
            /**
             * Findings
             * @description What it rests on, the most important first.
             */
            findings: components["schemas"]["Finding"][];
            /**
             * Unknown
             * @description What isn't known, and how to find out.
             */
            unknown: components["schemas"]["Line"][];
            /** @description For the person who will repair it. */
            ticket: components["schemas"]["Draft"];
        };
        /** ReportIn */
        ReportIn: {
            /**
             * Percent
             * @description How full it is.
             */
            percent: number;
            /**
             * Watts
             * @description What it takes right now. Below zero when it gives power.
             */
            watts: number;
        };
        /** ReservationIn */
        ReservationIn: {
            /** Evse */
            evse: number;
            /**
             * Card Id
             * Format: uuid
             */
            card_id: string;
            /**
             * Until
             * Format: date-time
             */
            until: string;
        };
        /** ReservationOut */
        ReservationOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** @description waiting: the station hasn't answered yet. active: it keeps the charging point. unsure: it never answered, so it may or may not. */
            state: components["schemas"]["ReservationState"];
            /**
             * Station Id
             * Format: uuid
             */
            station_id: string;
            /** Station */
            station: string;
            /** Evse */
            evse: number;
            /**
             * Until
             * Format: date-time
             */
            until: string;
            /**
             * Card
             * @description Its label. Null if it was deleted since. Technicians see no cards or vehicles.
             */
            card: string | null;
            /** Vehicle Id */
            vehicle_id: string | null;
            /** Vehicle */
            vehicle: string | null;
        };
        /** @enum {string} */
        ReservationState: "waiting" | "active" | "unsure";
        /**
         * Reserve
         * @description Has a charging point kept for a card. See reservations.py.
         */
        Reserve: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "reserve";
            /** Evse */
            evse: number;
            /**
             * Until
             * Format: date-time
             */
            until: string;
        };
        /** ResetPassword */
        ResetPassword: {
            /** Token */
            token: string;
            /** Password */
            password: string;
        };
        /** Restart */
        Restart: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "restart";
            /**
             * At Once
             * @description Even while cars are charging.
             * @default false
             */
            at_once: boolean;
        };
        /** Restrictions */
        Restrictions: {
            /** Start Time */
            start_time?: string | null;
            /** End Time */
            end_time?: string | null;
            /** Start Date */
            start_date?: string | null;
            /** End Date */
            end_date?: string | null;
            min_kwh?: components["schemas"]["Number"] | null;
            max_kwh?: components["schemas"]["Number"] | null;
            min_current?: components["schemas"]["Number"] | null;
            max_current?: components["schemas"]["Number"] | null;
            min_power?: components["schemas"]["Number"] | null;
            max_power?: components["schemas"]["Number"] | null;
            /** Min Duration */
            min_duration?: number | null;
            /** Max Duration */
            max_duration?: number | null;
            /**
             * Day Of Week
             * @default []
             */
            day_of_week: ("MONDAY" | "TUESDAY" | "WEDNESDAY" | "THURSDAY" | "FRIDAY" | "SATURDAY" | "SUNDAY")[];
            reservation?: components["schemas"]["Word"] | null;
        };
        /** ResultOut */
        ResultOut: {
            currency: components["schemas"]["Currency"];
            /** Lines */
            lines: components["schemas"]["CostLine"][];
            /**
             * Total
             * @description In hundredths of the currency, with the tax.
             */
            total: number;
            /**
             * Tax
             * @description What of that is tax.
             */
            tax: number;
            /**
             * Worked Out At
             * Format: date-time
             */
            worked_out_at: string;
            /** @description All the prices that counted, as they were then. */
            prices: components["schemas"]["Prices-Output"];
        };
        /** Revenue */
        Revenue: {
            /**
             * Month
             * @description Such as 2027-01, by the clock in Germany.
             */
            month: string;
            /**
             * Site Id
             * Format: uuid
             */
            site_id: string;
            /**
             * Site
             * @description Its name now, or one it had before it was deleted.
             */
            site: string;
            currency: components["schemas"]["Currency"];
            /**
             * Sessions
             * @description Those booked in that month, less those taken back.
             */
            sessions: number;
            /**
             * Total
             * @description In hundredths, with the tax.
             */
            total: number;
            /** Tax */
            tax: number;
        };
        /**
         * RoamingAddress
         * @description The parts of an address that partners need one by one.
         */
        RoamingAddress: {
            /** Street */
            street: string;
            /** Postal Code */
            postal_code: string;
            /** City */
            city: string;
            /**
             * Country
             * @enum {string}
             */
            country: "AUT" | "BEL" | "CHE" | "CZE" | "DEU" | "DNK" | "FRA" | "ITA" | "LIE" | "LUX" | "NLD" | "NOR" | "POL" | "SWE";
        };
        /** RoamingOut */
        RoamingOut: {
            /**
             * Available
             * @description Whether this server is set up for roaming.
             */
            available: boolean;
            party: components["schemas"]["RoamingParty"] | null;
        };
        /**
         * RoamingParty
         * @description Who the organisation is to partners. National offices give these IDs out.
         */
        RoamingParty: {
            /**
             * Country
             * @description Such as DE.
             */
            country: string;
            /**
             * Party
             * @description Three letters or digits, such as NLD.
             */
            party: string;
        };
        /** @enum {string} */
        Role: "owner" | "operator" | "technician" | "viewer" | "own";
        /** RoleChoice */
        RoleChoice: {
            role: components["schemas"]["Role"];
            /**
             * Own Role Id
             * @description Which one, if it is `own`.
             */
            own_role_id?: string | null;
        };
        /** RoleOut */
        RoleOut: {
            role: components["schemas"]["Role"];
            /** @description Which one, if it is `own`. */
            own_role: components["schemas"]["OwnRoleName"] | null;
            /**
             * Permissions
             * @description What it allows, besides seeing the network.
             */
            permissions: components["schemas"]["Permission"][];
            /**
             * Members
             * @description So many have it. API keys don't count.
             */
            members: number;
        };
        /** RootOut */
        RootOut: {
            /**
             * Pem
             * @description For the cars: they trust stations whose certificate it backs.
             */
            pem: string;
            /**
             * Fingerprint
             * @description SHA-256, in hex.
             */
            fingerprint: string;
            /**
             * Until
             * Format: date-time
             */
            until: string;
        };
        /** SaidValue */
        SaidValue: {
            /**
             * Value
             * @description Null if they have the setting, but don't tell.
             */
            value: string | null;
            /** Stations */
            stations: number;
        };
        /**
         * SamlAnswer
         * @description What the provider had the browser send, as a form.
         */
        SamlAnswer: {
            /** Saml Response */
            saml_response: string;
            /** Relay State */
            relay_state: string;
        };
        /** SamlCode */
        SamlCode: {
            /**
             * Code
             * @description For `finishSso`, together with the relay_state as the state.
             */
            code: string;
        };
        /**
         * SamlProviderIn
         * @description SAML 2.0. One of the two says what there is to know about the provider.
         */
        SamlProviderIn: {
            /** @description The role of people who come for the first time without an invitation, never owner. Without one they aren't let in. */
            new_people?: components["schemas"]["RoleChoice"] | null;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "saml";
            /** @description Where its metadata is. It is read at every sign-in, so a new certificate is known at once. */
            metadata_url?: components["schemas"]["_Address"] | null;
            /**
             * Metadata Text
             * @description The metadata itself. It has to be entered anew when it changes.
             */
            metadata_text?: string | null;
        };
        /** ScimOut */
        ScimOut: {
            /**
             * Begins
             * @description How its token begins, to tell it from others.
             */
            begins: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Last Used At
             * @description To the minute.
             */
            last_used_at: string | null;
        };
        /** SendTo */
        SendTo: {
            /**
             * Email
             * Format: email
             */
            email: string;
        };
        /** SessionCosts */
        SessionCosts: {
            /** @description What counted at the station when the session began. Null if nothing did. */
            price_list: components["schemas"]["UsedAt"] | null;
            prices: components["schemas"]["Prices-Output"] | null;
            /** @description Up to the last report, while it goes on. Null once there are results, or without prices. */
            so_far: components["schemas"]["CostOut"] | null;
            /**
             * Results
             * @description The newest first, and that one counts. There are several if the station reported something later.
             */
            results: components["schemas"]["ResultOut"][];
        };
        /** SetAvailability */
        SetAvailability: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "set_availability";
            /** Available */
            available: boolean;
            /**
             * Evse
             * @description Null for the whole station.
             */
            evse?: number | null;
        };
        /** SetBack */
        SetBack: {
            /** Vendor */
            vendor: string;
            /** Model */
            model: string;
            /**
             * Station Id
             * @description Null for all stations of the model.
             */
            station_id?: string | null;
            /**
             * Name
             * @description Null for all settings.
             */
            name?: string | null;
        };
        /** SetBackOut */
        SetBackOut: {
            /**
             * Settings
             * @description So many settings are changed, at all stations together.
             */
            settings: number;
        };
        /** SettingIn */
        SettingIn: {
            /**
             * Name
             * @description As the station calls it: a key in OCPP 1.6, such as `HeartbeatInterval`, or component and variable in 2.0.1 and 2.1, such as `OCPPCommCtrlr.HeartbeatInterval`.
             */
            name: string;
            /** Value */
            value: string;
        };
        /**
         * Share
         * @description What the owner gets for a month.
         */
        Share: {
            /**
             * Month
             * @description Such as 2027-01, by the clock in Germany.
             */
            month: string;
            currency: components["schemas"]["Currency"];
            /**
             * Sessions
             * @description Those booked in that month, less those taken back.
             */
            sessions: number;
            /** Kwh */
            kwh: number;
            /**
             * Revenue
             * @description In hundredths, without the tax.
             */
            revenue: number;
            /** Amount */
            amount: number;
        };
        /** SharedIn */
        SharedIn: {
            /** @description Null: partners don't see the site. */
            address: components["schemas"]["RoamingAddress"] | null;
        };
        /** SignIn */
        SignIn: {
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Password */
            password: string;
            /**
             * Device Name
             * @default
             */
            device_name: string;
        };
        /** SignInCopy */
        SignInCopy: {
            /** Device Name */
            device_name: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
        };
        /** SignUp */
        SignUp: {
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Password */
            password: string;
            /** Name */
            name: string;
            locale: components["schemas"]["Locale"];
        };
        /** SignedIn */
        SignedIn: {
            /** Token */
            token: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
            user: components["schemas"]["Me"];
        };
        /** SiteEarned */
        SiteEarned: {
            /**
             * Total
             * @description In hundredths, with the tax.
             * @default 0
             */
            total: number;
            /**
             * Tax
             * @default 0
             */
            tax: number;
            /**
             * Site Id
             * Format: uuid
             */
            site_id: string;
            /**
             * Site
             * @description Its name now, or one it had before it was deleted.
             */
            site: string;
        };
        /** SiteIn */
        SiteIn: {
            /** Name */
            name: string;
            /** Address */
            address: string;
            /** @description On the map. A change that leaves it out keeps it. */
            position?: components["schemas"]["Position"] | null;
        };
        /** SiteOut */
        SiteOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Address */
            address: string;
            position: components["schemas"]["Position"] | null;
            /** @description Null if cars don't wait for cheap electricity. */
            stay: components["schemas"]["Stay"] | null;
            /** @description In cents for a kWh. Null for technicians, who see no prices. */
            tariff: components["schemas"]["Tariff"] | null;
            /**
             * Guest Reserve
             * @description What guests have to reserve on their card. Null if they can't pay here, and for technicians.
             */
            guest_reserve: number | null;
            /** @description Its address for roaming partners. Null if they don't see it. */
            roaming: components["schemas"]["RoamingAddress"] | null;
        };
        /** SitePlan */
        SitePlan: {
            /**
             * Stations
             * @description Those of the site that aren't here are on the plan no longer.
             */
            stations: components["schemas"]["Placed"][];
        };
        /** SitePower */
        SitePower: {
            /** Circuits */
            circuits: components["schemas"]["CircuitPower"][];
            /** Points */
            points: components["schemas"]["PointPower"][];
        };
        /** SiteUptime */
        SiteUptime: {
            /** Up Seconds */
            up_seconds: number;
            /** Down Seconds */
            down_seconds: number;
            /**
             * Maintenance Seconds
             * @description Down while maintenance was planned. Counts neither as up nor as down.
             */
            maintenance_seconds: number;
            /**
             * Percent
             * @description Up, of the time that was up or down. Always rounded down, so 100 means all of it. Null if nothing was measured.
             */
            percent: string | null;
            /**
             * Site Id
             * Format: uuid
             */
            site_id: string;
            /** Site */
            site: string;
            /** Points */
            points: number;
        };
        /** SiteUsage */
        SiteUsage: {
            /**
             * Sessions
             * @description Those that began then.
             * @default 0
             */
            sessions: number;
            /**
             * Energy Wh
             * @description What their cars got, also after that time.
             * @default 0
             */
            energy_wh: number;
            /**
             * Returned Wh
             * @description What they gave back. It isn't taken off the rest.
             * @default 0
             */
            returned_wh: number;
            /**
             * Connected Seconds
             * @description How long their cars were there.
             * @default 0
             */
            connected_seconds: number;
            /**
             * Site Id
             * Format: uuid
             */
            site_id: string;
            /** Site */
            site: string;
        };
        /** SiteWithCounts */
        SiteWithCounts: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Address */
            address: string;
            position: components["schemas"]["Position"] | null;
            /** @description Null if cars don't wait for cheap electricity. */
            stay: components["schemas"]["Stay"] | null;
            /** @description In cents for a kWh. Null for technicians, who see no prices. */
            tariff: components["schemas"]["Tariff"] | null;
            /**
             * Guest Reserve
             * @description What guests have to reserve on their card. Null if they can't pay here, and for technicians.
             */
            guest_reserve: number | null;
            /** @description Its address for roaming partners. Null if they don't see it. */
            roaming: components["schemas"]["RoamingAddress"] | null;
            /**
             * Stations
             * @description How many stations are there.
             */
            stations: number;
            points: components["schemas"]["Points"];
        };
        /** @enum {string} */
        Source: "hand" | "timetable" | "site";
        /**
         * Spot
         * @description A square on the plan of a site, counted from zero at the top left.
         */
        Spot: {
            /** Column */
            column: number;
            /** Row */
            row: number;
        };
        /** SsoOut */
        SsoOut: {
            /**
             * Available
             * @description Whether this server is set up for it.
             */
            available: boolean;
            /**
             * Redirect Url
             * @description What the provider has to allow as the way back, with OpenID Connect.
             */
            redirect_url: string;
            /**
             * Saml Url
             * @description With SAML, what this program is called (entity ID, audience) and the way back (assertion consumer service).
             */
            saml_url: string;
            provider: components["schemas"]["ProviderOut"] | null;
            /** Domains */
            domains: components["schemas"]["DomainOut"][];
            /** Required */
            required: boolean;
            /**
             * Scim Url
             * @description Where the provider says who the members are (SCIM 2.0).
             */
            scim_url: string;
            /** @description Null if it doesn't. */
            scim: components["schemas"]["ScimOut"] | null;
            /**
             * Left Out
             * @description Addresses of members who can't sign in with it, because their domain isn't one of the proven ones. Owners always have their password.
             */
            left_out: string[];
        };
        /** SsoRequired */
        SsoRequired: {
            /** Required */
            required: boolean;
        };
        /** StartCharging */
        StartCharging: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "start";
            /** Evse */
            evse: number;
        };
        /** StartSso */
        StartSso: {
            /**
             * Email
             * Format: email
             */
            email: string;
            /** @description For emails, if it makes a new account. */
            locale: components["schemas"]["Locale"];
            /**
             * App
             * @description Whether the technician app asks. The website then leads the browser back to it. Another app that gets hold of the code can't use it without the browser_token.
             * @default false
             */
            app: boolean;
        };
        /** StartThere */
        StartThere: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "start";
            /**
             * Partner Id
             * Format: uuid
             */
            partner_id: string;
            /**
             * Country Code
             * @description With the party, whose location it is.
             */
            country_code: string;
            /** Party Id */
            party_id: string;
            location_id: components["schemas"]["Id"];
            evse_uid: components["schemas"]["Id"];
            connector_id: components["schemas"]["Id"];
            /**
             * Card Id
             * Format: uuid
             */
            card_id: string;
        };
        /** StartedSso */
        StartedSso: {
            /**
             * Url
             * @description Where the browser goes to sign in.
             */
            url: string;
            /**
             * Browser Token
             * @description Keep it in this browser until it comes back. It shows that whoever comes back is who went there.
             */
            browser_token: string;
        };
        /** @enum {string} */
        "State-Input": "open" | "in_progress" | "waiting" | "done";
        /** StatementOut */
        StatementOut: {
            /**
             * Month
             * @description Such as 2027-01, by the clock in Germany.
             */
            month: string;
            currency: components["schemas"]["Currency"];
            /**
             * Sessions
             * @description Those booked in that month, less those taken back.
             */
            sessions: number;
            /** Kwh */
            kwh: number;
            /**
             * Revenue
             * @description In hundredths, without the tax.
             */
            revenue: number;
            /** Amount */
            amount: number;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Site
             * @description As it was called then.
             */
            site: string;
            /** Owner */
            owner: string;
        };
        /** StationCertificateOut */
        StationCertificateOut: {
            /**
             * Station Id
             * Format: uuid
             */
            station_id: string;
            /** Station */
            station: string;
            /**
             * Has Root
             * @description Whether it has the root too.
             */
            has_root: boolean;
            /**
             * Until
             * @description When its certificate ends. It gets a new one 30 days before. Null without one.
             */
            until: string | null;
            /** @description What it didn't do. `look`: say what it has. `root`: take the root. `request`: ask for a certificate. `certificate`: take the one that was made for it, or ask for it so that it can be signed. */
            refused: components["schemas"]["Refused"] | null;
            /**
             * Answer
             * @description What it said to that, or what was wrong.
             */
            answer: string | null;
        };
        /** StationIn */
        StationIn: {
            /** Name */
            name: string;
            /**
             * Identity
             * @description What the charger calls itself when it connects.
             */
            identity: string;
        };
        /** StationName */
        StationName: {
            /** Name */
            name: string;
        };
        /** StationOut */
        StationOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Site Id
             * Format: uuid
             */
            site_id: string;
            /** Name */
            name: string;
            /** Identity */
            identity: string;
            /** Online */
            online: boolean;
            /** Last Seen At */
            last_seen_at: string | null;
            /** Ocpp Version */
            ocpp_version: string | null;
            /** Vendor */
            vendor: string | null;
            /** Model */
            model: string | null;
            /** Serial Number */
            serial_number: string | null;
            /** Firmware Version */
            firmware_version: string | null;
            /** @description Of the station as a whole, if it reports one. */
            status: components["schemas"]["Status"] | null;
            /** Error */
            error: string | null;
            /**
             * Keeps Cards
             * @description Whether it has the organisation's current cards itself, so that they can charge without a connection.
             */
            keeps_cards: boolean;
            /** @description Null while it hangs on no circuit. */
            wiring: components["schemas"]["Wiring"] | null;
            /** @description Where it is on the plan of the site, if it is there. */
            spot: components["schemas"]["Spot"] | null;
            /** @description Null as long as nobody has said so. */
            outlet: components["schemas"]["Outlet"] | null;
            /**
             * Guest Code
             * @description What the addresses of its pages for guests contain.
             */
            guest_code: string;
            /** Connectors */
            connectors: components["schemas"]["ConnectorOut"][];
        };
        /** StationPassword */
        StationPassword: {
            /**
             * Password
             * @description For the charger's settings. It can't be shown again.
             */
            password: string;
        };
        /** StationSettingOut */
        StationSettingOut: {
            /** Name */
            name: string;
            /** Wanted */
            wanted: string;
            /** Said */
            said: string | null;
            /**
             * Known
             * @description Whether the station has such a setting. Null: not asked yet.
             */
            known: boolean | null;
            /**
             * Same
             * @description Null if that isn't known.
             */
            same: boolean | null;
            /** Read At */
            read_at: string | null;
            /**
             * Asked At
             * @description Since when it is to be set back. Null again once that has worked.
             */
            asked_at: string | null;
            /**
             * Answer
             * @description The station's own word for it, such as `RebootRequired`. Null: not sent yet.
             */
            answer: string | null;
        };
        /** StationUsage */
        StationUsage: {
            /**
             * Sessions
             * @description Those that began then.
             * @default 0
             */
            sessions: number;
            /**
             * Energy Wh
             * @description What their cars got, also after that time.
             * @default 0
             */
            energy_wh: number;
            /**
             * Returned Wh
             * @description What they gave back. It isn't taken off the rest.
             * @default 0
             */
            returned_wh: number;
            /**
             * Connected Seconds
             * @description How long their cars were there.
             * @default 0
             */
            connected_seconds: number;
            /**
             * Station Id
             * Format: uuid
             */
            station_id: string;
            /** Station */
            station: string;
        };
        /** @enum {string} */
        Status: "available" | "preparing" | "occupied" | "charging" | "suspended_by_car" | "suspended_by_station" | "finishing" | "reserved" | "unavailable" | "faulted";
        /**
         * Stay
         * @description What cars at a site have in common, so that they can wait for cheap electricity.
         */
        Stay: {
            /**
             * Hours
             * @description How long they usually stay at least.
             */
            hours: number;
            /**
             * Kwh
             * @description What each needs until then at most.
             */
            kwh: number;
        };
        /** StayIn */
        StayIn: {
            /** @description Null: every car charges at once. */
            stay: components["schemas"]["Stay"] | null;
        };
        /** Step */
        Step: {
            /**
             * Text
             * @description What to check, measure or write down.
             */
            text: string;
            /**
             * @description check: fine or not. number: a reading. text: some words. photo: one or more.
             * @default check
             */
            answer: components["schemas"]["AnswerKind"];
            /**
             * Unit
             * @description Of a number.
             */
            unit?: string | null;
            /**
             * Required
             * @description A ticket can't be done without its answer.
             * @default true
             */
            required: boolean;
        };
        /** StepAnswer */
        StepAnswer: {
            /** @description True or false for a check, a number, or text. Null takes the answer back. */
            value: components["schemas"]["Answer"] | null;
        };
        /** StopCharging */
        StopCharging: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "stop";
            /**
             * Session Id
             * Format: uuid
             */
            session_id: string;
        };
        /** StopThere */
        StopThere: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "stop";
            /**
             * Partner Id
             * Format: uuid
             */
            partner_id: string;
            /**
             * Country Code
             * @description With the party, whose session it is.
             */
            country_code: string;
            /** Party Id */
            party_id: string;
            session_id: components["schemas"]["Id"];
        };
        /** Tariff */
        Tariff: {
            /** On Top */
            on_top: number;
            /** Fed In */
            fed_in: number;
        };
        /**
         * TariffIn
         * @description What counts besides the exchange price when a site has solar power, in cents for a kWh.
         */
        TariffIn: {
            /** @description Paid on top for grid, taxes and everything else. */
            on_top: components["schemas"]["Cents"];
            /** @description Earned with solar power that is fed into the grid. */
            fed_in: components["schemas"]["Cents"];
        };
        Text: string;
        /** TicketAlarm */
        TicketAlarm: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            kind: components["schemas"]["chargeweave__alarms__Kind"];
            /** Detail */
            detail: string | null;
            /**
             * Since
             * Format: date-time
             */
            since: string;
            /**
             * Closed At
             * @description Null as long as it goes on.
             */
            closed_at: string | null;
        };
        /**
         * TicketChange
         * @description What isn't there stays as it is.
         */
        TicketChange: {
            /**
             * Title
             * @description Null: it stays.
             */
            title?: string | null;
            description?: components["schemas"]["Text"] | null;
            /** @description Null: it stays. */
            kind?: components["schemas"]["Kind-Input"] | null;
            /** @description Null: it stays. */
            priority?: components["schemas"]["Priority"] | null;
            /** @description Null: it stays. */
            state?: components["schemas"]["State-Input"] | null;
            /** Due On */
            due_on?: string | null;
            /**
             * Assigned To
             * @description A member who isn't a viewer.
             */
            assigned_to?: string | null;
            /** @description Said about it, as part of the same entry. */
            note?: components["schemas"]["Text"] | null;
            /**
             * Id
             * @description A new UUID, made by whoever sends the change. The same one once more changes nothing, so it can be sent again if no answer came.
             */
            id?: string | null;
        };
        /** TicketChecklistOut */
        TicketChecklistOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Steps */
            steps: components["schemas"]["TicketStepOut"][];
        };
        /** TicketEntryOut */
        TicketEntryOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * At
             * Format: date-time
             */
            at: string;
            /**
             * By
             * @description Null if the person has no account any more.
             */
            by: string | null;
            /** Note */
            note: string | null;
            /**
             * Changes
             * @description What was changed, each with the value before and after. People by name.
             */
            changes: {
                [key: string]: [
                    string | null,
                    string | null
                ];
            };
        };
        /** TicketOut */
        TicketOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Number
             * @description What people call it. Each organisation counts from 1.
             */
            number: number;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            kind: components["schemas"]["chargeweave__tickets__Kind"];
            priority: components["schemas"]["Priority"];
            state: components["schemas"]["chargeweave__tickets__State"];
            /**
             * Site Id
             * Format: uuid
             */
            site_id: string;
            /** Site */
            site: string;
            /**
             * Station Id
             * @description Null if it is about the whole site.
             */
            station_id: string | null;
            /** Station */
            station: string | null;
            /** Due On */
            due_on: string | null;
            /** Assigned To */
            assigned_to: string | null;
            /**
             * Assignee
             * @description The name of the person who does it.
             */
            assignee: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Changed At
             * Format: date-time
             */
            changed_at: string;
            /** Done At */
            done_at: string | null;
        };
        /** TicketPartOut */
        TicketPartOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Part Id
             * Format: uuid
             */
            part_id: string;
            /** Part */
            part: string;
            /** Number */
            number: string | null;
            /** Place */
            place: string;
            /** Count */
            count: number;
            /**
             * At
             * Format: date-time
             */
            at: string;
            /**
             * By
             * @description Null if the person has no account any more.
             */
            by: string | null;
        };
        /** TicketPhotoOut */
        TicketPhotoOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Step Id
             * @description The step of a checklist that it belongs to.
             */
            step_id: string | null;
            /**
             * At
             * Format: date-time
             */
            at: string;
            /**
             * By
             * @description Null if the person has no account any more.
             */
            by: string | null;
            /** Width */
            width: number;
            /** Height */
            height: number;
        };
        /** TicketStepOut */
        TicketStepOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Text */
            text: string;
            answer: components["schemas"]["AnswerKind"];
            /** Unit */
            unit: string | null;
            /** Required */
            required: boolean;
            /**
             * Value
             * @description True or false for a check, false meaning that something is wrong. True for a photo once there is one. Null: not answered yet.
             */
            value: boolean | number | string | null;
            /** Answered At */
            answered_at: string | null;
            /**
             * Answered By
             * @description Null also if the person has no account any more.
             */
            answered_by: string | null;
        };
        /** TicketStory */
        TicketStory: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Number
             * @description What people call it. Each organisation counts from 1.
             */
            number: number;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            kind: components["schemas"]["chargeweave__tickets__Kind"];
            priority: components["schemas"]["Priority"];
            state: components["schemas"]["chargeweave__tickets__State"];
            /**
             * Site Id
             * Format: uuid
             */
            site_id: string;
            /** Site */
            site: string;
            /**
             * Station Id
             * @description Null if it is about the whole site.
             */
            station_id: string | null;
            /** Station */
            station: string | null;
            /** Due On */
            due_on: string | null;
            /** Assigned To */
            assigned_to: string | null;
            /**
             * Assignee
             * @description The name of the person who does it.
             */
            assignee: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Changed At
             * Format: date-time
             */
            changed_at: string;
            /** Done At */
            done_at: string | null;
            /** @description The one it was made for. */
            alarm: components["schemas"]["TicketAlarm"] | null;
            /** Checklists */
            checklists: components["schemas"]["TicketChecklistOut"][];
            /**
             * Photos
             * @description The oldest first.
             */
            photos: components["schemas"]["TicketPhotoOut"][];
            /**
             * Parts
             * @description What it used, the first one first.
             */
            parts: components["schemas"]["TicketPartOut"][];
            /**
             * Entries
             * @description What happened to it, the oldest first. The first is its beginning.
             */
            entries: components["schemas"]["TicketEntryOut"][];
        };
        /**
         * Times
         * @description When a price counts. What isn't given doesn't matter.
         */
        Times: {
            from_time?: components["schemas"]["Clock"] | null;
            /** @description Not included. Earlier than `from_time`: on the next day. */
            until_time?: components["schemas"]["Clock"] | null;
            /**
             * Weekdays
             * @description 0 is Monday. After midnight it is the next day.
             */
            weekdays?: number[] | null;
            from_day?: components["schemas"]["Day"] | null;
            /** @description Included. Earlier than `from_day`: in the next year. */
            until_day?: components["schemas"]["Day"] | null;
        };
        /**
         * Timetable
         * @description When a vehicle leaves, by the clock in Germany, and what it needs each time.
         */
        Timetable: {
            /**
             * Leaves At
             * @description From Monday to Sunday. Null: it doesn't leave that day.
             */
            leaves_at: (string | null)[];
            /**
             * Percent
             * @description How full its battery has to be. Either this or `kwh`.
             */
            percent?: number | null;
            /**
             * Kwh
             * @description What it has to get while it is plugged in.
             */
            kwh?: number | null;
            /**
             * Exceptions
             * @description Days that count instead of the usual ones. Those that are over go away.
             * @default []
             */
            exceptions: components["schemas"]["ExceptionalDay"][];
        };
        /** TimetableIn */
        TimetableIn: {
            /** @description Null: it has none. */
            timetable: components["schemas"]["Timetable"] | null;
        };
        /** TokenOnly */
        TokenOnly: {
            /** Token */
            token: string;
        };
        /** @enum {string} */
        Trouble: "not_public" | "timeout" | "tls" | "unreachable" | "no_secret";
        /**
         * Unlock
         * @description Lets go of a stuck cable.
         */
        Unlock: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "unlock";
            /** Evse */
            evse: number;
            /**
             * Connector
             * @default 1
             */
            connector: number;
        };
        /**
         * UpdateFirmware
         * @description Has the station get and install a new firmware. See firmware.py.
         */
        UpdateFirmware: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "update_firmware";
            /** Address */
            address: string;
        };
        /** UpdateOut */
        UpdateOut: {
            /**
             * Station Id
             * Format: uuid
             */
            station_id: string;
            /** Name */
            name: string;
            /** Site */
            site: string;
            /**
             * Firmware Version
             * @description What it says it has now.
             */
            firmware_version: string | null;
            status: components["schemas"]["UpdateStatus"];
            failure: components["schemas"]["Failure"] | null;
            /**
             * Answer
             * @description The station's own word for it.
             */
            answer: string | null;
            /** Asked At */
            asked_at: string | null;
            /** Ended At */
            ended_at: string | null;
        };
        /** @enum {string} */
        UpdateStatus: "waiting" | "asked" | "downloading" | "installing" | "done" | "failed" | "cancelled";
        /** UptimeInReport */
        UptimeInReport: {
            /** Up Seconds */
            up_seconds: number;
            /** Down Seconds */
            down_seconds: number;
            /**
             * Maintenance Seconds
             * @description Down while maintenance was planned. Counts neither as up nor as down.
             */
            maintenance_seconds: number;
            /**
             * Percent
             * @description Up, of the time that was up or down. Always rounded down, so 100 means all of it. Null if nothing was measured.
             */
            percent: string | null;
            /**
             * Points
             * @description Charging points that were measured.
             */
            points: number;
            /** Sites */
            sites: components["schemas"]["SiteUptime"][];
            /**
             * Before
             * @description In percent, in the same number of days before.
             */
            before: string | null;
        };
        /** UptimeOut */
        UptimeOut: {
            /** Up Seconds */
            up_seconds: number;
            /** Down Seconds */
            down_seconds: number;
            /**
             * Maintenance Seconds
             * @description Down while maintenance was planned. Counts neither as up nor as down.
             */
            maintenance_seconds: number;
            /**
             * Percent
             * @description Up, of the time that was up or down. Always rounded down, so 100 means all of it. Null if nothing was measured.
             */
            percent: string | null;
            /**
             * Points
             * @description Charging points that were measured.
             */
            points: number;
            /** Sites */
            sites: components["schemas"]["SiteUptime"][];
            /** Month */
            month: string;
        };
        /** Usage */
        Usage: {
            /**
             * Sessions
             * @description Those that began then.
             * @default 0
             */
            sessions: number;
            /**
             * Energy Wh
             * @description What their cars got, also after that time.
             * @default 0
             */
            energy_wh: number;
            /**
             * Returned Wh
             * @description What they gave back. It isn't taken off the rest.
             * @default 0
             */
            returned_wh: number;
            /**
             * Connected Seconds
             * @description How long their cars were there.
             * @default 0
             */
            connected_seconds: number;
        };
        /** UsageOut */
        UsageOut: {
            /**
             * First
             * Format: date
             */
            first: string;
            /**
             * Last
             * Format: date
             */
            last: string;
            total: components["schemas"]["Usage"];
            /** @description The same number of days just before. */
            before: components["schemas"]["Usage"];
            /** Periods */
            periods: components["schemas"]["PeriodUsage"][];
            /**
             * Sites
             * @description Those with sessions, the most energy first.
             */
            sites: components["schemas"]["SiteUsage"][];
            /**
             * Stations
             * @description The 10 with the most energy.
             */
            stations: components["schemas"]["StationUsage"][];
            /**
             * Hours
             * @description Those of the week that the report has reached.
             */
            hours: components["schemas"]["BusyHour"][];
            /**
             * Revenue
             * @description What was booked in the ledger on those days, for each currency, whenever the sessions began. Null without the permission business.see.
             */
            revenue: components["schemas"]["EarnedIn"][] | null;
            uptime: components["schemas"]["UptimeInReport"];
        };
        /** UsedAt */
        UsedAt: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
        };
        /** UsualIn */
        UsualIn: {
            /**
             * Price List Id
             * Format: uuid
             */
            price_list_id: string;
        };
        /** VehicleCard */
        VehicleCard: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Label */
            label: string;
        };
        /** VehicleCharging */
        VehicleCharging: {
            /**
             * Session Id
             * Format: uuid
             */
            session_id: string;
            /**
             * Station Id
             * Format: uuid
             */
            station_id: string;
            /**
             * Station
             * @description The station's name.
             */
            station: string;
            /**
             * Soc
             * @description How full its battery is, in percent.
             */
            soc: number | null;
        };
        /** VehicleIn */
        VehicleIn: {
            /** Name */
            name: string;
            /** Plate */
            plate?: string | null;
            /**
             * Battery Kwh
             * @description What its battery holds.
             */
            battery_kwh?: number | null;
            /**
             * Site Id
             * @description Where it usually charges.
             */
            site_id?: string | null;
            /**
             * Keeps Percent
             * @description It may give something back to the site while electricity is dear, as long as its battery is at least so full. That needs the size of the battery, a station and a car that can, and a time when it leaves. Null: it never does.
             */
            keeps_percent?: number | null;
        };
        /** VehicleOut */
        VehicleOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Plate */
            plate: string | null;
            /** Battery Kwh */
            battery_kwh: number | null;
            /**
             * Keeps Percent
             * @description It may give something back as long as its battery is so full. Null: never.
             */
            keeps_percent: number | null;
            /** Site Id */
            site_id: string | null;
            /**
             * Site
             * @description The name of the site where it usually charges.
             */
            site: string | null;
            /** Cards */
            cards: components["schemas"]["VehicleCard"][];
            timetable: components["schemas"]["Timetable"] | null;
            /**
             * Leaves At
             * @description By the timetable, within the next week.
             */
            leaves_at: string | null;
            /** @description Null while it doesn't charge. */
            charging: components["schemas"]["VehicleCharging"] | null;
        };
        /** VersionCount */
        VersionCount: {
            /**
             * Version
             * @description Null if the stations don't say.
             */
            version: string | null;
            /** Stations */
            stations: number;
        };
        /** VersionIn */
        VersionIn: {
            prices: components["schemas"]["Prices-Input"];
            /**
             * Valid From
             * @description Null: from now on.
             */
            valid_from?: string | null;
        };
        /** @enum {string} */
        Way: "was" | "at_once" | "planned";
        /** WebhookChange */
        WebhookChange: {
            /** Url */
            url?: string | null;
            /** Events */
            events?: components["schemas"]["EventType"][] | null;
            /**
             * Paused
             * @description What happens while it is paused isn't told later either.
             */
            paused?: boolean | null;
        };
        /** WebhookMessage */
        WebhookMessage: {
            type: components["schemas"]["EventType"];
            /**
             * Timestamp
             * Format: date-time
             * @description When it happened.
             */
            timestamp: string;
            data: components["schemas"]["WebhookSubject"];
        };
        /** WebhookOut */
        WebhookOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Url */
            url: string;
            /** Events */
            events: components["schemas"]["EventType"][];
            /**
             * Paused
             * @description By a person, because the address said that it is gone (410), or because it took nothing for three days.
             */
            paused: ("person" | "gone" | "failing") | null;
            /** Failing Since */
            failing_since: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Created By
             * @description Null once their account is deleted.
             */
            created_by: string | null;
        };
        /**
         * WebhookSubject
         * @description What it is about. Ask the API for the rest, with a key that says what you may see.
         */
        WebhookSubject: {
            /**
             * Organisation Id
             * Format: uuid
             */
            organisation_id: string;
            /**
             * Id
             * Format: uuid
             * @description Of the session, alarm, ticket or invoice.
             */
            id: string;
            /**
             * Site Id
             * @description Left out if it is at none.
             */
            site_id?: string | null;
            /**
             * Station Id
             * @description Left out if it is at none.
             */
            station_id?: string | null;
        };
        /** WebhookTest */
        WebhookTest: {
            /**
             * Type
             * @constant
             */
            type: "webhook.test";
            /**
             * Timestamp
             * Format: date-time
             */
            timestamp: string;
            data: components["schemas"]["WebhookTestSubject"];
        };
        /** WebhookTestSubject */
        WebhookTestSubject: {
            /**
             * Organisation Id
             * Format: uuid
             */
            organisation_id: string;
        };
        /** WhatIf */
        WhatIf: {
            /**
             * Day
             * Format: date
             */
            day: string;
            /**
             * Cars
             * @description How many came that day and have left since.
             */
            cars: number;
            /**
             * Left Out
             * @description Those that nobody can say enough about: still there, without an end or without readings, or at a station that isn't on a circuit.
             */
            left_out: number;
            /**
             * Results
             * @description Empty without cars.
             */
            results: components["schemas"]["WhatIfResult"][];
        };
        /** WhatIfResult */
        WhatIfResult: {
            /** @description `was`: as they really charged. `at_once`: everyone from the moment they came, with equal shares. `planned`: by the optimiser, as if it had known when each car leaves. */
            way: components["schemas"]["Way"];
            /**
             * Euros
             * @description What the cars, and the battery, added to what is paid.
             */
            euros: number;
            /**
             * Kwh
             * @description What the cars got.
             */
            kwh: number;
            /**
             * Short
             * @description Cars that would have got less than they really did.
             */
            short: number;
            /**
             * Lacked Kwh
             * @description And what they would lack together.
             */
            lacked_kwh: number;
            /**
             * Battery Kwh
             * @description What the battery gave.
             */
            battery_kwh: number;
        };
        /** @enum {string} */
        Why: "currency" | "limits" | "no_prices" | "period" | "power" | "reservation" | "tax" | "time_zone" | "which_prices";
        /**
         * Wiring
         * @description How a station is connected to the grid.
         */
        Wiring: {
            /**
             * Circuit Id
             * Format: uuid
             * @description A circuit of the station's site.
             */
            circuit_id: string;
            /**
             * Amps
             * @description The most that each of its charging points can take from each phase.
             */
            amps: number;
            /** @description The phases of the circuit that the station's own L1, L2 and L3 are on, or the only one it has. Cars that charge on one phase use the station's L1. */
            phases: components["schemas"]["Phases"];
        };
        /** WiringIn */
        WiringIn: {
            /** @description Null takes the station off its circuit. */
            wiring: components["schemas"]["Wiring"] | null;
        };
        /** WishChange */
        WishChange: {
            /** @description Null: by the vehicle's timetable, or as usual at the site. */
            wish: components["schemas"]["WishIn"] | null;
        };
        /** WishIn */
        WishIn: {
            /**
             * Leaves At
             * Format: date-time
             */
            leaves_at: string;
            /**
             * Kwh
             * @description What the car should have got by then, since the session began.
             */
            kwh: number;
        };
        /** WishOut */
        WishOut: {
            /**
             * Leaves At
             * Format: date-time
             */
            leaves_at: string;
            /**
             * Kwh
             * @description What the car should have got by then, since the session began.
             */
            kwh: number;
            /** @description hand: said for this session. timetable: the vehicle's. site: as usual there. */
            source: components["schemas"]["Source"];
            /**
             * Percent
             * @description How full the battery should be, if the timetable says that.
             */
            percent: number | null;
            /**
             * Level Unknown
             * @description The station doesn't say how full the battery is, so it counts as empty.
             */
            level_unknown: boolean;
        };
        Word: string;
        /**
         * Wrote
         * @description A note on a ticket.
         */
        Wrote: {
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** Ticket */
            ticket: number;
            /** Note */
            note: string;
        };
        _Address: string;
        /** @enum {string} */
        chargeweave__alarms__Kind: "offline" | "fault" | "unused" | "at_risk";
        /** @enum {string} */
        chargeweave__ledger__Account: "drivers" | "revenue" | "tax" | "provider" | "fees" | "shares" | "owners";
        /** @enum {string} */
        chargeweave__ledger__Kind: "session" | "payment" | "refund" | "settlement";
        /** @description In which it was booked, such as 2027-01, by the clock in Germany. */
        chargeweave__ledger__Month: string;
        /** @enum {string} */
        chargeweave__parts__Kind: "arrived" | "moved" | "removed" | "counted" | "used" | "returned";
        /** Asked */
        chargeweave__passkeys__Asked: {
            /**
             * Options
             * @description For parseCreationOptionsFromJSON or parseRequestOptionsFromJSON of the browser's PublicKeyCredential.
             */
            options: {
                [key: string]: unknown;
            };
        };
        /** Account */
        chargeweave__personal_data__Account: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            locale: components["schemas"]["Locale"];
            /** Email */
            email: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Email Verified At */
            email_verified_at: string | null;
        };
        /**
         * Asked
         * @description The assistant.
         */
        chargeweave__personal_data__Asked: {
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** Question */
            question: string;
            /** Answer */
            answer: string;
        };
        /** @enum {string} */
        chargeweave__power__State: "follows" | "asked" | "waits" | "saves" | "gives" | "offline" | "refuses" | "ignores";
        /** @enum {string} */
        chargeweave__readiness__State: "ready" | "on_track" | "at_risk" | "unknown" | "away";
        /** @enum {string} */
        chargeweave__tickets__Kind: "repair" | "maintenance" | "installation";
        /** @enum {string} */
        chargeweave__tickets__State: "open" | "in_progress" | "waiting" | "done";
        /** @description Such as 2027-01, by the clock in Germany. */
        chargeweave__uptime__Month: string;
        /** @enum {string} */
        chargeweave__uptime__State: "offline" | "faulted" | "unavailable";
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    getHealth: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description The database answers. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Health"];
                };
            };
            /** @description The database does not answer. */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Health"];
                };
            };
        };
    };
    signUp: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SignUp"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    verifyEmail: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TokenOnly"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The link is unknown, used or expired. */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    resendVerification: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EmailOnly"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    signIn: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SignIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SignedIn"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    signOut: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    forgotPassword: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EmailOnly"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    resetPassword: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ResetPassword"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The link is unknown, used or expired. */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getMe: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Me"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteMe: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    askForPasskey: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["chargeweave__passkeys__Asked"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    signInWithPasskey: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PasskeySignIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SignedIn"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    askToConfirm: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["chargeweave__passkeys__Asked"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    confirm: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Confirmation"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listPasskeys: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PasskeyOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addPasskey: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewPasskey"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PasskeyOut"];
                };
            };
            /** @description The link is unknown, used or expired. */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    askForNewPasskey: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["chargeweave__passkeys__Asked"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deletePasskey: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                passkey_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    copyMyData: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PersonalData"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    startSso: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StartSso"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StartedSso"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Something that it needs can't be reached. Try again soon. */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    takeSamlAnswer: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SamlAnswer"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SamlCode"];
                };
            };
            /** @description The link is unknown, used or expired. */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Something that it needs can't be reached. Try again soon. */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    finishSso: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FinishSso"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SignedIn"];
                };
            };
            /** @description The link is unknown, used or expired. */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Something that it needs can't be reached. Try again soon. */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listOrganisations: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrganisationOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    createOrganisation: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OrganisationName"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrganisationOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getOrganisation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrganisationOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteOrganisation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    changeOrganisation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OrganisationChange"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrganisationOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listMembers: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MemberOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    removeMember: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                user_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setMemberRole: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                user_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RoleChoice"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listInvitations: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvitationOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    invite: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Invite"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    revokeInvitation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                invitation_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    acceptInvitation: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AcceptInvitation"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrganisationOut"];
                };
            };
            /** @description The link is unknown, used or expired. */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listAuditLog: {
        parameters: {
            query?: {
                /** @description The last entry of the page before, for the next one. */
                before?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuditEntryOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    exportOrganisation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/zip": unknown;
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getBranding: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Brand"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setColour: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ColourIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Brand"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setLogo: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "image/png": string;
                "image/jpeg": string;
                "image/webp": string;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Brand"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It is too large. */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteLogo: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Brand"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getLogo: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                logo_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "image/png": unknown;
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listRoles: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoleOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addRole: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OwnRoleIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoleOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    changeRole: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                role_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OwnRoleIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteRole: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                role_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listApiKeys: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiKeyOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addApiKey: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ApiKeyIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NewApiKey"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteApiKey: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                key_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listWebhooks: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addWebhook: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewWebhook"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AddedWebhook"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteWebhook: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                webhook_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    changeWebhook: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                webhook_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WebhookChange"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listDeliveries: {
        parameters: {
            query?: {
                state?: components["schemas"]["DeliveryState"] | null;
                /** @description The last delivery of the page before, for the next one. */
                before?: string | null;
            };
            header?: never;
            path: {
                webhook_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeliveryOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    testWebhook: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                webhook_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    sendDeliveryAgain: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                webhook_id: string;
                delivery_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getSso: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SsoOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addDomain: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewDomain"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DomainOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    checkDomain: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                domain_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Something that it needs can't be reached. Try again soon. */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteDomain: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                domain_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setIdentityProvider: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OidcProviderIn"] | components["schemas"]["SamlProviderIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteIdentityProvider: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    requireSso: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SsoRequired"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    makeScimToken: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NewScimToken"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteScimToken: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listSites: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SiteWithCounts"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    createSite: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SiteIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SiteOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getSite: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SiteOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteSite: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    changeSite: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SiteIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SiteOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setStay: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StayIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SiteOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    arrangeSite: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SitePlan"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setTariff: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TariffIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SiteOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setGuests: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["GuestsIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SiteOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    shareSite: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SharedIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SiteOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listStations: {
        parameters: {
            query?: {
                site_id?: string[] | null;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StationOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    createStation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StationIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NewStation"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getStation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                station_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StationOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteStation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                station_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    renameStation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                station_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StationName"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StationOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setOutlet: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                station_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OutletIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StationOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    replaceStationPassword: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                station_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StationPassword"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getPlugAndCharge: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlugAndCharge"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    turnOnPlugAndCharge: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RootOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    turnOffPlugAndCharge: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addContract: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ContractIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ContractOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    renewContract: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                card_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ContractOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listCircuits: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CircuitOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addCircuit: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CircuitIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CircuitOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteCircuit: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                circuit_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    changeCircuit: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                circuit_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CircuitChange"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CircuitOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setBuilding: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                circuit_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BuildingIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CircuitOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    replaceMeterKey: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                circuit_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeterKey"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    measureBuilding: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
                circuit_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MeasurementIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    wireStation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                station_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WiringIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StationOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listBatteries: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BatteryOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setBattery: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                circuit_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BatteryIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    replaceBatteryKey: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                circuit_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BatteryKey"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    reportBattery: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
                circuit_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReportIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Order"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getSitePower: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SitePower"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    whatIf: {
        parameters: {
            query: {
                /** @description One of the last eight, by the German calendar. */
                day: string;
                /** @description Another size for the circuits nothing else feeds. */
                amps?: number | null;
                /** @description Another battery, or none with 0. */
                battery_kwh?: number | null;
                battery_kw?: number;
            };
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WhatIf"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listPrices: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Price"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listPriceLists: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PriceListOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addPriceList: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PriceListIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PriceListOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getPriceList: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                price_list_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PriceListOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    renamePriceList: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                price_list_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PriceListName"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PriceListOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deletePriceList: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                price_list_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    changePrices: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                price_list_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VersionIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PriceListOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    withdrawPrices: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                price_list_id: string;
                version_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setUsualPriceList: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UsualIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setPriceListOfSite: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Chosen"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setPriceListOfStation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                station_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Chosen"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    workOutPrice: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Example"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CostOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listCards: {
        parameters: {
            query?: {
                /** @description Part of the label or the number. */
                search?: string;
                /** @description Only those that may charge at partners' stations right now. */
                at_partners?: boolean;
                /** @description The last card of the page before, for the next one. */
                before?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CardOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addCard: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CardIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CardOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    changeCard: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                card_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CardChange"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CardOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteCard: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                card_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listVehicles: {
        parameters: {
            query?: {
                site_id?: string | null;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VehicleOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addVehicle: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VehicleIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VehicleOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getVehicle: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                vehicle_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VehicleOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    changeVehicle: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                vehicle_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VehicleIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VehicleOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteVehicle: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                vehicle_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setTimetable: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                vehicle_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TimetableIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VehicleOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getReadiness: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReadinessOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listChargingSessions: {
        parameters: {
            query?: {
                station_id?: string | null;
                vehicle_id?: string | null;
                site_id?: string | null;
                /** @description Only those that go on right now. */
                ongoing?: boolean;
                /** @description The last session of the page before, for the next one. */
                before?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChargingSessionOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getChargingSession: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChargingSessionOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setWish: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WishChange"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChargingSessionOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listReadings: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReadingOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listPowerReasons: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PowerReasonOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getSessionCosts: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessionCosts"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listLedger: {
        parameters: {
            query?: {
                month?: components["schemas"]["chargeweave__ledger__Month"] | null;
                site_id?: string | null;
                session_id?: string | null;
                /** @description Part of a site's or station's name. */
                q?: string | null;
                /** @description The last one of the page before, for the next one. */
                before?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LedgerTransactionOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listBalances: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Balance"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    exportLedger: {
        parameters: {
            query: {
                /** @description In which it was booked, such as 2027-01, by the clock in Germany. */
                month: string;
                /** @description One line for each booking, or one for each account that it touches, with debit and credit, as programs for accounting read it. */
                lines?: "bookings" | "accounts";
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/csv": unknown;
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listRevenue: {
        parameters: {
            query: {
                year: number;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Revenue"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listPayments: {
        parameters: {
            query?: {
                session_id?: string | null;
                /** @description The last one of the page before, for the next one. */
                before?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaymentOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    reconcilePayments: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Reconciliation"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getInvoiceDetails: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvoiceDetailsIO"] | null;
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setInvoiceDetails: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InvoiceDetailsIO"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvoiceDetailsIO"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getInvoice: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                invoice_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/pdf": unknown;
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getAgreement: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgreementOut"] | null;
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setAgreement: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AgreementIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgreementOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteAgreement: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listStatements: {
        parameters: {
            query?: {
                /** @description The last one of the page before, for the next one. */
                before?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StatementOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getStatement: {
        parameters: {
            query?: {
                language?: "en" | "de";
            };
            header?: never;
            path: {
                statement_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/pdf": unknown;
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    findGuestSites: {
        parameters: {
            query: {
                south: number;
                west: number;
                north: number;
                east: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuestSites"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getGuestSite: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuestSiteDetails"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getGuestPoint: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                code: string;
                evse: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuestPoint"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    payAsGuest: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                code: string;
                evse: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PayIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PayOut"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Something that it needs can't be reached. Try again soon. */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getGuestPayment: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuestPayment"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    stopAsGuest: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuestPayment"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    tellGuestPhone: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PhoneIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getGuestInvoice: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
                invoice_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/pdf": unknown;
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    emailGuestInvoices: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SendTo"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Something that it needs can't be reached. Try again soon. */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    commandStation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                station_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StartCharging"] | components["schemas"]["StopCharging"] | components["schemas"]["Unlock"] | components["schemas"]["Restart"] | components["schemas"]["SetAvailability"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommandOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getStationCommand: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                station_id: string;
                command_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommandOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    reserve: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                station_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReservationIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommandOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    cancelReservation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                reservation_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommandOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listReservations: {
        parameters: {
            query?: {
                /** @description Only those at this site. */
                site_id?: string | null;
                /** @description Only those of this station. */
                station_id?: string | null;
                /** @description Only those for this vehicle. */
                vehicle_id?: string | null;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReservationOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listMessages: {
        parameters: {
            query?: {
                /** @description In the words of OCPP, such as Authorize. */
                action?: string | null;
                /** @description False: from the gateway. */
                from_station?: boolean | null;
                /** @description Only what was said about this charging session. */
                session_id?: string | null;
                /** @description The last message of the page before, for the next one. */
                before?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                station_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MessageOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    followChanges: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": unknown;
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listAlarms: {
        parameters: {
            query?: {
                open?: boolean | null;
                /** @description Only those of one station, without those of its site. */
                station_id?: string | null;
                /** @description The last alarm of the page before, for the next one. */
                before?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlarmOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    countAlarms: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlarmCount"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getAlarm: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                alarm_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlarmOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    takeAlarm: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                alarm_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getAlarmSettings: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlarmSettings"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setAlarmRules: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AlarmRules"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    emailMeAlarms: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EmailMe"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listChecklists: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChecklistOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addChecklist: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChecklistIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChecklistOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    changeChecklist: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                checklist_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChecklistIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChecklistOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteChecklist: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                checklist_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listParts: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PartOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addPart: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PartIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PartOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    changePart: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                part_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PartIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PartOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deletePart: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                part_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listPartPlaces: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlaceOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addPartPlace: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PlaceIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlaceOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    changePartPlace: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PlaceIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlaceOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deletePartPlace: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                place_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listPartMovements: {
        parameters: {
            query?: {
                part_id?: string | null;
                skip?: number;
                limit?: number;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MovementOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    movePart: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                movement_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewMovement"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PartOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listTickets: {
        parameters: {
            query?: {
                done?: boolean;
                /** @description Only those of the person asking. */
                mine?: boolean;
                site_id?: string | null;
                station_id?: string | null;
                skip?: number;
                limit?: number;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addTicket: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewTicket"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketStory"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getTicket: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ticket_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketStory"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    changeTicket: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ticket_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TicketChange"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketStory"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    useChecklist: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ticket_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChecklistChoice"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketStory"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    dropChecklist: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ticket_id: string;
                copy_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketStory"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    answerStep: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ticket_id: string;
                step_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StepAnswer"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketStory"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getPhoto: {
        parameters: {
            query?: {
                /** @description 480 pixels at most, for lists. */
                small?: boolean;
            };
            header?: never;
            path: {
                ticket_id: string;
                photo_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "image/jpeg": string;
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    addPhoto: {
        parameters: {
            query?: {
                /** @description The step of a checklist that it belongs to. */
                step_id?: string | null;
            };
            header?: never;
            path: {
                ticket_id: string;
                photo_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "image/jpeg": string;
                "image/png": string;
                "image/webp": string;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketStory"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It is too large. */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deletePhoto: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ticket_id: string;
                photo_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketStory"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    usePart: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ticket_id: string;
                use_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PartUse"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketStory"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    giveBackPart: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ticket_id: string;
                use_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TicketStory"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listBulkCommands: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BulkOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    commandStations: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BulkIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BulkOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getBulkCommand: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                bulk_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BulkOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listBulkStations: {
        parameters: {
            query?: {
                /** @description Only those that are so far. */
                status?: components["schemas"]["CommandStatus"][] | null;
                /** @description The last station of the page before, for the next one. */
                after?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                bulk_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BulkStation"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    stopBulkCommand: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                bulk_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listFirmware: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ModelOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listFirmwareCampaigns: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    startFirmwareCampaign: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getFirmwareCampaign: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                campaign_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listFirmwareUpdates: {
        parameters: {
            query?: {
                /** @description Only those that are so far. */
                status?: components["schemas"]["UpdateStatus"][] | null;
                skip?: number;
                limit?: number;
            };
            header?: never;
            path: {
                campaign_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UpdateOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    changeFirmwareCampaign: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                campaign_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignChange"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listModelSettings: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ModelSettingsOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setModelSettings: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ModelSettingsIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ModelSettingsOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listDifferentStations: {
        parameters: {
            query: {
                vendor: string;
                model: string;
                skip?: number;
                limit?: number;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DifferentStation"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listStationSettings: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                station_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StationSettingOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setStationSettingsBack: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SetBack"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SetBackOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getUptime: {
        parameters: {
            query: {
                /** @description Such as 2027-01, by the clock in Germany. */
                month: string;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UptimeOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getSiteUptime: {
        parameters: {
            query: {
                /** @description Such as 2027-01, by the clock in Germany. */
                month: string;
            };
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PointUptime"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getStationUptime: {
        parameters: {
            query: {
                /** @description Such as 2027-01, by the clock in Germany. */
                month: string;
            };
            header?: never;
            path: {
                station_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PointUptime"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listDowntimes: {
        parameters: {
            query: {
                /** @description Such as 2027-01, by the clock in Germany. */
                month: string;
            };
            header?: never;
            path: {
                station_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Downtime"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    exportUptime: {
        parameters: {
            query: {
                /** @description Such as 2027-01, by the clock in Germany. */
                month: string;
                /** @description One line for each charging point, or one for each time that a station or connector was out of use, which is what the figures are made of. */
                lines?: "points" | "downtimes";
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/csv": unknown;
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listMaintenance: {
        parameters: {
            query?: {
                month?: components["schemas"]["chargeweave__uptime__Month"] | null;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MaintenanceOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    planMaintenance: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewMaintenance"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MaintenanceOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    endMaintenance: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                maintenance_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getUsage: {
        parameters: {
            query: {
                step?: "day" | "week" | "month";
                site_id?: string | null;
                /** @description By the clock in Germany, as all days here. */
                first: string;
                /** @description It counts too. At most 366 days in all. */
                last: string;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UsageOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    exportUsage: {
        parameters: {
            query: {
                site_id?: string | null;
                /** @description By the clock in Germany, as all days here. */
                first: string;
                /** @description It counts too. At most 366 days in all. */
                last: string;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/csv": unknown;
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getForecast: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Forecast"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    planGrowth: {
        parameters: {
            query?: {
                /** @description More cars, in percent. */
                growth?: number;
                /** @description So many minutes a car waits for a free one. */
                patience?: number;
                /** @description Charging points to work out the connection for. */
                points?: number | null;
            };
            header?: never;
            path: {
                site_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GrowthPlan"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getAssistant: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Assistant"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setAssistant: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AssistantChoice"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listConversations: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConversationOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getConversation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                conversation_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConversationStory"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    deleteConversation: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                conversation_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    askQuestion: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewQuestion"];
            };
        };
        responses: {
            /** @description Server-sent events. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": components["schemas"]["AnswerEvent"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listInvestigations: {
        parameters: {
            query?: {
                alarm_id?: string | null;
                ticket_id?: string | null;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvestigationOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    investigate: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewInvestigation"];
            };
        };
        responses: {
            /** @description Server-sent events. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": components["schemas"]["AnswerEvent"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Too many tries. */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getRoaming: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoamingOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    setRoaming: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewRoamingParty"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoamingParty"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listPartners: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PartnerOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    invitePartner: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewPartner"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PartnerInvitation"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    joinPartner: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InvitedBy"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PartnerOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    endPartner: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                partner_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    commandPartner: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StartThere"] | components["schemas"]["StopThere"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PartnerCommandOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It conflicts with how things are now. */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getPartnerCommand: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                order_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PartnerCommandOut"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listPartnerSites: {
        parameters: {
            query?: {
                /** @description Words of the name, address or partner. */
                search?: string;
                offset?: number;
                limit?: number;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PartnerSite"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    getPartnerSite: {
        parameters: {
            query: {
                country_code: string;
                party_id: string;
                id: string;
            };
            header?: never;
            path: {
                partner_id: string;
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PartnerSiteDetails"];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listPartnerSessions: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PartnerSessionOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    listPartnerBills: {
        parameters: {
            query?: {
                /** @description Only those with a problem that weren't taken back. */
                wrong?: boolean;
                /** @description The last one of the page before, for the next one. */
                before?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PartnerBillOut"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Not allowed. */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    search: {
        parameters: {
            query: {
                q: string;
            };
            header?: never;
            path: {
                organisation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Hit"][];
                };
            };
            /** @description Not signed in, or the sign-in details are wrong. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description It does not exist, or not for the person asking. */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
            /** @description Some fields are missing or not valid. */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProblemBody"];
                };
            };
        };
    };
    onSessionStarted: {
        parameters: {
            query?: never;
            header: {
                /** @description The same with every try, so that you can tell if you have it. */
                "webhook-id": string;
                /** @description When it was sent, in seconds since 1970. Refuse old ones. */
                "webhook-timestamp": number;
                /** @description `v1,` and the HMAC-SHA256 of `{webhook-id}.{webhook-timestamp}.{body}` in Base64. The key is what comes after `whsec_` in the webhook's secret, read as Base64. */
                "webhook-signature": string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WebhookMessage"];
            };
        };
        responses: {
            /** @description Any status from 200 to 299 says that you have it. */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description It is sent again, for about three days. With 410 the webhook is told nothing more. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    onSessionEnded: {
        parameters: {
            query?: never;
            header: {
                /** @description The same with every try, so that you can tell if you have it. */
                "webhook-id": string;
                /** @description When it was sent, in seconds since 1970. Refuse old ones. */
                "webhook-timestamp": number;
                /** @description `v1,` and the HMAC-SHA256 of `{webhook-id}.{webhook-timestamp}.{body}` in Base64. The key is what comes after `whsec_` in the webhook's secret, read as Base64. */
                "webhook-signature": string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WebhookMessage"];
            };
        };
        responses: {
            /** @description Any status from 200 to 299 says that you have it. */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description It is sent again, for about three days. With 410 the webhook is told nothing more. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    onSessionBilled: {
        parameters: {
            query?: never;
            header: {
                /** @description The same with every try, so that you can tell if you have it. */
                "webhook-id": string;
                /** @description When it was sent, in seconds since 1970. Refuse old ones. */
                "webhook-timestamp": number;
                /** @description `v1,` and the HMAC-SHA256 of `{webhook-id}.{webhook-timestamp}.{body}` in Base64. The key is what comes after `whsec_` in the webhook's secret, read as Base64. */
                "webhook-signature": string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WebhookMessage"];
            };
        };
        responses: {
            /** @description Any status from 200 to 299 says that you have it. */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description It is sent again, for about three days. With 410 the webhook is told nothing more. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    onAlarmRaised: {
        parameters: {
            query?: never;
            header: {
                /** @description The same with every try, so that you can tell if you have it. */
                "webhook-id": string;
                /** @description When it was sent, in seconds since 1970. Refuse old ones. */
                "webhook-timestamp": number;
                /** @description `v1,` and the HMAC-SHA256 of `{webhook-id}.{webhook-timestamp}.{body}` in Base64. The key is what comes after `whsec_` in the webhook's secret, read as Base64. */
                "webhook-signature": string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WebhookMessage"];
            };
        };
        responses: {
            /** @description Any status from 200 to 299 says that you have it. */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description It is sent again, for about three days. With 410 the webhook is told nothing more. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    onAlarmClosed: {
        parameters: {
            query?: never;
            header: {
                /** @description The same with every try, so that you can tell if you have it. */
                "webhook-id": string;
                /** @description When it was sent, in seconds since 1970. Refuse old ones. */
                "webhook-timestamp": number;
                /** @description `v1,` and the HMAC-SHA256 of `{webhook-id}.{webhook-timestamp}.{body}` in Base64. The key is what comes after `whsec_` in the webhook's secret, read as Base64. */
                "webhook-signature": string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WebhookMessage"];
            };
        };
        responses: {
            /** @description Any status from 200 to 299 says that you have it. */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description It is sent again, for about three days. With 410 the webhook is told nothing more. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    onTicketAdded: {
        parameters: {
            query?: never;
            header: {
                /** @description The same with every try, so that you can tell if you have it. */
                "webhook-id": string;
                /** @description When it was sent, in seconds since 1970. Refuse old ones. */
                "webhook-timestamp": number;
                /** @description `v1,` and the HMAC-SHA256 of `{webhook-id}.{webhook-timestamp}.{body}` in Base64. The key is what comes after `whsec_` in the webhook's secret, read as Base64. */
                "webhook-signature": string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WebhookMessage"];
            };
        };
        responses: {
            /** @description Any status from 200 to 299 says that you have it. */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description It is sent again, for about three days. With 410 the webhook is told nothing more. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    onTicketChanged: {
        parameters: {
            query?: never;
            header: {
                /** @description The same with every try, so that you can tell if you have it. */
                "webhook-id": string;
                /** @description When it was sent, in seconds since 1970. Refuse old ones. */
                "webhook-timestamp": number;
                /** @description `v1,` and the HMAC-SHA256 of `{webhook-id}.{webhook-timestamp}.{body}` in Base64. The key is what comes after `whsec_` in the webhook's secret, read as Base64. */
                "webhook-signature": string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WebhookMessage"];
            };
        };
        responses: {
            /** @description Any status from 200 to 299 says that you have it. */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description It is sent again, for about three days. With 410 the webhook is told nothing more. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    onInvoiceIssued: {
        parameters: {
            query?: never;
            header: {
                /** @description The same with every try, so that you can tell if you have it. */
                "webhook-id": string;
                /** @description When it was sent, in seconds since 1970. Refuse old ones. */
                "webhook-timestamp": number;
                /** @description `v1,` and the HMAC-SHA256 of `{webhook-id}.{webhook-timestamp}.{body}` in Base64. The key is what comes after `whsec_` in the webhook's secret, read as Base64. */
                "webhook-signature": string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WebhookMessage"];
            };
        };
        responses: {
            /** @description Any status from 200 to 299 says that you have it. */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description It is sent again, for about three days. With 410 the webhook is told nothing more. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    onWebhookTest: {
        parameters: {
            query?: never;
            header: {
                /** @description The same with every try, so that you can tell if you have it. */
                "webhook-id": string;
                /** @description When it was sent, in seconds since 1970. Refuse old ones. */
                "webhook-timestamp": number;
                /** @description `v1,` and the HMAC-SHA256 of `{webhook-id}.{webhook-timestamp}.{body}` in Base64. The key is what comes after `whsec_` in the webhook's secret, read as Base64. */
                "webhook-signature": string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WebhookTest"];
            };
        };
        responses: {
            /** @description Any status from 200 to 299 says that you have it. */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description It is sent again, for about three days. With 410 the webhook is told nothing more. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
}
