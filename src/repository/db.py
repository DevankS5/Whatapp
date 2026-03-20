# src/repository/db.py
"""
Database utility helpers for reliable persistence.

Provides retry logic for document saves to handle transient
MongoDB connection issues at the integration boundary.
"""

import asyncio
import logging


async def retry_save(
    document,
    max_attempts: int = 3,
    initial_delay: float = 1.0,
    backoff_factor: float = 2.0,
    logger: logging.Logger = None,
) -> None:
    """
    Retry-save a Beanie document with exponential backoff.

    Arguments:
        document: The Beanie document instance to save
        max_attempts: Maximum number of save attempts before raising
        initial_delay: Seconds to wait before the first retry
        backoff_factor: Multiplier applied to delay after each failed attempt
        logger: Optional logger for recording retry attempts and failures

    Returns:
        None

    Raises:
        Exception: Re-raises the last exception if all attempts fail
    """
    delay = initial_delay

    for attempt in range(1, max_attempts + 1):
        try:
            await document.save()
            if logger:
                logger.debug(
                    f"Document saved successfully on attempt {attempt}: "
                    f"{document.__class__.__name__}"
                )
            return
        except Exception as e:
            if logger:
                logger.warning(
                    f"Save attempt {attempt}/{max_attempts} failed for "
                    f"{document.__class__.__name__}: {str(e)}"
                )
            if attempt == max_attempts:
                if logger:
                    logger.error(
                        f"All {max_attempts} save attempts failed for "
                        f"{document.__class__.__name__}. Raising exception."
                    )
                raise
            await asyncio.sleep(delay)
            delay *= backoff_factor