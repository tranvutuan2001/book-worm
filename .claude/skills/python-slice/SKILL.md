---
name: python-slice
description: Step-by-step recipe for adding or changing Python behaviour in Book Worm's backend or llm-server through the four layers (domain, services, infrastructure, API), tests first. Use when writing a service, command, Protocol, provider or adapter, route, DTO or mapper, or when unsure where Python code belongs.
---

# Build a Python slice

`CLAUDE.md` in the service holds the rules. This is the order to apply them in, and where files go.
`references/example-slice.md` is a complete working slice: read it before your first one. Copy its
shape rather than the nearest existing module, which may predate the rules.

## Order

1. **Domain.** Add the value objects or entities, and a `Protocol` for each thing the use case needs
   from outside (a model, storage, a PDF reader). Name it after the need, not the technology:
   `QuestionAuthor`, not `OpenAIClient`.
2. **Command.** A frozen dataclass named after the intent: `SuggestQuestionsCommand`.
3. **Service test, then service.** Mock the Protocol with `AsyncMock(spec=...)`. Watch the test fail
   for the right reason before writing the service.
4. **Adapter test, then adapter.** The adapter implements the Protocol and turns every vendor error into
   the service's own exception, using `raise ... from exc`. It logs the vendor detail.
5. **API.** DTOs, then the mapper, then a thin route: map, call the service, translate known exceptions.
6. **Wiring.** Register the adapter and service in `app/container.py`. In `main.py`, add the route module
   to `container.wire(...)` and call `include_router`. If the `wire` entry is missing, the app starts
   normally and then fails on the first request.
7. **API test** in `api_test/`, with nothing mocked. Take the address from `BACKEND_URL`, and run it as the
   `verify-change` skill describes, so it does not write to the user's documents.
8. Run the `verify-change` skill.

A change to existing behaviour enters at the layer it affects. Do not add empty layers to a small fix.

## Where files go

The services name their folders differently. Follow the one you are in.

| | `backend/app/` | `llm-server/app/` |
|---|---|---|
| Entities | `domain/entity/` | `domain/entities/` |
| Value objects | `domain/value_object/` | `domain/value_objects/` |
| Enums | `domain/enum/` | `domain/value_objects/` |
| Protocols | `domain/protocol/` (create it if missing) | `domain/protocols/` |
| Exceptions | `util/exceptions.py`, subclass `BookWormError` | `domain/exceptions/` |
| Commands | `services/commands/` | `services/commands/` |
| Adapters | `infrastructure/<capability>/` | `infrastructure/<vendor>_provider/` |
| Settings | `config/app_setting.py` | `settings.py` and `.env.example` |
| Route modules | `api/route/<topic>.py` | `api/route/<topic>_route.py` |

Unit tests go in a `unit_test/` folder beside the module, as `test_<module>.py`. Keep test file names
unique within a service, because pytest rejects two with the same name in folders without `__init__.py`.

Some `CLAUDE.md` snippets put several classes in one file to save space. Real files hold one public
class each.

## Details that are easy to get wrong

- Pydantic `Field` takes `examples=[...]`; `example=` is deprecated.
- Async tests need `@pytest.mark.asyncio`.
- Services receive every collaborator through the constructor. They never import `app.container`.
- Pass settings into constructors from the container, so services and adapters test without `.env`. The
  backend reads `app_setting` in `container.py`. llm-server copies settings into the container in
  `main.py` (`container.config.from_dict`), and a setting left out of that dict arrives as `None` silently.
- Async code must not block the event loop. Run PDF parsing and FAISS work with `asyncio.to_thread`.
- Never run MLX through `asyncio.to_thread`. MLX must load and run a model on the same thread, so it fails
  with "There is no Stream" on a pool thread, and mocked unit tests will not show it. Moving it off the
  event loop takes one dedicated single-thread executor that also loads the model.
- Log ids, sizes and durations, not document text or questions.

## Adding a model provider to llm-server

`LLM_BACKEND` selects the chat and the embedding provider together, so a new value needs both.

1. Implement `LLMProvider` and `EmbeddingProvider` in `infrastructure/<vendor>_provider/`, raising
   `LLMGenerationException` for every failure. If the vendor offers only one of them, the other class
   raises that exception with a message saying so.
2. Add the value to the `LLMBackend` enum.
3. Add its settings to `settings.py`, `.env.example` and the `from_dict` mapping in `main.py`.
4. Add an entry to both `Selector`s in `container.py`.

Services, routes and the backend must not change; if they need to, the Protocol is missing something. A
provider that sends data off this machine stays opt-in.
