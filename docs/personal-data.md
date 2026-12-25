# Personal data

What Chargeweave stores about people, for how long, and how it goes away. Whoever runs the server and the organisations on it stay responsible for what they enter, and for telling their people.

## What people can do themselves

On the page **Your account**:

- **Get a copy** (`copyMyData`): a JSON file with the account, sign-ins, passkeys, organisations, and what the person did there: entries of the history, notes, checklist steps, photos (only when they were taken), spare parts, and questions to the assistant. Organisations that the person has left aren't in it.
- **Delete the account** (`deleteMe`): needs the password or a passkey again, or a sign-in from the last ten minutes. The only owner of an organisation has to make somebody else an owner first.

What a person did for an organisation stays there, because others rely on it: a repair was done, a price was changed. It no longer says who it was. The email address also disappears from the history and from open invitations. Free texts, such as a note on a ticket, stay as they were written, even if they name somebody.

## What organisations can do

Owners find both under **Settings**:

- **Export everything** (`exportOrganisation`): a ZIP file with one file per table, one JSON object per line, and the photos of tickets. Passwords, keys, tokens and other secrets are left out, and so are conversations with the assistant, which only whoever had them can see. At most 10 a day.
- **Delete the organisation** (`deleteOrganisation`): needs the password or a passkey again, like deleting an account. It is refused while a guest's payment isn't settled, or while a roaming partner is connected. All owners get an email.

Once it is deleted, nobody has access, its API keys, webhooks and single sign-on are gone, and it isn't on the public map. The rest follows within minutes: sites, stations, sessions, cards, vehicles, tickets, photos and the history. Members keep their accounts.

The books stay, because businesses have to be able to show them: the ledger, invoices, payments and statements for site owners. Nobody can open them on the website any more, but guests still get their invoices with the link they have. They are deleted once 10 whole years have passed after the year of the deletion. An organisation without any books goes at once. Bills from and to roaming partners aren't kept, so export them first.

A station that was charging goes on by its last limit, and can't connect again.

## How long things are kept

The server clears out once an hour.

| What | Kept for |
|---|---|
| Sign-ins | 30 days, or until signing out; 12 hours with single sign-on |
| Links in emails | 1 hour for a new password, 24 hours to confirm an address, 7 days for an invitation |
| Which card or vehicle charged | 24 months after the session began. Each organisation can choose 1 to 120 months, or never to forget it, under Settings. Energy, times and costs stay. |
| Messages from and to stations | 30 days |
| Messages to webhooks | 30 days |
| Conversations with the assistant | 90 days after the last question |
| The history of an organisation | 3 years |
| The address of a guest's phone, for messages about charging | 30 days |
| Card payments that came to nothing | 90 days |
| Card payments and their invoices, with a name and address if the guest gave them | until 10 whole years have passed after the year they are from |
| Cards, vehicles, tickets and photos | until the organisation deletes them |
| Bills from and to roaming partners, with the number of the card or contract | until the organisation is deleted |
| The ledger | for good, or until 10 whole years after the organisation was deleted. It names sites and stations, but nobody. |

Invoices are kept that long because businesses have to be able to show them. Where another period applies, change `forget_people()` in a migration of your own.

Card numbers of guests never reach Chargeweave: Stripe takes the payment. [What goes to an AI model](assistant.md#what-goes-to-the-model) is a page of its own.

[Backups](../deploy/README.md#back-it-up) still have what was deleted, for as long as they are kept, which is about 14 days unless you change it. After going back to an earlier time, accounts and organisations that were deleted since are there again and have to be deleted once more.
