# Recovered VM-only A training pilot: verified

Verified the copied `data/a-vm-training-001/` session after successful offline
finalization. The original acquisition status remains `failed` because extraction
encountered out-of-order records; its separate finalization record is completed.
This is an auditable postprocessing recovery, not a silently rewritten acquisition
history. No source capture, metadata, model or labels were modified here.

## Checks and dataset

- 79,406 packets. Stable sorting repaired 218 backward adjacent pairs without
  changing any original packet record bytes or timestamp precision.
- Every imported dataset, source-window, config, clock, scan, session and PCAP
  hash was checked against its stored metadata. Ubuntu absolute source paths
  were mapped explicitly to the copied local files for verification; source
  metadata itself was preserved.
- Offline extraction exactly reproduces the recovered windows.
- Re-running the labeler with the frozen config and capture session reproduces
  the labeled CSV byte-for-byte.
- Five scan metadata records completed successfully. Each of the 15 port-24 SYNs
  (three targets per scan, a port unused by the benign profile) lies inside its
  corresponding same-clock scan interval. Sources are the VM client `10.63.0.2`.
- 1,918 clock samples show a maximum wall-versus-raw elapsed error of about
  **0.001604 seconds**. Across 963.33 seconds, elapsed wall and raw times differ
  by about 1.6 ms, below the configured 0.1-second tolerance. This is evidence
  for this collection, not a guarantee for future VM runs.

The recovered labeled dataset has **94 full windows: 74 benign and 20 scan**.
Two partial edge windows were excluded. Counts over selected rows are 2,537
attempts, 2,469 completed handshakes and 68 rejections. The selection covers the
full observed capture, including generation and draining, unlike some earlier
pilot generation-only selections. Use one consistent policy in the new study.

Detailed evidence and source hashes are saved in
`data/processed/a-vm-training-001-verification.json`.

## Status and next step

This session passes the implemented timing, source-integrity, scan-containment
and label-reproduction checks. It is one recovered training pilot with five scans,
not five independent capture-level replications. No new MLP was trained during
verification.

The new VM-only traffic path is distinct from old Mac/uplink0 pilots. Collect
separate VM-only benign A calibration, then separate VM-only B calibration,
adaptation and evaluation captures under the same path and frozen settings.
Do not derive benign calibration from this mixed training capture or reuse its
excluded tail as another partition. Keep prior models/results as pilot evidence.
For proper A-only model selection, a separate validation role/protocol still needs
to be defined rather than using B evaluation to tune settings.
