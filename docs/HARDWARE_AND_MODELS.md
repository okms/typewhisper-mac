# Norwegian dictation hardware and models

The development build uses `~/Library/Application Support/TypeWhisper-Dev`. The paths below are relative to this directory. Weights and test recordings stay outside Git.

| Component | Local configuration |
| --- | --- |
| Host | Apple M4 Pro, arm64, 48 GiB unified memory, 364 GiB free at initial inspection |
| System | macOS 27.2.1 (26B131), Xcode 27.2 (27B52), Swift 6.4.2 |
| Speech | KlangAI/pianissimo-no-coreml, top-level 8-bit palettized Core ML models, revision `d93fe7c49d87ab03355507324a58118990a025a3` |
| Speech path | `Models/KlangPianissimo/` |
| Cleanup | mlx-community/gemma-4-e4b-it-4bit, revision `475b9088d29754a3379866cf5aeb6b41acd313c2` |
| Cleanup path | `PluginData/com.typewhisper.local-llm-mlx/models/models--mlx-community--gemma-4-e4b-it-4bit/snapshots/475b9088d29754a3379866cf5aeb6b41acd313c2/` |
| Test audio | macOS Nora (`nb_NO`), synthesized locally and converted to 16 kHz mono PCM |

Klang's 22 runtime files total 648,933,266 bytes. The installer verifies Git blob IDs and LFS SHA-256 digests against the pinned snapshot. The larger fp16 graph made the same clock and acronym errors on this Mac. Both precisions returned identical words on five human-read Norwegian samples. The 8-bit variant is the installed default.

The Gemma weight file is 5,146,800,534 bytes. Its SHA-256 is `932b8271fc3fe65adcc78b96c10c6268bbfb13e8f67d1358727c0d6ee97e1eff`. The native MLX plugin opens the snapshot listed above. On this installation, its `model.safetensors` is a symlink into the sibling `PluginData/com.typewhisper.local-llm-mlx/models/blobs/` directory. Back up the whole `models/` tree to preserve both the files and their links. E4B 4-bit retained colloquial wording and times better than the tested E2B candidate. E4B 8-bit produced the same four comparison outputs. The pinned MLX plugin marks the larger 26B-A4B model experimental because its runtime cannot load the MoE router and expert tensors. On this 48 GiB machine the fork defaults to keeping the local models loaded. You can change the local model unload timeout in Settings → Advanced.

[Speech model card](https://huggingface.co/KlangAI/pianissimo-no-coreml) · [Cleanup model card](https://huggingface.co/mlx-community/gemma-4-e4b-it-4bit) · [Local benchmarks](TEST_REPORT.md)
