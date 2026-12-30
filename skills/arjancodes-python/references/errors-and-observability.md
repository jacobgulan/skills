# Errors and observability

## Use when

Use this guide when a function crosses a fallible boundary: parsing input, using a file or database session, making an HTTP request, or running work that may be retried. The design question is where an error can be **handled meaningfully**. A handler should either recover, translate the failure into the caller's language, or add context before it propagates. The ArjanCodes exception article walks through `except`, `else`, `finally`, custom exceptions, and notes on exceptions. [E108](https://www.arjancodes.com/blog/advanced-python-exception-handling-techniques-and-best-practices/) (direct teaching; EC109–EC110)

## Place the boundary deliberately

Catch the narrow failure at the layer that knows what it means. An adapter can turn a transport timeout into `CatalogUnavailable`; the application service can decide whether to return stale catalog data; the web boundary can map the domain outcome to an HTTP response. Avoid changing every failure into `None` or a generic success response. Use `else` for work that belongs only to a successful `try`, and `finally` for cleanup that must happen on both paths. Custom exception types help callers distinguish business outcomes from infrastructure failure. [E108](https://www.arjancodes.com/blog/advanced-python-exception-handling-techniques-and-best-practices/) (direct teaching with application; EC109)

When re-raising a failure, preserve the original error and attach useful operation context. Python's `add_note` can do this without discarding the original traceback. The ArjanCodes article says that method arrived in Python 3.12; the official Python 3.11 reference marks it as introduced in **3.11**. Use the target runtime's documentation for version-specific syntax. [E108](https://www.arjancodes.com/blog/advanced-python-exception-handling-techniques-and-best-practices/) [E125](https://docs.python.org/3.11/library/exceptions.html) (synthesis and source correction; EC110)

## Own resources explicitly

A resource's owner should establish its lifetime. ArjanCodes' 2025 database example uses a `@contextmanager` to yield a session, then closes it in `finally`. Its entry point opens the session and passes it into application work through a context object. That makes it visible where the session begins and ends. It does **not** by itself settle when transactions commit or roll back, so establish that policy separately. [E111](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/context/db.py) [E112](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/context/context_v2.py) (synthesis; EC113)

Group request-scoped collaborators in a context object when the same set must move across several orchestration calls, as the example groups a session, logger, and configuration. Keep the object's fields explicit and its scope short. Otherwise it can become a hidden global dependency bag. The grouping is visible in ArjanCodes code; the constraint against an opaque bag is this guide's extension. [E112](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/context/context_v2.py) (bounded application; EC114)

For remote calls, retry only when a failure is plausibly transient and the operation is safe to repeat. A 2025 ArjanCodes sequence demonstrates bounded attempts with increasing waits, eventual re-raise, and a context-managed HTTP client. The teaching example catches every exception; in a service, select retryable exceptions and examine whether a repeated write could duplicate an effect. That selection is our application, not a claim from the example. [E124](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/retry/3_exponential_backoff.py) (bounded application; EC115)

## Make failures diagnosable

ArjanCodes distinguishes the logging record, handler, and formatter, then recommends centralized configuration and loggers named for each module. Use severity for the operational meaning of an event and include identifiers that let an operator locate the affected request or job. A message such as `catalog refresh failed` is far more useful with a source ID, retry count, and exception type. Sanitize fields: user input, tokens, and payment data can turn diagnostics into a leak. [E110](https://www.arjancodes.com/blog/python-logging-module-implementation-guide/) [E109](https://arjancodes.com/blog/advanced-python-logging-configuration-techniques/) (synthesis; EC111–EC112)

Consider an original example: `refresh_price_feed()` holds a client for one refresh, logs feed ID and attempt count, and translates a timeout only after its bounded retry policy is exhausted. A malformed response raises a separate validation error immediately. The caller can then choose stale prices for a read-only screen while refusing to finalize a purchase. This keeps recovery decisions near business context and preserves enough evidence to investigate the failure. [E108](https://www.arjancodes.com/blog/advanced-python-exception-handling-techniques-and-best-practices/) [E109](https://arjancodes.com/blog/advanced-python-logging-configuration-techniques/) (application; EC109, EC112)

## When not to apply; failure modes

Do not wrap every line in `try`, create a custom exception for every branch, or log and re-raise at every layer. Those habits hide ownership and create duplicate noise. A context manager should close the resource even after errors, but closing is not a substitute for transaction rollback. Broad retries can delay deterministic failures and repeat side effects. Logs that include credentials or raw personal data are an operational defect. [E109](https://arjancodes.com/blog/advanced-python-logging-configuration-techniques/) [E111](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/context/db.py) (application; EC112–EC113)

Related: [architecture boundaries](architecture-boundaries.md), [dependency injection](dependency-injection.md), [testing and refactoring](testing-and-refactoring.md), and [async and performance](async-and-performance.md).
