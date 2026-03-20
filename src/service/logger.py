# src/service/logger.py
"""
Centralized logging configuration for the application.

Provides a pre-configured logger with structured formatting
for consistent observability across all modules.
"""

import logging
import sys


def setup_logger(name: str = "workshop_funnel") -> logging.Logger:
    """
    Create and configure the application logger.

    Arguments:
        name: Logger name identifier

    Returns:
        logging.Logger: Configured logger instance with stream handler
    """
    _logger = logging.getLogger(name)
    _logger.setLevel(logging.DEBUG)

    # Avoid duplicate handlers on re-import
    if not _logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(logging.DEBUG)
        formatter = logging.Formatter(
            "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        _logger.addHandler(handler)

    return _logger


logger = setup_logger()