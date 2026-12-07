# Norwegian fork worklog

## 2026-12-07, Oslo

- Cloned the public macOS project into a fresh checkout and created the local branch `norwegian-local` at `1a5f92391a35a4028e0a48e5f87a3232c99aebef`.
- Parallel scouts inspected hardware, TypeWhisper's plugin host and the Pianissimo snapshot. The implementation work was divided among speech, cleanup and verification. The lead integrated the app targets, onboarding, build and smoke tests.
- Selected the Debug data domain after finding an existing release data directory. An initial partial speech download was moved to the development directory. The fork builds and embeds both local plugins from source.
- The selected developer directory initially pointed to Command Line Tools. Used a per-command Xcode path. The user accepted the Xcode license, and the build downloaded the Metal toolchain. Seeded the two signed-hash-verified ONNX archives with upstream's cache script.
- First app build stopped at Xcode's MLX CudaBuild package plugin prompt. The pinned plugin returns no build commands on this Mac. Adopted upstream CI's per-build `-skipPackagePluginValidation` option.

## Model and integration verification

- An incomplete Hugging Face tree listing initially omitted two Prompt files. The speech installer now checks each model directory and verifies all 22 files against the pinned revision.
- The app's on-demand timeout left the engine unloaded after launch. New installations on machines with at least 32 GiB now keep both selected models warm. A fresh launch reported the Klang engine ready before any transcription request.
- The host originally turned a direct Nynorsk request into automatic Bokmål. The plugin now advertises its single supported output language to the host and rejects direct Nynorsk requests. The independent Nynorsk cleanup workflow accepts Bokmål source text.
- Compared 8-bit Core ML, fp16 Core ML and the official int8 ONNX decoder on the same speech. Tested trailing silence and human-read FLEURS recordings. Neither alternative recovered the complete clock time in the synthetic test. Kept the smaller 8-bit Core ML model and recorded the failures.
- Compared native MLX cleanup models and tested the presets both through the plugin and as actual stored workflows. App Store and direct builds caught a missing import and initializer argument order. The workflow tests also caught a missing language serialization argument.
- Created the personal GitHub fork on request. `origin` points to the fork and `upstream` to the original project. The upgrade guide covers the persistent data and the separation between Git branches and local model snapshots.
- The full app suite exposed an upstream Contacts test that assumed English sorting of “Aaron” and “Abby”. The host’s Norwegian collation sorts “Aa” with “Å”. The test now verifies the same priority and clipping rules against the active collation. Production dictionary behavior was preserved.
- Replayed actual workflow prompts through the app's authenticated loopback API. Shorter instructions, the native custom workflow template and explicit compound-word guidance fixed the Bokmål cleanup regression. Checked both Nynorsk source-language hints and preserved the final spoken command. The shipped presets passed all six text cases.
- Rechecked all pinned files, the real app model selections and both stored prompts. Reopened the signed daily app without temporary API settings. Kept the failed speech examples in the automated checks.
- Final direct and App Store builds passed. The app and SDK suites reported zero failures. Verified the documented private backup/restore procedure on a disposable fixture, including relative model links, preferences and API-token exclusion.

- 2026-12-08 — Verified the installed Gemma snapshot resolves into the plugin's shared blob directory. Documented backup scope and migration to the upstream release. Added a manual Apple Intelligence workflow in the local app and compared it with the existing Gemma workflow after the system model became available. See TEST_REPORT.md for timings, punctuation differences and self-correction results.
