import sys
from pathlib import Path
from loguru import logger


def setup_logger(log_dir: Path, verbose: bool = False) -> None:
    """Configure loguru with console + file sinks."""
    logger.remove()

    level = "DEBUG" if verbose else "INFO"
    logger.add(
        sys.stderr,
        format="<level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> — <level>{message}</level>",
        level=level,
        colorize=True,
    )

    log_dir.mkdir(parents=True, exist_ok=True)
    logger.add(
        log_dir / "run_{time:YYYY-MM-DD_HH-mm-ss}.log",
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} — {message}",
        level="DEBUG",
        rotation="100 MB",
        retention="7 days",
        encoding="utf-8",
    )

    return logger


def get_logger():
    return logger
