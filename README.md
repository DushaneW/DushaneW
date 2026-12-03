<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/header-dark.svg">
  <img src="assets/header-light.svg" alt="xxd-style dump: ELF magic, then DushaneW, London, C++ / Rust / Go, read-only tools" width="100%">
</picture>

I write tools that read formats byte by byte and say exactly what they found:
executable headers, SQLite pages, file locks on network shares, HAR captures.
Mostly C++, Rust and Go, some Python. London.

Most of what is here treats its input as hostile, stays read-only, and checks
itself against a reference implementation instead of trusting its own output.

## BinWeaver

[BinWeaver](https://github.com/DushaneW/BinWeaver) is a static structure
inspector for PE and ELF binaries: a C++20 core library with no dependencies, a
CLI and a Qt 6 desktop workbench. It memory-maps files read-only, never loads
or runs them, and reports header and table contents with their file offsets.

- PE: imports and delay imports with `imphash`, resources, Load Config, x64
  unwind info, TLS, Rich header, .NET metadata, Authenticode digest checks.
- ELF: 32/64-bit in both byte orders, symbol versioning, RELR and REL/RELA
  relocations, GNU notes and Go build info.
- Structural diff of two binaries, a small rule language, JSON and HTML reports.
- Every read is bounds-checked; the parsers are fuzzed with libFuzzer under
  ASan and UBSan and cross-checked against `pefile`, `dnfile` and `pyelftools`.

Currently working on the 0.8.0 release.

```
binweaver-cli inspect app.exe --json
binweaver-cli compare old.dll new.dll
binweaver-cli find app.exe "e8 ?? ?? ?? ?? 48"
```

## Storage and file formats

- [litewalk](https://github.com/DushaneW/litewalk) (Rust): reads SQLite 3
  database and WAL files without `libsqlite3`. Page-level inspection, B-tree
  invariant checks, free-space scanning, `#![forbid(unsafe_code)]`, results
  compared with real SQLite.
- [lockprobe](https://github.com/DushaneW/lockprobe) (Go): tests whether an NFS,
  SMB or FUSE share really enforces `fcntl` locks between two hosts before you
  put SQLite on it. The hosts coordinate only through files on the share.
- [harsieve](https://github.com/DushaneW/harsieve) (Python): turns a HAR capture
  into a metadata-only bundle you can attach to a support ticket. Allowlist
  based, no runtime dependencies, never uploads anything.

## Systems and tooling

- [vaultcore](https://github.com/DushaneW/vaultcore) (Rust): Bitcoin wallet
  internals. BIP-39/32/84, branch-and-bound coin selection, PSBT signing with a
  review step, an Argon2id/XChaCha20 seed vault, and a WebAssembly build used by
  a testnet browser extension. A learning project, not audited.
- [hindcast](https://github.com/DushaneW/hindcast) (Go): an incident
  investigation agent that records every tool call so an investigation can be
  replayed against another model and graded. Read-only tools by default.
- [agentic-reliability-lab](https://github.com/DushaneW/agentic-reliability-lab)
  (Python): runs tool-using agents on deterministic tasks, records each step in
  SQLite and classifies how runs fail.
- [Couchlab](https://github.com/DushaneW/Couchlab) (Rust, Android): measures
  Android TV devices over ADB, applies reversible changes from a journal and
  reports whether they made a measurable difference.
- [PrintMedic](https://github.com/DushaneW/PrintMedic) (Python): Windows printer
  diagnostics over IPP, mDNS and WS-Discovery; previews every repair and
  verifies it afterwards.

## Desktop apps and experiments

- [XBOX-emulator](https://github.com/DushaneW/XBOX-emulator) (C#): an original
  Xbox emulator with high-level kernel emulation and a Direct3D 12 renderer.
  nxdk homebrew runs; commercial games do not boot yet.
- [Voice-AI-Studio](https://github.com/DushaneW/Voice-AI-Studio) (Tauri, Rust,
  TypeScript): local voice recording, TTS with Kokoro, transcription with
  Whisper and a timeline editor. English and Polish UI.
- [Face-Swap](https://github.com/DushaneW/Face-Swap) (Python): local face
  swapping for photos, video and webcam on ONNX Runtime.
- [trade-bot-AI](https://github.com/DushaneW/trade-bot-AI) (Python): a trading
  bot where several analysts vote, traders act within budgets you set, and
  nothing trades without your confirmation.
