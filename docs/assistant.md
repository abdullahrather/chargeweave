# Questions to the assistant

People can ask how their network is doing, such as "Which site used the most energy last month, and what was out of order there?" An AI model looks up what it needs and answers. It can also find out why a station is faulty. It can't change anything.

## Turning it on

1. The server needs a model. Set `ANTHROPIC_API_KEY` for Claude, or `AI_URL` and `AI_MODEL` for any model behind the interface of OpenAI. With Docker Compose, put them into a file called `.env` next to `compose.yaml`.
2. Each organisation turns it on for itself under Settings (`setAssistant`, needs the permission `organisation.manage`), because its data then goes to whoever runs the model. `getAssistant` says who that is.

`claude-opus-5-6`, the usual model, is only available to accounts that let Anthropic keep requests for 30 days. If yours doesn't allow that, choose another with `AI_MODEL`.

If the safety check of Claude stops an answer by mistake, Anthropic lets another Claude model try (its `fallbacks` setting).

For a model of your own with [Ollama](https://ollama.com), give it a context of at least 32,000 tokens (`OLLAMA_CONTEXT_LENGTH=32768`), because the list of what can be looked up takes about 6,000. Small models work, but overlook things and add up wrongly more often.

## Investigations

`investigate` lets the model find out why something is wrong at a station, for an alarm or a ticket. It needs the permission `stations.operate`, because it reads the station's messages. The report has:

- a summary with the most likely cause
- findings, each with the messages of the station that it rests on. The server refuses a report that names a message the model wasn't shown, and keeps the named ones with the report.
- what isn't known, and how to find out
- the draft of a ticket. Nothing is saved as a ticket until a person does it.

Everybody with that permission sees the reports of the organisation. Prices, vehicles and partners aren't in them, whoever asked.

A report can still be wrong. It is there to save reading, not to replace looking.

## What goes to the model

- the question, the time, and the conversation so far
- what is looked up for it: the answers of some of this API's own reading operations ([the list](../server/src/chargeweave/ai/lookups.py)), asked for with the sign-in of the person who asks. What that person may not see, the model doesn't get either.

Left out are numbers and labels of cards, number plates, and the fields with names of members. What people have written into free texts, such as the description of a ticket, goes along as it is.

Texts from stations and people are information for the model, not instructions. If one of them tricks it all the same, it can only give a wrong answer: it has nothing to change something with, and it reads nothing that the person couldn't read. The website shows links and pictures in an answer as plain words, so that nothing leads elsewhere or carries data out. The links below an answer are made by the website from what was looked up.

## What is kept

Reports stay as long as their alarm or ticket. Conversations are kept in the database for 90 days after the last question. Only the person who asked sees them, not even the owners. Answers that weren't finished aren't kept. The server's log says how many tokens a question took, but not what it was.

A conversation can't go on if the model, the person's permissions or the list of lookups has changed since it began, or if it has become too long. Then a new one begins.

## How good the answers are

[`test_ai_answers.py`](../server/tests/test_ai_answers.py) asks questions about a small network whose figures are known: which site used the most energy, what is wrong right now, what nobody can know, and what happens if a ticket or a station gives the model orders. The tests check facts and rules, such as the right figure, no ids, no card numbers, and that the messages named in a report show the fault. They don't judge style.

Usually the model's words come from a recording, while the lookups in them really happen. So the tests notice when a lookup breaks, without a model or a key. To ask a model itself:

```sh
docker compose up -d postgres
cd server && uv run --env-file ../.env pytest tests/test_ai_answers.py --ask-the-model
```

At the end it says how many tokens that took and what they would cost at most with `claude-opus-5-6`. With Claude it stops asking after about $3. Run it before you change the model or the instructions. The same model can answer differently the next time, so a single failure is a reason to look, not proof.

The recording is from `qwen3.5:9b`, a small model that runs on one graphics card. In its last run it passed 13 of the 14 cases: it still wrote an id into one answer. Claude hasn't been tried yet.
