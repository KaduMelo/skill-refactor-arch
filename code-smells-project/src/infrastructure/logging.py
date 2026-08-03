"""Logging estruturado — substitui os 19 `print()` espalhados pelo projeto."""
import logging


def configure_logging(level: str = "INFO") -> logging.Logger:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)-8s %(name)s %(message)s",
    )
    return logging.getLogger("loja")
