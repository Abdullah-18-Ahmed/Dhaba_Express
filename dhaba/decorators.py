"""Three decorators that the rest of the program uses."""
import logging
import time
from functools import wraps

logger = logging.getLogger(__name__)

COMMANDS: dict = {}


def command(name: str):
    """Save a function under a command name, like @app.get saves a path."""
    def register(func):
        COMMANDS[name] = func
        return func

    return register


def async_timer(func):
    """Log how long an async function takes."""
    @wraps(func)
    async def timed(*args, **kwargs):
        started = time.perf_counter()
        try:
            return await func(*args, **kwargs)
        finally:
            logger.info("%s took %.3fs", func.__name__, time.perf_counter() - started)

    return timed


def retry(times: int, on: type[Exception]):
    """Run an async function again if it fails with the given error."""
    if times < 1:
        raise ValueError("Retry requires at least one attempt")

    def decorate(func):
        @wraps(func)
        async def attempt_call(*args, **kwargs):
            for attempt in range(1, times + 1):
                try:
                    return await func(*args, **kwargs)
                except on as error:
                    logger.warning(
                        "%s attempt %d/%d failed (%s)",
                        func.__name__, attempt, times, type(error).__name__,
                    )
                    if attempt == times:
                        raise

        return attempt_call

    return decorate
