# VM-only Network B calibration

Verified the imported `data/b-vm-calibration-001` controlled benign session.
All dataset, window, session, config, original/sorted PCAP, ordering and clock
hashes match stored acquisition metadata. Original Ubuntu provenance paths were
preserved and explicitly mapped to local files. Independent offline finalization
reproduces sorted packet bytes, extracted windows and labels byte-for-byte.

The capture contains 33,478 packets. Stable sorting repairs 81 adjacent timestamp
reversals while preserving original record bytes and precision. Two partial edge
windows are excluded, leaving 102 full benign windows, no positive labels and no
scheduled scans. Across 2,066 clock samples, maximum measured elapsed clock error
is 0.001220 seconds, below the configured 0.1-second tolerance. Selected windows
contain 661 attempts, 657 completed handshakes and four rejections. Counts include
the capture drain period under the same full-window policy as the new A runs.
Benign-only status comes from controlled acquisition metadata, not predictions.

Evidence: `data/processed/b-vm-calibration-001-verification.json`.
The frozen config matches the new A calibration config byte-for-byte.

Fitted `models/artifacts/b-vm-markov-001.json` only on these benign windows:
101 within-run transitions with additive smoothing alpha 1. Loading the saved
model rebuilds its calibration and verifies the stored transition counts.
Existing pilot B models were preserved. A MLPs and scalers were not changed.

This step has no detection performance result. Next collect separate VM-only B
adaptation and fresh evaluation sessions with distinct run IDs and seeds. Freeze
settings before evaluation; do not tune using B evaluation. A-only validation
remains necessary before any model-selection changes. Keep old Mac/uplink0 pilots
separate from this collection phase.
