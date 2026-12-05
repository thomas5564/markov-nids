"""CSV serialization for the fixed six-column feature-window schema."""

import csv
from typing import TextIO

from features.tcp_window_extractor import FeatureWindow


# This tuple is the stable output contract shared by live and offline modes.
FIELDNAMES = (
    "window_start",
    "window_end",
    "connection_attempt_count",
    "distinct_destination_port_count",
    "completed_handshake_count",
    "rejected_attempt_count",
)


def write_header(stream: TextIO) -> csv.DictWriter:
    writer = csv.DictWriter(stream, fieldnames=FIELDNAMES, lineterminator="\n")
    writer.writeheader()
    return writer


def write_window(writer: csv.DictWriter, window: FeatureWindow) -> None:
    writer.writerow({name: getattr(window, name) for name in FIELDNAMES})




