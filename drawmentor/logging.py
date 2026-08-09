from __future__ import annotations

import logging


def get_logger(name: str) -> logging.Logger:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s trace_id=%(trace_id)s %(message)s",
    )
    return logging.getLogger(name)


def log_extra(request_id: str, trace_id: str) -> dict[str, str]:
    return {"request_id": request_id, "trace_id": trace_id}
