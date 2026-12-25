# How it is protected

What Chargeweave protects, from whom, and what it doesn't. Found a hole? [SECURITY.md](../SECURITY.md) says how to report it.

## What is at stake

| What | What could go wrong |
|---|---|
| Fuses and cars | Somebody makes stations draw more than a circuit holds, or keeps cars from charging |
| Money | A session costs the wrong amount, or somebody else pays for it |
| People | Who charged where and when gets out |
| Keys | Of stations, programs, partners, identity providers and cars |

## Who may come near it, and what stops them

**Anybody on the internet**

- Passwords are kept as Argon2id hashes. Links in emails, sessions, API keys and the passwords of stations are long random values, and the database has only their hashes.
- Tries are counted in the database, so for all processes together: 10 sign-ins in 15 minutes for an account from one network, and 50 from one network whatever the account. Answers to a wrong password and an unknown address are the same.
- A request may have 1.5 MB, a photo 8 MB. What is longer is cut off while it arrives, before anybody has signed in.
- The website keeps the session in a cookie that scripts can't read, and its content policy names where scripts, pictures and connections may come from.

**Somebody in another organisation**

- PostgreSQL's row-level security shows the server only the rows of the organisation that a request is for. A query that forgets to filter gets nothing of the others. The server refuses to start with a login that these rules don't apply to.
- Tests try to cross over on every table and every route, and a new table without the rules fails them.

**A member who may do little**

- Each route names the permission it needs. Nobody can give out, or take from others, more than they may do themselves, and API keys can't manage members, roles or keys.
- The server can add to the history and the ledger, but not change what is there. Only functions of the database take out names and what is too old.

**A charging station, or somebody with its password**

- It speaks only for itself. Everything that it sends counts for the station that signed in, whatever the message says.
- A message may have 256 kB. One that makes no sense gets an error, and the messages before and after it count. All of them can be read again for 30 days.
- Connections that haven't signed in yet have a limit of their own, and each place is free again as soon as somebody is turned away.
- Load management counts with the most that a station could take: every limit that it may have heard of, until it has agreed to a new one. Stations also get a limit for when they lose the connection. A station that agrees and then takes more is beyond that, so the fuses still have to be there.

**Partners, identity providers and receivers of webhooks**

- The server only asks addresses that everybody can reach, over TLS. It looks at the address it really connects to, not only at the name, so nobody can use it to look around in its own network.
- What they send is signed or comes with a key, and both are checked before anything is done with it. An identity provider speaks only for domains that the organisation has shown to be its own.
- What we need to keep of their keys is encrypted with `SECRETS_KEY`, which isn't in the database.

**Somebody who gets a copy of the database**

- They can read what is in it, except for passwords, sessions and keys. So keep backups as safe as the server itself, and `SECRETS_KEY` somewhere else.

**An AI model that was talked into something**

- It has the rights of the person who asks, can only read, and what it writes is shown as text. [More about that](assistant.md).

## What isn't protected

Better to know than to find out:

- **Floods.** Limits keep one visitor from using up everything, but not thousands of them together. That takes a service in front of the server.
- **Guessing from many networks.** Tries are counted for each account and network. Somebody with many networks gets as many times ten tries. Passkeys and single sign-on don't have this problem.
- **Scripts in the website's pages.** The content policy allows scripts inside a page, because Next.js puts some there. Nothing that people enter is shown as HTML, but the policy wouldn't stop it if that went wrong.
- **An organisation speaks for its domains.** Whoever controls an organisation's identity provider can sign in as anybody with an address in its domains, also in other organisations these people belong to, unless those only allow their own provider. A domain is checked when it is added, and not again later.
- **The server's own login** can read accounts and sessions of all organisations, because signing in comes before knowing the organisation. Row-level security doesn't help there.
- **Stations without TLS.** The server takes `ws://` too, for trying it out. The set-ups in [`deploy/`](../deploy/README.md) take stations over TLS. They sign in with a password (security profile 2); certificates of stations are only used for Plug and Charge, not for signing in.
- **Whoever runs the server** can see and change everything.

## How it is checked

| What | When |
|---|---|
| Tests that try to cross between organisations, roles and stations | every pull request |
| [CodeQL](https://codeql.github.com) reads the code | every pull request |
| Known holes in libraries (`pip-audit`, `npm audit`) | every week, and when they change |
| Known holes in the images ([Trivy](https://trivy.dev)): none may be left that is serious and has a fix | every week, and when a Dockerfile changes |
| A [fuzzer](../interop/README.md#questions-nobody-thought-of) asks the API what its contract allows and what it doesn't | every week, and when a Dockerfile changes |

In December 2026, before version 0.17, the parts most at risk were read once more, by the same hands that wrote them, and the website was scanned from outside with [ZAP](https://www.zaproxy.org), which found nothing serious. It led to these fixes, each with a test where one is possible:

- The size of a request had no limit before signing in.
- Strangers could take all the places for connections that haven't signed in yet, for 30 seconds each, and so keep stations out.
- Some IPv6 addresses of internal networks counted as public.
- A zero byte in a text, or an impossible name of a server, ended in an error of the server's own.
- A function of the database could be called by every login.
- The website's image had tools in it that it never uses, with known holes.

Nobody from outside has checked it yet, and there was no penetration test.
