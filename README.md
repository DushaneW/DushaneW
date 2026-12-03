<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/header-dark.svg">
  <img src="assets/header-light.svg" alt="xxd-style dump: ELF magic, then DushaneW, London, C++ / Rust / Go, read-only tools" width="100%">
</picture>

I write tools that read formats byte by byte and say exactly what they found.
Mostly C++, Rust and Go, some Python. 

<p align="center">
  <img src="assets/readme-cat.gif" alt="A cat made of dots batting a ball" width="720">
</p>

## BinWeaver

[BinWeaver](https://github.com/DushaneW/BinWeaver) inspects PE and ELF binaries
without loading or running them: a C++20 library with no dependencies, a CLI and
a Qt 6 workbench. Fuzzed with libFuzzer and cross-checked against `pefile`,
`dnfile` and `pyelftools`. Currently working on the 0.8.0 release.

```
binweaver-cli inspect app.exe --json
binweaver-cli compare old.dll new.dll
```

## Other projects

- [litewalk](https://github.com/DushaneW/litewalk): SQLite and WAL file reader in Rust, no `libsqlite3`.
- [lockprobe](https://github.com/DushaneW/lockprobe): checks that an NFS, SMB or FUSE share really enforces file locks before you put SQLite on it.
- [harsieve](https://github.com/DushaneW/harsieve): turns a HAR capture into a metadata-only bundle you can share.
- [vaultcore](https://github.com/DushaneW/vaultcore): Bitcoin wallet internals in Rust, with a WebAssembly build. A learning project, not audited.
- [hindcast](https://github.com/DushaneW/hindcast): incident investigation agent with replayable traces.
- [agentic-reliability-lab](https://github.com/DushaneW/agentic-reliability-lab): records and grades tool-using agent runs.
- [Couchlab](https://github.com/DushaneW/Couchlab): measures and tunes Android TV devices over ADB, with rollback.
- [PrintMedic](https://github.com/DushaneW/PrintMedic): Windows printer diagnostics over IPP, mDNS and WS-Discovery.
- [XBOX-emulator](https://github.com/DushaneW/XBOX-emulator): original Xbox emulator in C# with a Direct3D 12 renderer.
- [Voice-AI-Studio](https://github.com/DushaneW/Voice-AI-Studio): local recording, TTS and transcription app.
- [Face-Swap](https://github.com/DushaneW/Face-Swap): local face swapping for photos, video and webcam.
- [trade-bot-AI](https://github.com/DushaneW/trade-bot-AI): trading bot that never trades without your confirmation.


