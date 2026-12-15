"""Structured JSON logging: one JSON object per line on stderr.

Logs carry counts, durations and identifiers only, never credentials,
message bodies or personal data.
"""
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone

LOGGER = logging.getLogger('career_radar')


class JsonFormatter(logging.Formatter):
    def format(self, record):
        entry = {'ts': datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec='milliseconds'),
                 'level': record.levelname.lower(), 'event': record.getMessage()}
        entry.update(getattr(record, 'fields', {}))
        return json.dumps(entry, ensure_ascii=False, default=str, separators=(',', ':'))


def configure(stream=None, level=None):
    """Attach one JSON handler; CAREER_RADAR_LOG_LEVEL=WARNING silences info events."""
    if any(isinstance(h.formatter, JsonFormatter) for h in LOGGER.handlers):
        return LOGGER
    handler = logging.StreamHandler(stream or sys.stderr)
    handler.setFormatter(JsonFormatter())
    LOGGER.addHandler(handler)
    LOGGER.setLevel(level or os.environ.get('CAREER_RADAR_LOG_LEVEL', 'INFO').upper())
    LOGGER.propagate = False
    return LOGGER


def event(name, level=logging.INFO, **fields):
    LOGGER.log(level, name, extra={'fields': fields})


class timer:
    """with timer() as t: ...; t.ms -> elapsed milliseconds."""
    def __enter__(self):
        self.start = time.perf_counter(); self.ms = None
        return self

    def __exit__(self, *exc):
        self.ms = round((time.perf_counter() - self.start) * 1000, 1)
