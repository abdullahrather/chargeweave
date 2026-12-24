# Contributing

Thanks for looking at Chargeweave. Bug reports, ideas and pull requests are welcome.

## Issues

- **Bugs:** use the bug report form. Include the steps, the platform, what you expected and what happened.
- **Ideas:** use the feature request form, and describe the problem before the solution.
- **Security problems:** don't open an issue. Follow [SECURITY.md](SECURITY.md).

Never paste real data, such as drivers, charging sessions, invoices or keys, into an issue. Use made-up examples.

## Running it

Follow [Run it locally](README.md#run-it-locally) in the README. PostgreSQL runs in Docker; working on the server needs [uv](https://docs.astral.sh/uv/), which installs Python and the libraries, and the website and the app need Node.js. No paid service is needed.

## Pull requests

1. Open an issue first for anything bigger than a small fix, so we can agree on the approach.
2. Branch from `main`, named `feat/…`, `fix/…` or `docs/…`.
3. Keep the change to one thing. Unrelated tidying belongs in its own pull request.
4. Add or update tests. A fix comes with a test that fails without it.
5. Every text people see is in English and German.
6. After changing the API, run `uv run python -m chargeweave.openapi > ../api/openapi.json` in `server/`, then `npm run generate:api` in `web/` and in `app/`, and commit all of it.
7. A new table that belongs to an organisation needs `organisation_id` and a row-level security policy (see `migrations/versions/0002_organisations.py`). A test fails without them.
8. Use made-up companies, people, sites and cars in tests, examples and screenshots.
9. Run the checks before pushing (see [Checks](README.md#checks)).

## Commit messages and titles

Commits and pull request titles follow [Conventional Commits](https://www.conventionalcommits.org/): a type, an optional scope, and a short summary.

```
feat(server): add organisations and roles
fix(web): generate Next's route types before the typecheck
docs: explain the local set-up
```

Common types are `feat`, `fix`, `docs`, `test`, `refactor`, `ci` and `chore`. The pull request title matters most, because it becomes the commit on `main` when the pull request is squash-merged.

## Code of conduct

Taking part means following the [code of conduct](CODE_OF_CONDUCT.md).
