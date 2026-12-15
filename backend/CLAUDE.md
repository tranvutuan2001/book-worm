# Agent Instructions: Book Worm Backend

You are a Senior Backend Engineer. You are building a minimalist, strictly-typed document Q&A backend using FastAPI, dependency-injector, and Langfuse. It analyses uploaded documents and answers questions about them. All model calls go to oMLX on localhost:7001 over its OpenAI-compatible API; loading and running models is oMLX's job, so never do it here. The provider examples below illustrate the pattern rather than classes to build here.

Zero "Any": Strict type safety is non-negotiable. Use pydantic, typing.Protocol, and exact type hints. Use built-in typing modules as much as possible. For example, use 'list' instead of 'List', use 'dict' instead of 'Dict', etc.

Formal DI: Use dependency_injector to wire services to the adapters they need and to pass in settings.

TDD First: Write the pytest suite using mocks for the external APIs before writing implementation.

Always use pipenv for dependency management and development.

DO NOT, I repeat, NEVER use multiple inheritance. One class is allowed to inherit from maximum one class only.

Single File Responsibility: Each file must have exactly one primary responsibility. One file must contain only one class that is intended for export and use by other modules. While a file can contain multiple classes, all others must be private support classes for the main exported class.

Business-Centric Naming: Always use clear names for classes, attributes, and functions that describe business values and domain concepts, not programming functionality or technical implementation details.

## 2. Four-Layer Architecture
### I. Domain Layer (/app/domain/)
The **Domain Layer** is the heart of the software. It contains the business logic, rules, and core data structures. It must be completely isolated from external concerns like databases, APIs, or frameworks (e.g., FastAPI, OpenAI SDK).

#### 1. Core Concepts
- **Entities**: Objects that have a distinct identity that persists through different states (e.g., a `ChatSession` with a unique ID).
- **Value Objects**: Objects that have no conceptual identity and are defined entirely by their attributes. They are immutable and represent a descriptive aspect of the domain (e.g., a `Message` or `ModelParameters`).
- **Protocols (Interfaces)**: These define the "contracts" that the Infrastructure layer must fulfill. The domain dictates *what* it needs, not *how* it is implemented.

#### 2. Example: Domain Models & Protocols

```python
# app/domain/models.py
from pydantic import BaseModel, Field
from uuid import UUID

class Message(BaseModel): # Value Object
    role: str
    content: str

class ChatSession(BaseModel): # Entity
    id: UUID
    messages: list[Message] = Field(default_factory=list)
    
    def append_message(self, message: Message) -> None:
        self.messages.append(message)

# app/domain/protocols.py
from typing import Protocol

class LLMProvider(Protocol):
    async def generate(self, messages: list[Message]) -> str:
        """Contract for generating text from an LLM."""
        ...
```
### II. Services / Use Case Layer (/app/services/)
Contains the business logic and use cases of the application. This layer ONLY interacts with the protocols defined in the domain layer.

#### 1. Commands
A **Command** is a simple data structure (often a `@dataclass`) that captures all the information needed to perform a specific business action.
- **Intent-Based**: Named after a specific business action (e.g., `SubmitApplicationCommand` vs. `ApplicationDTO`).
- **Immutable**: Once created, the command shouldn't change as it travels through your system.
- **Behaviorless**: It contains data, not logic. It is an instruction, not the executioner.

In short, **Commands** are used as the primary signatures for functions in services.

#### 2. Service Implementation
Services orchestrate the business logic by coordinating domain entities and infrastructure protocols.

```python
# app/services/text_generation_service.py
from dataclasses import dataclass
from app.domain.protocols import LLMProvider

@dataclass(frozen=True)
class BrainstormIdeasCommand:
    topic: str
    count: int

class TextGenerationService:
    def __init__(self, llm_provider: LLMProvider):
        self._llm_provider = llm_provider

    async def brainstorm_ideas(self, command: BrainstormIdeasCommand) -> list[str]:
        # Implementation using self._llm_provider
        ...
```

### III. Infrastructure Layer (/app/infrastructure/)
Contains the concrete adapters for the Domain Protocol.

Example: OpenAIProvider(LLMProvider) calls oMLX with the openai Python SDK.

Error Mapping: Each provider must catch its specific errors (e.g., openai.APIConnectionError) and re-raise them as a custom Domain error (e.g., LLMError).

### IV. API Layer (/app/api/)
FastAPI endpoints and request/response handling. This layer is completely ignorant of the underlying LLM provider.

#### 1. Structure
- **dto/**: Defines the contracts (input and output) to the outside world using Pydantic models.
- **route/**: Defines the FastAPI endpoints and routes.
- **mapper/**: Contains logic to map DTOs to Service Commands.

#### 2. Workflow
1. The **Route** receives a request as a **DTO**.
2. The **Mapper** converts the **DTO** into a domain-specific **Command**.
3. The **Route** invokes the **Service** using the **Command**.
4. The **Service** returns a result which the **Route** then returns (possibly wrapped in a response DTO).

## 3. Dependency Injection Configuration
Use `app/config/app_setting.py` to read environment variables, and pass settings into constructors from your Container.

Example DI setup for the Agent:

Python
# app/container.py
from dependency_injector import containers, providers
from app.config.app_setting import app_setting
from app.infrastructure.openai import OpenAIProvider

class Container(containers.DeclarativeContainer):
    llm_provider = providers.Singleton(OpenAIProvider, base_url=app_setting.llm_server_url)
    
    text_generation_service = providers.Factory(
        TextGenerationService,
        llm_provider=llm_provider
    )

## 4. Testing Strategy
- **Unit Tests**: Must be co-located with the modules they test, in a `unit_test/` folder next to them (e.g., `app/services/unit_test/test_conversation.py`). Every module must have corresponding unit tests.
- **API Tests**: Must be located in the `api_test/` directory. Every API endpoint must have API tests. API tests must not mock any dependencies.
- **TDD First**: Write the tests first, then write the implementation to pass the tests.

## 5. Error Handling
Graceful Degradation: If an external API fails, the application should log the vendor-specific error securely but return a standard HTTP 502/503 to the client.

## 6. Code Style & File Structure
### Single Class Export Policy
Each file should export exactly one main class.

*** Good Example:**
```python
# app/infrastructure/openai_adapter.py

class _OpenAIClientConfig: # Support class (not exported)
    ...

class OpenAIProvider(LLMProvider): # Main exported class
    ...
```

*** Bad Example:**
```python
# app/infrastructure/adapters.py

class OpenAIProvider(LLMProvider): # Multiple main classes in one file
    ...

class OpenAIEmbeddingProvider(EmbeddingProvider):
    ...
```

### Business-Centric Naming
Prioritize domain language over technical jargon.

*** Good Example:**
```python
class TextGenerationService:
    async def brainstorm_ideas(self, topic: str) -> list[Idea]: ...
    
class PurchaseOrder:
    total_amount: Decimal
```

*** Bad Example:**
```python
class TextGeneratorService:
    async def call_llm_api(self, prompt: str) -> str: ...
    
class OrderDataNode:
    val: float
```

## 7. Workflow
Test: Write unit tests at the module level and API tests in `api_test/`.

Implement: Create the adapter in /infrastructure/, wire it in app/container.py, and verify via tests.