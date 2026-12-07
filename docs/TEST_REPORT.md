# Norwegian fork verification

## Final verification

| Check | Result |
| --- | --- |
| Direct app and App Store compatibility builds | Both succeeded. Daily bundle passed strict signature verification. |
| Native app tests | 4,301 tests, 3 skipped, 0 failures. |
| Plugin SDK tests | 1,627 tests across 48 XCTest runners, 20 skipped, 0 failures. |
| Python verifier unit tests | 8 passed. |
| Pinned model files | All 22 speech files and all 10 MLX snapshot files passed size and checksum verification. An empty-cache MLX installation loaded offline, and an intentionally corrupted copy of its config was repaired. |
| Backup and restore instructions | App, mock store, symlinked model weights and a disposable defaults domain round-tripped. The mock API token was excluded. |
| App cleanup workflows | All 6 cases passed. Audio-to-cleanup passed. |
| Raw speech required-term checks | 4 of 7 passed. The three failures are detailed below. |

## Development iterations

- Xcode initially exited with 69 at license validation. After local acceptance and installing Metal, dependency resolution succeeded. The first compile then stopped at the pinned MLX build plugin. Using the upstream CI build flag allowed compilation.
- The first app build including both embedded plugins succeeded. Targeted Xcode tests for app defaults and setup recommendations passed, 64 tests and zero failures. These tests include an offline Bokmål recommendation and an unload/relaunch preference regression.
- Initial SDK regression run exercised 124 Parakeet tests. Two expected-catalog assertions still described the upstream list. Eight optional upstream tests skipped in the absence of their own fixtures.
- An independent check of the Hugging Face tree found that the first page omitted two Prompt files. The root listing contained 20 selected files. The five individually checked model directories and two vocabulary files total 22.
- An isolated load of the locally built MLX plugin with network model downloads refused succeeded. The 4-bit E4B returned “Vi bruker SharePoint til talegjenkjenning.” and “Jeg skal oppdatere prosjektportalen i morgen.” using a preliminary compact prompt. Model loading took 1.86 s. The first and second requests took 2.02 s and 0.52 s.

## Candidate model comparison

The direct native MLX plugin probe passed a system prompt and each input through the same provider protocol the app uses. Temperature was zero. These are small local samples. The final app workflow adds its own prompt framing.

| Candidate | Measurements with preliminary prompts |
| --- | --- |
| Gemma 4 E2B 4-bit | Three Bokmål snippets took 1.59, 1.08 and 0.70 s. It retained mixed technical terms and negation, and changed colloquial “klokka” and “lenka” to “klokken” and “lenken”. |
| Gemma 4 E4B 4-bit | The same three took 1.73, 1.32 and 0.85 s. It preserved the speaker's colloquial forms. |
| Gemma 4 E4B 8-bit | Compared against E4B 4-bit on four additional inputs. Both generated identical text, including one compound-word error with the initial prompt. The last three requests took 0.59–0.70 s at 8-bit and 0.56–0.68 s at 4-bit. |

E4B 4-bit retained the speaker's wording, fit the latency target on these examples, and matched the tested 8-bit outputs with smaller weights.

## Speech comparisons and offline checks

All seven synthetic recordings used macOS Nora and 16 kHz, mono, signed 16-bit PCM. They included a 40.88 s passage to exercise multiple FluidAudio windows. The fixed suite checks required words separately from WER, so a missing time or product name can fail despite a low average word error rate.

| Path | Pooled number-normalized WER on Nora | Observations |
| --- | --- | --- |
| 8-bit Core ML through the app | 9/168 (5.36%) | Raw pooled WER was 11/168 (6.55%). Three clips failed exact required terms. |
| fp16 Core ML through the native plugin | 8/168 (4.76%) | Recovered “teamet” in the long passage. Same clock and short technical-term errors. |
| Official int8 ONNX, independent CPU implementation | 7/168 (4.17%) | Returned “halv” for “halv tre”, “Team” and “SLK”; still missed the complete time and names. |
| 8-bit Core ML with 500 ms trailing silence, experimental | 7/168 (4.17%) | Recovered “Teams” and “halv”, still omitted “tre”. Padding gave no WER improvement on the human recordings and was left out of the app. |

