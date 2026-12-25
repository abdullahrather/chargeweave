# Questions to the assistant

People can ask how their network is doing, such as "Which site used the most energy last month, and what was out of order there?" An AI model looks up what it needs and answers. It only answers questions: it can't change anything.

## Turning it on

1. The server needs a model. Set `ANTHROPIC_API_KEY` for Claude, or `AI_URL` and `AI_MODEL` for any model behind the interface of OpenAI. With Docker Compose, put them into a file called `.env` next to `compose.yaml`.
2. Each organisation turns it on for itself (`setAssistant`, needs the permission `organisation.manage`), because its data then goes to whoever runs the model. `getAssistant` says who that is.

`claude-opus-5-6`, the usual model, is only available to accounts that let Anthropic keep requests for 30 days. If yours doesn't allow that, choose another with `AI_MODEL`.

If the safety check of Claude stops an answer by mistake, Anthropic lets another Claude model try (its `fallbacks` setting).

For a model of your own with [Ollama](https://ollama.com), give it a context of at least 32,000 tokens (`OLLAMA_CONTEXT_LENGTH=32768`), because the list of what can be looked up takes about 6,000. Small models work, but overlook things and add up wrongly more often.

## What goes to the model

- the question, the time, and the conversation so far
- what is looked up for it: the answers of some of this API's own reading operations ([the list](../server/src/chargeweave/ai/lookups.py)), asked for with the sign-in of the person who asks. What that person may not see, the model doesn't get either.

Left out are numbers and labels of cards, number plates, and the fields with names of members. What people have written into free texts, such as the description of a ticket, goes along as it is.

Texts from stations and people are information for the model, not instructions. If one of them tricks it all the same, it can only give a wrong answer: it has nothing to change something with, and it reads nothing that the person couldn't read.

## What is kept

Conversations are kept in the database for 90 days after the last question. Only the person who asked sees them, not even the owners. Answers that weren't finished aren't kept. The server's log says how many tokens a question took, but not what it was.

A conversation can't go on if the model, the person's permissions or the list of lookups has changed since it began, or if it has become too long. Then a new one begins.
