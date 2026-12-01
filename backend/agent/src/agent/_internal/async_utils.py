"""Finish blocking cleanup even when the calling task is cancelled."""  # Keep resource releases out of the event loop.

import asyncio  # Shield a worker operation until its transaction finishes.
from collections.abc import Callable  # Type a blocking operation.
from typing import Any, TypeVar  # Preserve the operation's result type.

ResultT = TypeVar("ResultT")  # Carry the blocking function's return type.


async def finish_blocking(function: Callable[..., ResultT], *args: Any) -> ResultT:  # Wait for in-flight database cleanup on cancellation.
    task: asyncio.Task[ResultT] = asyncio.create_task(asyncio.to_thread(function, *args))  # Execute outside the event loop.
    try:  # Shield the transaction from task cancellation.
        return await asyncio.shield(task)  # Return only after the operation finishes.
    except asyncio.CancelledError:  # Do not abandon a running cleanup transaction.
        await task  # Finish its database work before propagating cancellation.
        raise  # Preserve the caller's cancellation request.