The independent CPU check used `KlangAI/pianissimo-no-onnx@787efb7be7493f05df20fa8693772d68ce1f3304`, the model's `pianissimo_onnx.load(..., quantization="int8", language="nb")` loader and `onnx-asr==0.12.0`. The app uses Core ML.

Five human recordings were selected by position before running inference, using rows 0–4 of the FLEURS `nb_no/test` split. Audio was decoded with `ffmpeg -i INPUT -ar 16000 -ac 1 -c:a pcm_s16le OUTPUT.wav`. The 8-bit and fp16 plugins produced identical words, with 4 edits in 123 reference words (3.25%) after case, punctuation and number normalization. The five recordings total 64.5 seconds. The 8-bit inference calls totaled 0.604 s, excluding model load. Three clips had zero word edits. One verb inflection differed from the reference. The remaining errors came from fractional dimensions. This is a small sample of read speech. [Google FLEURS](https://huggingface.co/datasets/google/fleurs)

The first Core ML load on this machine took 9.32 s including system compilation. A subsequent process loaded the 8-bit model in 0.31 s. Independent probes also ran with the macOS sandbox profile `(version 1)(allow default)(deny network-outbound (remote ip "*:*"))`. The profile blocked a control HTTPS connection. The speech plugin reproduced the five human transcripts and the packaged MLX plugin cleaned an additional Norwegian sentence. Those tests refused model downloads at the plugin host as well.

## Reproduce the checks

Run from the checkout root. Model integrity checks use only the local snapshots. Native tests use the Xcode project and tracked dependency pins.

```bash
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
python3 scripts/install-pianissimo.py --verify-only
scripts/install-norwegian-llm.sh --verify-only
scripts/build-norwegian.sh
codesign --verify --deep --strict "build/TypeWhisper NO.app"
xcrun swift test --package-path TypeWhisperPluginSDK --jobs 8
python3 -B -m unittest discover -s scripts/norwegian-tests -p 'test_*.py'
mkdir -p .build/no/test-home/Library
TEST_RUNNER_CFFIXED_USER_HOME="$PWD/.build/no/test-home" xcodebuild test \
  -project TypeWhisper.xcodeproj -scheme TypeWhisper -destination 'platform=macOS,arch=arm64' \
  -derivedDataPath .build/NO -skipPackagePluginValidation -disableAutomaticPackageResolution \
  -parallel-testing-enabled NO CODE_SIGN_IDENTITY=- CODE_SIGNING_REQUIRED=NO CODE_SIGNING_ALLOWED=NO
```

The App Store compatibility check was `scripts/appstore/build-dev.sh --check`, using XcodeGen 2.49.0 on PATH. For the real-app suite, quit the daily app before starting this temporary authenticated loopback API. Wait for the selected speech and cleanup models to become ready. The verifier checks both model selections.

```bash
open "build/TypeWhisper NO.app" --args -apiServerEnabled YES -apiServerPort 18978 -apiServerRequiresAuthentication YES
python3 -B scripts/verify-norwegian.py --run-workflows --report .build/no/verification-shipped.json
```

Quit the app after the test and reopen normally. The report includes every raw transcript, expected term, workflow output and timing. The benchmark command currently exits 1 because three speech clips miss required words.

## Results for the packaged app

- Startup discovered Parakeet and Local LLM (MLX), restored both downloaded models and reported Klang ready before any inference call. The two persisted SwiftData workflow instructions matched the strings compiled into the app. Strict ad-hoc code signature verification passed. The daily build relaunched without the temporary API arguments.
- The independent human-speech check was also repeated through the packaged app's local transcription endpoint. It returned the same 4 word edits over 123 reference words in 0.72 s of model processing for 64.5 s of audio.
- Seven synthetic WAV files passed through the app with raw corrections off. Median short-clip response time was 0.10 s. The 40.88 s passage took 0.355 s wall time. One of two baseline clips and three of five stress clips met all exact term checks. The raw output rendered “halv tre” as “hal:30”, “Teams” / “Slack” as “Team” / “SLK”, and “USB-C” as “USBC”. Direct native Nynorsk requests returned an explicit unsupported-language error.
- All four Bokmål cleanup cases matched their reference text exactly. Per-request wall times were 0.716, 0.701, 0.889 and 0.731 s. They exercised filler removal, repetitions, compounds, negation, comma placement, and preservation of SharePoint, TypeWhisper, CoreML and Azure AI Foundry. Both Nynorsk cases met every meaning and grammar check at 1.161 and 1.125 s. They covered a Bokmål source-language hint, definite and indefinite feminine nouns, and preservation of a final spoken command. An additional audio → transcription → Bokmål workflow check passed. The cleanup step for that sentence took 0.951 s.
- Live transcription from this user's microphone and insertion into a third-party app require the user's macOS permission grants. Audio-file tests drove the packaged app and both actual model runtimes.

## Resource use on the M4 Pro

With both local models resident after dictation, `vmmap -summary PID` reported a 4.3 GiB physical footprint and a 5.3 GiB process-lifetime peak. The 3.9 GiB IOAccelerator graphics mapping is part of the shared-memory workload. Eight one-second `ps -p PID -o %cpu=,rss=` observations between requests averaged 0.21% CPU. These measurements cover the daily app only. An independent Xcode test process was running and the system reported normal memory pressure.

## Apple Intelligence and Gemma on the same Bokmål inputs

On 2026-12-08 the M4 Pro reported Apple's local Foundation Models provider available after the Siri language was matched to the English (US) system language. Both installed Bokmål workflows have the same custom instruction and spoken language. The original always runs with Gemma E4B 4-bit. The Apple workflow is manual and pins Apple Intelligence.

The provider comparison used the four Bokmål fixtures from `scripts/norwegian-tests/workflow-cases.json`, the installed instruction, the app's dictated-text boundaries and its existing `evaluate_text` checks. Apple used the fork's `FoundationModelsProvider.process`. Gemma used the built Local LLM plugin with local weights. Wall times below cover one request each. The Gemma model loaded in a separate 1.57 s step. The first Apple call includes first-use work. These samples cover short dictations.

| Fixture | Apple | Gemma |
| --- | ---: | ---: |
| Compound and filler (SharePoint) | 2.97 s | 0.89 s |
| Repetition and compound (TypeWhisper) | 0.48 s | 0.75 s |
| Technical terms and contrast | 0.55 s | 0.91 s |
| Negated instruction | 0.42 s | 0.75 s |

Both passed 4/4. Apple changed “men” to “mens” in the third case. Gemma matched all four references exactly. In an additional self-correction test, both retained the retracted “torsdag” in “torsdag nei fredag klokka 14.30”. Both preserved the time and intended Friday. Both handled “status rapporten” and kept the instruction to hold off sending to the customer. In a separate run through Settings → Workflows → Try It Out, Gemma returned “Vi bruker talegjenkjenning i TypeWhisper.” in 0.9 s. Apple returned the same words in 0.8 s and omitted the final period.

For reproducible **app-level** comparison, use the temporary authenticated API launch documented above and run the shipped verifier once per Bokmål workflow. The Nynorsk workflow and speech accuracy checks also run each time. Compare the four Bokmål rows in the JSON reports.

```bash
python3 -B scripts/verify-norwegian.py --run-workflows --report .build/no/compare-gemma.json
python3 -B scripts/verify-norwegian.py --run-workflows --cleanup-workflow 'Norsk språkvask (Bokmål) – Apple' --report .build/no/compare-apple.json
```

In an isolated Gemma plugin process, Mach physical footprint was 0.006 GiB before activation, 4.15 GiB after loading, and 4.49 GiB after one inference. Separately, one Apple on-device inference service showed about 365–390 MiB in macOS `top` during or shortly after requests. This samples one process. Shared model pages, other services and accelerator allocations prevent inferring Apple's total system-wide cost from this number. Selecting the manual Apple workflow leaves Gemma's independent keep-loaded setting in effect.
