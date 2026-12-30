# Source catalog

Open only to audit attribution. IDs link citations to the [evidence and claim ledgers](source-guide.md).
All sources accessed 2026-09-24. Unknown publication dates are retained as unknown. Repeated canonical URLs are aliases, not extra independent evidence.

## M01

[Software Design Mastery public curriculum](https://arjancodes.com/mastery/)

ArjanCodes · outline-only · publication: not verified.

Limit: This is a public outline, not access to the paid lessons.

## M02

[Software Design Guide landing page](https://arjancodes.com/designguide/)

ArjanCodes · outline-only · publication: not verified.

Limit: No signup performed; actual guide not reviewed.

## M03

[Examples repository README](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/README.md)

ArjanCodes · full-text · publication: not verified.

Limit: Individual folders do not by themselves establish lesson dates or spoken recommendations.

## M04

[Value objects: validated numeric types](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/value/after_price.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Price is float-based, admits non-finite cases, and arithmetic does not automatically preserve its subclass; not a production money type.

## M05

[Value objects: email address](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/value/email_address.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Its short regex is illustrative, not complete email validation.

## M06

[Ports: domain data](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/ports/domain/models.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Frozen dataclasses do not imply recursively immutable fields or automatic runtime validation.

## M07

[Ports: use case](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/ports/domain/use_cases.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Its check-then-reserve sequence alone does not guarantee correctness under concurrent requests.

## M08

[Ports: inventory interface](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/ports/domain/ports.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: The method signatures do not specify atomicity or failure semantics; these need additional contracts.

## M09

[Ports: SQLAlchemy adapter](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/ports/adapters/sqlalchemy_inventory.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Code observation and limitation, not a statement that Arjan endorses production races.

## M10

[Unit of Work: SQLAlchemy lifecycle](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2024/unit_of_work/unit_of_work.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: This does not make unrelated external effects atomic with the database.

## M11

[Unit of Work: basic teaching sketch](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2024/unit_of_work/unit_of_work_basic.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Do not infer rollback, persistence, or isolation from the basic example.

## M12

[Event-sourced inventory](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/event/v2/inventory.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: In-memory demonstration, not durable event delivery or distributed consistency.

## M13

[Event store](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/event/v2/event_store.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: No durability, append concurrency guarantee, or schema evolution machinery is provided.

## M14

[Event projections](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/event/v2/projections.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Projection rebuilding cost and event evolution remain application concerns.

## M15

[CQRS ticket service](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/cqrs/after.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Two writes are not a demonstrated atomic transaction; this is not a complete distributed consistency design.

## M16

[DRY: flag-heavy abstraction](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/dry/bad_refactor.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Interpret together with the before/after example, not as a universal prohibition on configuration.

## M17

[DRY: domain-specific functions](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/dry/after.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Its validation rules are lesson-specific and not comprehensive input validation.

## M18

[Composable policy pipeline](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/policy/03_final.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Configuring authorization can remove safeguards; this is not evidence that arbitrary user-selected policies are secure.

## M19

[Composable specification predicates](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/spec/rules.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: The demo loader indexes the first predicate without guarding emptiness and treats non-AND logic as OR; validate configuration in real use.

## M20

[Webhook events](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/webhook/v3/events.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: A callback failure can affect publication; no retry queue or delivery guarantee is shown.

## M21

[Webhook delivery](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/webhook/v3/webhooks.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: The callback has no durable retries and does not check HTTP failure status; do not copy as production delivery infrastructure.

## M22

[Early coupling and cohesion refactor](https://github.com/ArjanCodes/betterpython/blob/11a95a40ee341d559e8709b8b6c676eca2dd978c/1%20-%20coupling%20and%20cohesion/coupling-cohesion-after.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: A single intermediate teaching example cannot establish an absolute ban on printing from domain objects.

## M23

[State pattern: traditional objects](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/state/traditional.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: It is a local illustrative state machine, not a payment-system protocol.

## M24

[State machine: registered transitions](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/state/final.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: This is an alternative in the example, not a universal replacement for State objects.

## M25

[State machine engine](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/state/sm.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: A partially failing action is not rolled back; concurrent handling and durable state are not implemented.

## M26

[Composite game engine](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/composite/engine.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Cycles and shared-child ownership are not constrained by the sample.

## M27

[Composite level assembly](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/composite/level.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: A tree-shaped requirement is part of this case, not a reason to make every list a Composite.

## M28

[Bridge: function devices](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2022/bridge_pattern/with_function/main.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Device/service cleanup remains a lifecycle concern.

## M29

[Bridge: object devices](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2022/bridge_pattern/with_protocol/main.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Code comparison supports alternatives, not a stated ranking.

## M30

[Singleton metaclass](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/singleton/singleton.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: This basic cache is not thread-safe and subsequent constructor arguments do not reconfigure the cached instance.

## M31

[Module configuration example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/singleton/module_example.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: A shared module does not establish isolation or safe mutation across consumers.

## M32

[GRASP Creator example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/grasp/01-creator_after.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: The timestamp default is evaluated at class definition; this incidental detail is not recommended for new code.

## M33

[GRASP Information Expert example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/grasp/02-information_expert_after.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Not every effect belongs with the data; cohesion and boundary costs still matter.

## M34

[GRASP Controller example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/grasp/03-controller_after.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: The sample still has GUI calls in the controller; it is not fully framework-independent architecture.

## M35

[GRASP Pure Fabrication example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/grasp/09-pure_fabrication_after.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: The in-memory store and sleep-generated keys are illustrative, not durable persistence.

## M36

[Composite specialized objects](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/composite/objects.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: This shows coexistence, not an endorsement of arbitrary inheritance hierarchies.

## E101

[Refactoring Mastery: Turning Old Code into Gold](https://arjancodes.com/blog/effective-strategies-for-refactoring-legacy-code/)

ArjanCodes · full-text · publication: 2024-02-12.

Limit: General guidance; no executable demonstration.

## E102

[Fix Python Code Smells with These Best Practices](https://arjancodes.com/blog/best-practices-for-eliminating-python-code-smells/)

ArjanCodes · full-text · publication: 2024-02-26.

Limit: Illustrative snippets are schematic and should not be copied.

## E103

[Master Property Testing in Python with Hypothesis](https://www.arjancodes.com/blog/how-to-use-property-based-testing-in-python-with-hypothesis/)

ArjanCodes · full-text · publication: 2024-05-02.

Limit: Examples are introductory; no claim of complete coverage.

## E104

[Best Practices for Python Dependency Injection](https://arjancodes.com/blog/python-dependency-injection-best-practices/)

ArjanCodes · full-text · publication: 2024-01-11.

Limit: Example illustrates seams rather than production-safe database access.

## E105

[2025 testtips weather_refactor.py](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/testtips/weather_refactor.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Companion example, not a prescribed universal architecture.

## E106

[2025 testtips test_weather_refactor.py](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/testtips/tests/test_weather_refactor.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Only a happy-path assertion; does not prove failure handling.

## E107

[2025 project user API test](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/project/tests/api/v1/test_user.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Example leaves some fixture isolation and cleanup implicit.

## E108

[Advanced Python Exception Handling Techniques and Best Practices](https://www.arjancodes.com/blog/advanced-python-exception-handling-techniques-and-best-practices/)

ArjanCodes · full-text · publication: 2024-03-28.

Limit: Version history and example syntax require independent checks before copying.

## E109

[Enhance Python Projects with Advanced Logging Configs](https://arjancodes.com/blog/advanced-python-logging-configuration-techniques/)

ArjanCodes · full-text · publication: 2024-03-04.

Limit: Large configuration example is illustrative; deployment sinks vary.

## E110

[The Ultimate Guide to Python Logging Essentials](https://www.arjancodes.com/blog/python-logging-module-implementation-guide/)

ArjanCodes · full-text · publication: 2024-04-15.

Limit: Explains components through a custom miniature implementation.

## E111

[2025 context db.py](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/context/db.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Demo uses in-memory SQLite and explicit commits.

## E112

[2025 context context_v2.py](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/context/context_v2.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Example contains hard-coded demonstration credentials; do not copy into production.

## E113

[Efficient Python Project Setup for Long-Term Growth](https://arjancodes.com/blog/guide-to-structuring-python-projects/)

ArjanCodes · full-text · publication: 2024-03-07.

Limit: Layout is one convention, framed around Poetry and publishing.

## E114

[Best Practices for Python Code Structuring](https://arjancodes.com/blog/organizing-python-code-with-packages-and-modules/)

ArjanCodes · full-text · publication: 2024-04-01.

Limit: One statement dates implicit packages to 3.5; current Python docs should govern exact compatibility.

## E115

[Streamline Python Projects with Poetry for Dependency Management](https://arjancodes.com/blog/managing-python-project-dependencies-with-poetry/)

ArjanCodes · full-text · publication: 2024-01-04.

Limit: Commands and tool preference reflect 2024; not asserted as current best choice.

## E116

[Quick Guide to Publishing Python Packages with Flit](https://www.arjancodes.com/blog/publishing-python-packages-with-flit-on-pypi/)

ArjanCodes · full-text · publication: 2024-04-11.

Limit: Specific Flit workflow is dated and version-sensitive.

## E117

[2025 project pyproject.toml](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/project/pyproject.toml)

ArjanCodes · code-inspected · publication: not verified.

Limit: Exercise project lists test dependencies with runtime dependencies; not a packaging prescription.

## E118

[2025 project service](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/project/app/services/user_service.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Demonstration uses direct database commits in service methods.

## E119

[2022 asyncio correct sync adapter](https://github.com/ArjanCodes/2022-asyncio/blob/cf9db1f371d522a2ac0cddf0150881bf2d672d85/sync_to_async_correct.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Pinned after verifying that the inspected main file matched revision cf9db1f371d522a2ac0cddf0150881bf2d672d85.

## E120

[2022 asyncio wrong sync adapter](https://github.com/ArjanCodes/2022-asyncio/blob/cf9db1f371d522a2ac0cddf0150881bf2d672d85/sync_to_async_wrong.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Contrast example; not implementation guidance.

## E121

[Software Design Mastery public outline](https://arjancodes.com/mastery/)

ArjanCodes · outline-only · publication: not verified.

Same normalized URL as [M01](#m01).

Limit: Public curriculum promise only; no paid lesson content inspected.

## E122

[Python Itertools Tutorial: Efficient Data Techniques](https://arjancodes.com/blog/python-itertools-module-tutorial-for-efficient-data-handling/)

ArjanCodes · full-text · publication: 2024-05-20.

Limit: Efficiency examples are conceptual, without reproducible benchmark results.

## E123

[Optimize Python with Nuitka](https://www.arjancodes.com/blog/improving-python-application-performance-with-nuitka/)

ArjanCodes · full-text · publication: 2024-03-25.

Limit: Tool capabilities, version range, and performance claims are dated and not independently benchmarked.

## E124

[2025 retry exponential_backoff.py](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/retry/3_exponential_backoff.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Teaching progression catches all exceptions; production policy must narrow retryable failures.

## E125

[Built-in Exceptions — Python documentation](https://docs.python.org/3.11/library/exceptions.html)

official docs · full-text · publication: not verified.

Limit: Versioned 3.11 docs verify the introduction of add_note.

## E126

[Coroutines and tasks — Python documentation](https://docs.python.org/3/library/asyncio-task.html)

official docs · full-text · publication: not verified.

Limit: Current docs can change; consult target Python version for deployment.

## E127

[Writing your pyproject.toml — Python Packaging User Guide](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)

official docs · full-text · publication: not verified.

Limit: Tool-specific fields and behavior require the selected build backend's docs.

## D01

[Optimizing Python Code with SOLID Principles](https://www.arjancodes.com/blog/solid-principles-in-python-programming/)

ArjanCodes · full-text · publication: 2023-12-21.

Limit: Illustrative payment code, not a production design.

## D02

[Best Practices for Python Dependency Injection](https://arjancodes.com/blog/python-dependency-injection-best-practices/)

ArjanCodes · full-text · publication: 2024-01-11.

Same normalized URL as [E104](#e104).

Limit: Article example is schematic; do not reuse its database query as production guidance.

## D03

[Mastering Dependency Inversion in Python Coding](https://arjancodes.com/blog/dependency-inversion-principle-in-python-programming/)

ArjanCodes · full-text · publication: 2024-01-15.

Limit: Uses nominal ABC example; does not show every Python abstraction choice.

## D04

[Composition vs Inheritance in Software: A Deep Dive](https://academy.arjancodes.com/blog/composition-over-inheritance-in-software-development)

ArjanCodes · full-text · publication: not verified.

Limit: No verified publication date on retrieved academy page; concepts illustrated with toy notification code.

## D05

[Best Practices for Python Code Structuring](https://arjancodes.com/blog/organizing-python-code-with-packages-and-modules/)

ArjanCodes · full-text · publication: 2024-04-01.

Same normalized URL as [E114](#e114).

Limit: Package organization guidance is broad; article does not prescribe an application layer template.

## D06

[Optimizing Software Architecture with Plugins](https://arjancodes.com/blog/best-practices-for-decoupling-software-using-plugins/)

ArjanCodes · full-text · publication: 2024-01-18.

Limit: Pattern overview; dynamic loading and security require application-specific design.

## D07

[Effective Use of Design Patterns in Modern Software Design](https://www.arjancodes.com/blog/effective-use-of-design-patterns-in-software-development/)

ArjanCodes · full-text · publication: 2024-08-26.

Limit: General design essay; not a quantitative complexity model.

## D08

[Class Design Best Practices in OOP Explained](https://arjancodes.com/blog/best-practices-for-class-design-in-object-oriented-programming/)

ArjanCodes · full-text · publication: 2024-02-19.

Limit: Class example is illustrative; its credential strings and SMTP sketch are not production guidance.

## D09

[Fix Python Code Smells with These Best Practices](https://arjancodes.com/blog/best-practices-for-eliminating-python-code-smells/)

ArjanCodes · full-text · publication: 2024-02-26.

Same normalized URL as [E102](#e102).

Limit: Examples are sketches; one sample has syntax defects, so concepts rather than code are used.

## D10

[Efficient Python Project Setup for Long-Term Growth](https://arjancodes.com/blog/guide-to-structuring-python-projects/)

ArjanCodes · full-text · publication: 2024-03-07.

Same normalized URL as [E113](#e113).

Limit: Project packaging layout is distinct from runtime architectural boundaries.

## D11

[Core Functional Programming Principles for Python Experts](https://arjancodes.com/blog/functional-programming-principles-in-python/)

ArjanCodes · full-text · publication: 2024-01-22.

Limit: Broad tutorial; no claim that entire Python applications should be pure.

## D12

[Software Design Mastery public curriculum](https://www.arjancodes.com/mastery/)

ArjanCodes · outline-only · publication: not verified.

Same normalized URL as [M01](#m01).

Limit: Public curriculum is a list of intended topics, not access to paid lessons or proof of detailed techniques.

## D13

[examples: 2025/abstraction](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/abstraction)

ArjanCodes · code-inspected · publication: not verified.

Limit: Four parallel educational variants inspected; no accompanying lesson transcript.

## D14

[examples: 2025/di](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/di)

ArjanCodes · code-inspected · publication: not verified.

Limit: Example variants demonstrate mechanics, not an endorsement of a container for every application.

## D15

[examples: 2026/ports](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/ports)

ArjanCodes · code-inspected · publication: not verified.

Limit: Educational stock reservation example; transaction and concurrency guarantees not established.

## D16

[examples: 2026/coupling](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/coupling)

ArjanCodes · code-inspected · publication: not verified.

Limit: Before/after sample still uses concrete repository and email types, showing a partial refactor rather than universal ports.

## D17

[examples: 2026/god](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/god)

ArjanCodes · code-inspected · publication: not verified.

Limit: Educational ML example; resulting function count is not a blanket style target.

## D18

[examples: 2026/dry](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/dry)

ArjanCodes · code-inspected · publication: not verified.

Limit: Source filenames designate a bad refactor and after variant; no transcript available to establish a broader doctrine.

## D19

[examples: 2025/solid](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/solid)

ArjanCodes · code-inspected · publication: not verified.

Limit: Class and functional variants coexist; no ranking between them can be inferred from code alone.

## D20

[examples: 2026/flexible](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/flexible)

ArjanCodes · code-inspected · publication: not verified.

Limit: Example shows explicit domain data conversion; no evidence that Pydantic is mandatory for all inputs.

## P01

[Core Functional Programming Principles for Python Experts](https://arjancodes.com/blog/functional-programming-principles-in-python/)

ArjanCodes · full-text · publication: 2024-01-22.

Same normalized URL as [D11](#d11).

## P02

[Optimize Python Code for Better Maintenance](https://academy.arjancodes.com/blog/python-function-optimization-tips-for-better-code-maintainability)

ArjanCodes · full-text · publication: not verified.

Limit: Public academy blog; publication date not confirmed in body.

## P03

[Optimizing Code Efficiency with Python functools](https://arjancodes.com/blog/python-functools-module-for-code-optimization/)

ArjanCodes · full-text · publication: 2024-06-03.

## P04

[Class Design Best Practices in OOP Explained](https://arjancodes.com/blog/best-practices-for-class-design-in-object-oriented-programming/)

ArjanCodes · full-text · publication: 2024-02-19.

Same normalized URL as [D08](#d08).

## P05

[Composition vs Inheritance in Software: A Deep Dive](https://arjancodes.com/blog/composition-over-inheritance-in-software-development/)

ArjanCodes · full-text · publication: 2023-12-28.

## P06

[Streamline Python: Advanced Type Hint Techniques](https://arjancodes.com/blog/how-to-improve-python-code-with-type-hinting/)

ArjanCodes · full-text · publication: 2024-01-08.

## P07

[Advanced Python: Custom Collections Made Easy](https://arjancodes.com/blog/best-practices-for-python-custom-collections/)

ArjanCodes · full-text · publication: 2024-04-08.

Limit: Blog examples contain apparent typographical errors; use as design intent, not executable reference.

## P08

[Effective Use of Design Patterns in Modern Software Design](https://arjancodes.com/blog/effective-use-of-design-patterns-in-software-development/)

ArjanCodes · full-text · publication: 2024-08-26.

Same normalized URL as [D07](#d07).

## P09

[How to Use Publish-Subscribe Pattern in Python](https://arjancodes.com/blog/publish-subscribe-pattern-in-python/)

ArjanCodes · full-text · publication: 2024-06-10.

## P10

[Python Command Pattern: Tutorial for Scalable Projects](https://arjancodes.com/blog/python-command-design-pattern-tutorial-for-scalable-applications/)

ArjanCodes · full-text · publication: 2024-05-27.

## P11

[Partial Functions: Strategy with partial](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2022/partial_functions/strategy_fn_partial.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Example code, not a universal policy statement.

## P12

[Pythonic Factory with Dataclasses](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2022/factory_pythonic/with_dataclasses.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Example code, not a universal policy statement.

## P13

[E-commerce Dataclass Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/attrs/ecommerce_example_dataclass.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Compared with P14 and P15; illustrative examples only.

## P14

[E-commerce attrs Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/attrs/ecommerce_example_attrs.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Compared with P13 and P15; illustrative examples only.

## P15

[E-commerce Pydantic Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/attrs/ecommerce_example_pydantic.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Compared with P13 and P14; illustrative examples only.

## P16

[Protocol-based IoT Service](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2022/protocols_abc/protocol/iot/service.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Read alongside P07 and ABC variant in same example directory.

## P17

[Function Observer Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/funcpatterns/observer_fn.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Minimal in-process demonstration, no delivery guarantees.

## P18

[Function Template Method Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/funcpatterns/template_method_fn.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Illustrative synchronous flow.

## P19

[Callable Decorator Pattern Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/decorator/decorator_pattern_call.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Illustrative wrapper implementation.

## P20

[IoT Facade Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2022/facade/with_facade/iot_facade.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Illustrative facade; does not establish robustness of network handling.

## P21

[HTML Builder Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/builder/htmlbuilder.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: The frozen page contains mutable nested fields; do not infer deep immutability.

## P22

[Natural Pattern Emerges Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/pattern/3_natural_pattern.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Read with 1_overengineered.py and 2_functions.py in same directory.

## P23

[OOP Feature Variation After Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/oop/03_feature_variation_after.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: The example demonstrates one feature-variation case.

## P24

[Dataclass Features Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/dataclass/main.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Code explicitly demonstrates shallow frozen behavior.

## P25

[Subscription Pricing Composition Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/type/04_pricing_composition.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Example supports composed pricing variation, not blanket anti-inheritance rule.

## P26

[Adapter with Partial Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2022/adapter/adapter_partial/main.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Read alongside xml_adapter.py and experiment.py in same directory.

## P27

[Structural Pattern Matching in Python](https://arjancodes.com/blog/how-to-use-structural-pattern-matching-in-python/)

ArjanCodes · full-text · publication: 2024-06-20.

Limit: Language feature is distinct from Gang of Four design patterns.

## P28

[Generator Pipeline Composition](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/generators/02_composition.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Toy in-memory log source; not a production stream guarantee.

## P29

[Backpressure Generator Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/generators/03_backpressure.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Demonstrates pull-paced synchronous iteration, not distributed backpressure.

## P30

[Master Python Descriptors for Property and Attribute Access](https://arjancodes.com/blog/python-descriptors-for-property-management-and-attribute-access/)

ArjanCodes · full-text · publication: 2024-08-19.

Limit: Illustrative article; claims about third-party internals were not independently verified.

## P31

[Validated Descriptor Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/descriptors/validated.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Illustrative attribute-assignment validation; not a replacement for all boundary parsing.

## P32

[Master Python Metaclasses for Advanced Class Customization](https://arjancodes.com/blog/understanding-python-metaclasses-for-advanced-class-customization/)

ArjanCodes · full-text · publication: 2024-08-05.

Limit: General educational article; advanced use should be judged against simpler alternatives.

## P33

[Command Registry Application](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/registry/main.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: The companion registry.py was also inspected; import-driven registration makes load order significant.

## P34

[Explicit Async Properties Example](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/props/with_async.py)

ArjanCodes · code-inspected · publication: not verified.

Limit: Illustrative account repository example.
