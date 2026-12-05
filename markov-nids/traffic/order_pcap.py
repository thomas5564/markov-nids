"""Stable bounded-memory sort of classic PCAP records, preserving bytes/times."""
from contextlib import ExitStack
import heapq
import os
from pathlib import Path
import struct
from tempfile import TemporaryDirectory

FORMATS = {b'\xd4\xc3\xb2\xa1': ('<', 1000000), b'\xa1\xb2\xc3\xd4': ('>', 1000000),
           b'\x4d\x3c\xb2\xa1': ('<', 1000000000), b'\xa1\xb2\x3c\x4d': ('>', 1000000000)}


def records(stream, header):
    endian, scale = FORMATS[header[:4]]
    snaplen = struct.unpack(endian+'I', header[16:20])[0]
    while True:
        raw = stream.read(16)
        if not raw:
            return
        if len(raw) != 16:
            raise ValueError('Truncated PCAP packet header')
        sec, fraction, caplen, wirelen = struct.unpack(endian+'IIII', raw)
        if fraction >= scale or caplen > snaplen or caplen > 64*1024*1024:
            raise ValueError('Invalid PCAP timestamp or packet length')
        payload = stream.read(caplen)
        if len(payload) != caplen:
            raise ValueError('Truncated PCAP payload')
        yield (sec, fraction), raw + payload


def merge(paths, target, header):
    with ExitStack() as stack, target.open('xb') as output:
        output.write(header)
        heap = []
        for index, path in enumerate(paths):
            stream = stack.enter_context(path.open('rb'))
            if stream.read(24) != header:
                raise ValueError('PCAP chunk headers differ')
            iterator = records(stream, header)
            item = next(iterator, None)
            if item is not None:
                heapq.heappush(heap, (item[0], index, item[1], iterator))
        while heap:
            _, index, raw, iterator = heapq.heappop(heap)
            output.write(raw)
            item = next(iterator, None)
            if item is not None:
                heapq.heappush(heap, (item[0], index, item[1], iterator))


def sort_pcap(source, destination, chunk_packets=10000, merge_fan_in=32):
    source, destination = Path(source), Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    if chunk_packets < 1 or merge_fan_in < 2:
        raise ValueError('Invalid sorting bounds')
    destination.parent.mkdir(parents=True, exist_ok=True)
    count = backward = 0
    previous = None
    with TemporaryDirectory(prefix='pcap-sort-', dir=destination.parent) as temp:
        directory = Path(temp)
        paths = []
        with source.open('rb') as stream:
            header = stream.read(24)
            if len(header) != 24 or header[:4] not in FORMATS:
                raise ValueError('Expected classic PCAP (tcpdump output), not PCAPNG')
            batch = []
            for key, raw in records(stream, header):
                count += 1
                backward += int(previous is not None and key < previous)
                previous = key
                batch.append((key, raw))
                if len(batch) == chunk_packets:
                    path = directory / f'chunk-{len(paths)}.pcap'
                    with path.open('xb') as output:
                        output.write(header)
                        for _, packet in sorted(batch, key=lambda item: item[0]):
                            output.write(packet)
                    paths.append(path); batch = []
            if batch:
                path = directory / f'chunk-{len(paths)}.pcap'
                with path.open('xb') as output:
                    output.write(header)
                    for _, packet in sorted(batch, key=lambda item: item[0]):
                        output.write(packet)
                paths.append(path)
        if not count:
            raise ValueError('Empty capture')
        generation = 0
        while len(paths) > 1:
            merged = []
            for start in range(0, len(paths), merge_fan_in):
                target = directory / f'merge-{generation}-{start}.pcap'
                merge(paths[start:start+merge_fan_in], target, header)
                merged.append(target)
            for path in paths:
                path.unlink()
            paths = merged; generation += 1
        # Destination is new; original source file and timestamps remain intact.
        os.link(paths[0], destination)
    return dict(packet_count=count, backward_adjacent_pairs=backward,
                policy='Stable timestamp sort; original record bytes and timestamp precision preserved')
