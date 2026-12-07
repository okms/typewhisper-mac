# Norwegian dictation fork

## Build and launch

For a fresh checkout of this branch on Apple Silicon, use Xcode with its Metal toolchain, Python 3 and uv for the initial MLX download. From the checkout root, install and verify the pinned snapshots once, then build.

```sh
python3 scripts/install-pianissimo.py
scripts/install-norwegian-llm.sh
scripts/build-norwegian.sh
open "build/TypeWhisper NO.app"
```

On this configured Mac, subsequent launches only require `open "build/TypeWhisper NO.app"`. The model installers also support `--verify-only` for an offline integrity check.

Use **TypeWhisper NO** in Spotlight. **TypeWhisper App Store Dev** is an independently compiled compatibility build with its own sandbox and bundle ID.

The app is built locally with Xcode. Its bundle ID is `com.typewhisper.mac.dev`. The build script uses the Debug data domain to keep the user's release history, profiles and settings separate. On first use, grant Microphone access for recording and Device Control and Data Access (Accessibility) for text insertion. Select the recording shortcut in TypeWhisper Setup.

## Integration

The main Xcode target builds ParakeetPlugin and LocalLLMPlugin and embeds the resulting bundles in `Contents/PlugIns`. The normal TypeWhisper plugin scanner activates bundled plugins. Both run in the app process. The speech provider is `parakeet` and the Norwegian model ID is `klang-pianissimo-no`.

A fresh direct-distribution setup seeds the speech provider, Bokmål and both local model selections before the service container starts. Later launches honor explicit language changes and model unloads. The model weights are in Application Support and are separate from the executable.

## Use

Select **Parakeet** as the transcription engine, **Klang Pianissimo for Norwegian** as its model and **Norwegian Bokmål** as the spoken language. In Settings → Workflows, **Norsk språkvask (Bokmål)** is the global default. **Norsk språkvask (Nynorsk)** is a manual workflow. Both send text to **Local LLM (MLX)** with the explicit `gemma-4-e4b-it-4bit` model. The upstream workflow resolver uses a single candidate for an explicit provider. Neither preset requires a cloud key.

The plugin loads the local encoder, preprocessor, joint network, decoder and vocabulary through FluidAudio's v3 interface. Direct `nn` transcription requires applying Klang’s Prompt graph to `encoder_states` at index 104 in every 15-second window. FluidAudio 0.17.5 selects the Bokmål encoder output internally and exposes no per-window hook for replacing it. The Nynorsk workflow therefore takes a Bokmål transcript and rewrites it locally. Switching to that workflow is the supported route to Nynorsk text.

`TypeWhisperPluginSDK/Plugins/ParakeetPlugin` owns the speech catalog entry, pinned model download, local load and language validation. `TypeWhisper/Models/PromptAction.swift` owns the two prompts. `WorkflowService` seeds actual selectable workflows at first launch, skips existing workflow stores, and leaves deleted defaults deleted on later launches. The workflow seed runs only for the direct arm64 build. This checkout's daily app is ad-hoc signed. A rebuild can require re-authorizing Accessibility for this exact app path.

## Optional Apple Intelligence cleanup

The installed defaults use Gemma locally. For an alternative on a compatible Mac, edit the Bokmål workflow in Settings → Workflows and select Apple Intelligence as its LLM provider when the system model reports ready. Keep Klang selected as the speech model. On the tested macOS 27.2.1 runtime, Foundation Models reported locale support for Bokmål (`nb`) and English, and no support for Nynorsk (`nn`). The Apple cleanup provider was unavailable during verification. Apple requires matching device and Siri languages. [Apple Intelligence system requirements](https://support.apple.com/en-us/121115)

## Upstream upgrades

`origin` is the personal GitHub fork. `upstream` is the original TypeWhisper project. Keep the app in the same Debug data domain across upgrades. Check the app target's plugin dependencies and embed phase, the Parakeet model catalog, the workflow seeding code and the setup wizard when resolving a merge. Keep upstream's package pins unless deliberately upgrading the runtime. [Backup, upgrade, restore and rollback](UPGRADING.md)
