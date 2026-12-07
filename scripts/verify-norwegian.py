#!/usr/bin/env python3
"""Offline, disposable smoke checks for Norwegian STT and named local workflows."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
FIXTURE_FILE = ROOT / "scripts" / "norwegian-tests" / "cases.json"
WORKFLOW_FILE = ROOT / "scripts" / "norwegian-tests" / "workflow-cases.json"
DEV_DISCOVERY = Path.home() / "Library" / "Application Support" / "TypeWhisper-Dev" / "api-discovery.json"
DEFAULT_MODEL = "klang-pianissimo-no"
DEFAULT_ENGINE = "parakeet"
DEFAULT_BOKMAL_WORKFLOW = "Norsk språkvask (Bokmål)"
DEFAULT_NYNORSK_WORKFLOW = "Norsk språkvask (Nynorsk)"


def normalize_text(value: str) -> str:
    """Case-fold and turn punctuation into spaces while retaining Norwegian letters."""
    value = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.findall(r"[^\W_]+", value, flags=re.UNICODE))


def canonical_words(value: str) -> list[str]:
    number_words = {
        "null": "0", "to": "2", "tre": "3", "fire": "4", "fem": "5",
        "seks": "6", "sju": "7", "syv": "7", "åtte": "8", "ni": "9",
        "ti": "10", "elleve": "11", "tolv": "12", "tretten": "13",
        "fjorten": "14", "femten": "15", "seksten": "16", "sytten": "17",
        "atten": "18", "nitten": "19", "tjue": "20",
    }
    return [number_words.get(word, word) for word in normalize_text(value).split()]


def word_error_rate(reference: str, hypothesis: str) -> float:
    """Return WER after treating spelled Norwegian numbers like digits."""
    reference_words = canonical_words(reference)
    hypothesis_words = canonical_words(hypothesis)
    if not reference_words:
        return 0.0 if not hypothesis_words else 1.0

    previous = list(range(len(hypothesis_words) + 1))
    for row, reference_word in enumerate(reference_words, start=1):
        current = [row]
        for column, hypothesis_word in enumerate(hypothesis_words, start=1):
            current.append(min(
                current[-1] + 1,
                previous[column] + 1,
                previous[column - 1] + (reference_word != hypothesis_word),
            ))
        previous = current
    return previous[-1] / len(reference_words)


def raw_word_error_rate(reference: str, hypothesis: str) -> float:
    """Return WER without numeric-word equivalence normalization."""
    reference_words = normalize_text(reference).split()
    hypothesis_words = normalize_text(hypothesis).split()
    if not reference_words:
        return 0.0 if not hypothesis_words else 1.0

    previous = list(range(len(hypothesis_words) + 1))
    for row, reference_word in enumerate(reference_words, start=1):
        current = [row]
        for column, hypothesis_word in enumerate(hypothesis_words, start=1):
            current.append(min(
                current[-1] + 1,
                previous[column] + 1,
                previous[column - 1] + (reference_word != hypothesis_word),
            ))
        previous = current
    return previous[-1] / len(reference_words)


def _edit_distance(reference_words: list[str], hypothesis_words: list[str]) -> int:
    previous = list(range(len(hypothesis_words) + 1))
    for row, reference_word in enumerate(reference_words, start=1):
        current = [row]
        for column, hypothesis_word in enumerate(hypothesis_words, start=1):
            current.append(min(
                current[-1] + 1,
                previous[column] + 1,
                previous[column - 1] + (reference_word != hypothesis_word),
            ))
        previous = current
    return previous[-1]


def aggregate_wer_metrics(pairs: list[tuple[str, str]]) -> dict[str, Any]:
    """Report per-utterance macro and pooled corpus WER under both normalizations."""
    if not pairs:
        return {
            "utterance_count": 0,
            "macro_utterance_wer": None,
            "pooled_corpus_wer": None,
            "macro_utterance_raw_wer": None,
            "pooled_corpus_raw_wer": None,
            "total_edit_count": 0,
            "reference_word_count": 0,
            "raw_total_edit_count": 0,
            "raw_reference_word_count": 0,
        }

    normalized_rates = [word_error_rate(reference, hypothesis) for reference, hypothesis in pairs]
    raw_rates = [raw_word_error_rate(reference, hypothesis) for reference, hypothesis in pairs]
    normalized_references = [canonical_words(reference) for reference, _ in pairs]
    normalized_hypotheses = [canonical_words(hypothesis) for _, hypothesis in pairs]
    raw_references = [normalize_text(reference).split() for reference, _ in pairs]
    raw_hypotheses = [normalize_text(hypothesis).split() for _, hypothesis in pairs]
    reference_word_count = sum(map(len, normalized_references))
    raw_reference_word_count = sum(map(len, raw_references))
    total_edit_count = sum(
        _edit_distance(reference, hypothesis)
        for reference, hypothesis in zip(normalized_references, normalized_hypotheses)
    )
    raw_total_edit_count = sum(
        _edit_distance(reference, hypothesis)
        for reference, hypothesis in zip(raw_references, raw_hypotheses)
    )
    return {
        "utterance_count": len(pairs),
        "macro_utterance_wer": sum(normalized_rates) / len(normalized_rates),
        "pooled_corpus_wer": total_edit_count / reference_word_count if reference_word_count else None,
        "macro_utterance_raw_wer": sum(raw_rates) / len(raw_rates),
        "pooled_corpus_raw_wer": raw_total_edit_count / raw_reference_word_count if raw_reference_word_count else None,
        "total_edit_count": total_edit_count,
        "reference_word_count": reference_word_count,
        "raw_total_edit_count": raw_total_edit_count,
        "raw_reference_word_count": raw_reference_word_count,
    }


def missing_required_terms(text: str, required_terms: list[str]) -> list[str]:
    """Find required terms as normalized whole-word sequences."""
    words = canonical_words(text)
    missing = []
    for term in required_terms:
        term_words = canonical_words(term)
        if not term_words or not any(
            words[index:index + len(term_words)] == term_words
            for index in range(len(words) - len(term_words) + 1)
        ):
            missing.append(term)
    return missing


def validate_wave(path: Path, sample_rate_hz: int = 16000, channels: int = 1) -> None:
    with wave.open(str(path), "rb") as audio:
        if audio.getframerate() != sample_rate_hz:
            raise ValueError(f"{path.name}: expected {sample_rate_hz} Hz, got {audio.getframerate()} Hz")
        if audio.getnchannels() != channels:
            raise ValueError(f"{path.name}: expected {channels} channel(s), got {audio.getnchannels()}")
        if audio.getsampwidth() != 2:
            raise ValueError(f"{path.name}: expected 16-bit PCM, got {audio.getsampwidth() * 8}-bit samples")
        if audio.getnframes() == 0:
            raise ValueError(f"{path.name}: generated audio is empty")


class LocalAPI:
    def __init__(self, discovery_path: Path):
        try:
            discovery = json.loads(discovery_path.read_text(encoding="utf-8"))
            port = int(discovery["port"])
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise RuntimeError(f"Cannot read the dev API discovery file at {discovery_path}") from error
        if not 1 <= port <= 65535:
            raise RuntimeError("The dev API discovery file contains an invalid port")
        self.base_url = f"http://127.0.0.1:{port}"
        self.token = str(discovery.get("token", "")).strip()

    def request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            self.base_url + path,
            data=body,
            method=method,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                **({"Authorization": f"Bearer {self.token}"} if self.token else {}),
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=600) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            raise APIError(error.code, detail) from error
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            raise RuntimeError(f"Dev API {method} {path} failed: {error}") from error
        if not isinstance(data, dict):
            raise RuntimeError(f"Dev API {method} {path} returned a non-object response")
        return data


class APIError(RuntimeError):
    def __init__(self, status: int, detail: str):
        super().__init__(f"HTTP {status}: {detail}")
        self.status = status
        self.detail = detail


def load_cases(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        cases = document["cases"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise RuntimeError(f"Cannot read case data from {path}") from error
    if not isinstance(cases, list) or not cases:
        raise RuntimeError(f"No cases were found in {path}")
    return document, cases


def generate_nora_wave(text: str, destination: Path, sample_rate_hz: int) -> None:
    """Generate a temporary nb_NO Nora clip and convert it to mono 16 kHz PCM."""
    aiff = destination.with_suffix(".aiff")
    say = shutil.which("say")
    afconvert = shutil.which("afconvert")
    if not say or not afconvert:
        raise RuntimeError("macOS `say` and `afconvert` are required to generate disposable Nora fixtures")

    spoken = subprocess.run(
        [say, "-v", "Nora", "-r", "175", "-o", str(aiff), text],
        text=True,
        capture_output=True,
        check=False,
    )
    if spoken.returncode:
        raise RuntimeError(f"Nora speech generation failed: {spoken.stderr.strip() or spoken.returncode}")
    converted = subprocess.run(
        [afconvert, str(aiff), "-f", "WAVE", "-d", f"LEI16@{sample_rate_hz}", "-c", "1", str(destination)],
        text=True,
        capture_output=True,
        check=False,
    )
    if converted.returncode:
        raise RuntimeError(f"WAV conversion failed: {converted.stderr.strip() or converted.returncode}")
    validate_wave(destination, sample_rate_hz=sample_rate_hz)


def require_local_transcription_target(api: LocalAPI, engine_id: str, model_id: str) -> dict[str, Any]:
    status = api.request("GET", "/v1/status")
    if status.get("engine") != engine_id or status.get("model") != model_id:
        raise RuntimeError(
            "Refusing to change engine/model selection. Select the target in the TypeWhisper Dev app first; "
            f"current selection is {status.get('engine')!r} / {status.get('model')!r}."
        )
    model_list = api.request("GET", "/v1/models").get("models", [])
    match = next((item for item in model_list if item.get("engine") == engine_id and item.get("id") == model_id), None)
    if match is None:
        raise RuntimeError(f"The dev app does not report {engine_id}/{model_id} in its model catalog")
    if match.get("downloaded") is not True:
        raise RuntimeError(f"{engine_id}/{model_id} is not downloaded; this harness never starts a model download")
    return {"engine": engine_id, "model": model_id, "loaded_before": match.get("loaded")}


def transcribe_local_file(api: LocalAPI, audio_path: Path, language: str) -> tuple[dict[str, Any], float]:
    started = time.perf_counter()
    result = api.request("POST", "/v1/transcribe/local-file", {
        "path": str(audio_path),
        "language": language,
        "apply_corrections": False,
    })
    wall_seconds = time.perf_counter() - started
    return result, wall_seconds


def confirm_nynorsk_is_refused(api: LocalAPI, audio_path: Path) -> dict[str, Any]:
    try:
        result = api.request("POST", "/v1/transcribe/local-file", {
            "path": str(audio_path),
            "language": "nn",
            "apply_corrections": False,
        })
    except APIError as error:
        detail = error.detail.casefold()
        if error.status < 400 or not any(marker in detail for marker in ("nynorsk", "language", "nn")):
            raise RuntimeError(f"Nynorsk refusal returned an unexpected error: {error}") from error
        return {"status": error.status, "message": error.detail, "passed": True}
    return {
        "status": 200,
        "message": "The Parakeet model accepted language=nn; expected an explicit Nynorsk refusal",
        "transcript": result.get("text", ""),
        "passed": False,
    }


def exact_workflow(api: LocalAPI, name: str) -> dict[str, str]:
    workflows = api.request("GET", "/v1/workflows").get("workflows", [])
    matches = [item for item in workflows if item.get("name") == name]
    if len(matches) != 1:
        names = ", ".join(sorted(item.get("name", "") for item in workflows)) or "(none)"
        raise RuntimeError(f"Expected one enabled headless workflow named {name!r}; available: {names}")
    return {"id": matches[0]["id"], "name": name}


def require_ready_local_llm(api: LocalAPI, model_id: str) -> None:
    models = api.request("GET", "/v1/llm/models").get("models", [])
    local_matches = [
        item for item in models
        if item.get("provider_name") == "Local LLM (MLX)"
        and item.get("model_id") == model_id
        and item.get("ready") is True
    ]
    if not local_matches:
        raise RuntimeError(
            f"Local LLM (MLX) model {model_id!r} is not ready. Cleanup checks will not fall back to a cloud provider."
        )


def run_workflow(api: LocalAPI, workflow: dict[str, str], text: str, language: str) -> tuple[str, float]:
    started = time.perf_counter()
    result = api.request("POST", "/v1/workflows/run", {
        "workflow_id": workflow["id"],
        "text": text,
        "language": language,
    })
    wall_seconds = time.perf_counter() - started
    if result.get("workflow_name") != workflow["name"]:
        raise RuntimeError(f"API ran {result.get('workflow_name')!r}, expected {workflow['name']!r}")
    return str(result.get("text", "")), wall_seconds


def evaluate_text(case: dict[str, Any], output: str) -> dict[str, Any]:
    wer = word_error_rate(str(case["reference"]), output)
    raw_wer = raw_word_error_rate(str(case["reference"]), output)
    missing = missing_required_terms(output, list(case.get("required_terms", [])))
    missing_groups = [
        group for group in case.get("required_term_groups", [])
        if not any(not missing_required_terms(output, [term]) for term in group)
    ]
    forbidden = [
        term for term in case.get("forbidden_terms", [])
        if not missing_required_terms(output, [term])
    ]
    max_wer = float(case.get("max_wer", 1.0))
    stripped_output = output.strip()
    punctuation = case.get("punctuation", {})
    bad_punctuation = [mark for mark in punctuation.get("must_contain", []) if mark not in output]
    capitalized = bool(stripped_output) and stripped_output[0].isupper()
    terminal_mark_ok = not punctuation.get("must_end_with_period", False) or stripped_output.endswith(".")
    return {
        "wer": round(wer, 4),
        "raw_wer": round(raw_wer, 4),
        "max_wer": max_wer,
        "missing_required_terms": missing,
        "missing_required_term_groups": missing_groups,
        "forbidden_terms_present": forbidden,
        "starts_with_uppercase": capitalized,
        "ends_with_expected_punctuation": terminal_mark_ok,
        "required_punctuation_missing": bad_punctuation,
        "passed": wer <= max_wer and not missing and not missing_groups and not forbidden
            and capitalized and terminal_mark_ok and not bad_punctuation,
    }


def run_stt(api: LocalAPI, args: argparse.Namespace, document: dict[str, Any], cases: list[dict[str, Any]]) -> dict[str, Any]:
    sample_rate = int(document.get("sample_rate_hz", 16000))
    report: dict[str, Any] = {
        "fixture_type": document.get("fixture_type"),
        "voice": document.get("voice"),
        "preflight": require_local_transcription_target(api, args.engine, args.model),
        "cases": [],
    }
    nynorsk_refusal = None
    with tempfile.TemporaryDirectory(prefix="typewhisper-norwegian-") as temp_name:
        temp_dir = Path(temp_name)
        for case in cases:
            audio = temp_dir / f"{case['id']}.wav"
            generate_nora_wave(str(case["reference"]), audio, sample_rate)
            with wave.open(str(audio), "rb") as generated:
                audio_duration = generated.getnframes() / generated.getframerate()
            if audio_duration < float(case.get("minimum_duration_s", 0)):
                raise RuntimeError(
                    f"{case['id']}: generated clip is {audio_duration:.2f}s, "
                    f"below the {case['minimum_duration_s']}s fixture minimum"
                )
            result, first_wall = transcribe_local_file(api, audio, str(case["language"]))
            score = evaluate_text(case, str(result.get("text", "")))
            engine_matches = str(result.get("engine", "")).casefold() == args.engine.casefold()
            model_matches = str(result.get("model", "")).casefold() == args.model.casefold()
            row = {
                "id": case["id"],
                "language": case["language"],
                "category": case["category"],
                "reference": case["reference"],
                "transcript": result.get("text", ""),
                **score,
                "duration_s": result.get("duration"),
                "fixture_audio_s": round(audio_duration, 3),
                "first_request_wall_s": round(first_wall, 3),
                "model_processing_s": result.get("processing_time"),
                "engine_matches_request": engine_matches,
                "model_matches_request": model_matches,
                "passed": score["passed"] and engine_matches and model_matches,
            }
            report["cases"].append(row)

            if case["id"] == "nb01":
                warm_result, warm_wall = transcribe_local_file(api, audio, str(case["language"]))
                row["warm_request_wall_s"] = round(warm_wall, 3)
                row["warm_model_processing_s"] = warm_result.get("processing_time")
                row["warm_transcript"] = warm_result.get("text", "")
                if (str(warm_result.get("engine", "")).casefold() != args.engine.casefold()
                        or str(warm_result.get("model", "")).casefold() != args.model.casefold()):
                    row["passed"] = False
                    row["warm_engine_model_match"] = False
                else:
                    row["warm_engine_model_match"] = True
                row["warm_wer"] = round(word_error_rate(str(case["reference"]), str(warm_result.get("text", ""))), 4)
                row["warm_missing_required_terms"] = missing_required_terms(
                    str(warm_result.get("text", "")), list(case.get("required_terms", []))
                )
                if row["warm_wer"] > float(case.get("max_wer", 1.0)) or row["warm_missing_required_terms"]:
                    row["passed"] = False

            if case["id"] == "nb01":
                nynorsk_refusal = confirm_nynorsk_is_refused(api, audio)
    report["passed"] = all(row["passed"] for row in report["cases"])
    core = [row for row in report["cases"] if row["category"] == "baseline"]
    stress = [row for row in report["cases"] if row["category"].startswith("adversarial")]
    all_scores = [row["wer"] for row in report["cases"]]
    raw_scores = [row["raw_wer"] for row in report["cases"]]
    pairs = [(str(row["reference"]), str(row["transcript"])) for row in report["cases"]]
    wer_aggregation = aggregate_wer_metrics(pairs)
    report["nynorsk_language_refusal"] = nynorsk_refusal
    report["core_gate"] = {"cases": len(core), "passed": bool(core) and all(row["passed"] for row in core)}
    report["stress_gate"] = {"cases": len(stress), "passed": bool(stress) and all(row["passed"] for row in stress)}
    macro_wer = round(sum(all_scores) / len(all_scores), 4) if all_scores else None
    macro_raw_wer = round(sum(raw_scores) / len(raw_scores), 4) if raw_scores else None
    report["wer_aggregation"] = {
        "prior_macro_utterance_wer_number_normalized": macro_wer,
        "pooled_corpus_wer_number_normalized": round(wer_aggregation["pooled_corpus_wer"], 4)
            if wer_aggregation["pooled_corpus_wer"] is not None else None,
        "prior_macro_utterance_raw_wer": macro_raw_wer,
        "pooled_corpus_raw_wer": round(wer_aggregation["pooled_corpus_raw_wer"], 4)
            if wer_aggregation["pooled_corpus_raw_wer"] is not None else None,
        "utterance_count": wer_aggregation["utterance_count"],
        "total_edit_count": wer_aggregation["total_edit_count"],
        "reference_word_count": wer_aggregation["reference_word_count"],
        "raw_total_edit_count": wer_aggregation["raw_total_edit_count"],
        "raw_reference_word_count": wer_aggregation["raw_reference_word_count"],
        "includes_core_and_stress_cases": True,
    }
    # Keep the existing aggregate fields as aliases for the frozen macro scores.
    report["aggregate_wer"] = macro_wer
    report["aggregate_raw_wer"] = macro_raw_wer
    report["passed"] = report["core_gate"]["passed"] and report["stress_gate"]["passed"] and bool(nynorsk_refusal and nynorsk_refusal["passed"])
    return report


def run_workflow_cases(
    api: LocalAPI,
    cases: list[dict[str, Any]],
    workflow: dict[str, str],
    nynorsk_workflow: dict[str, str],
    local_llm_model: str,
    stt_rows: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    require_ready_local_llm(api, local_llm_model)
    output_rows = []
    for case in cases:
        selected = nynorsk_workflow if case["workflow_kind"] == "nynorsk" else workflow
        text = case["input"]
        row: dict[str, Any] = {"id": case["id"], "workflow": selected["name"], "input": text}
        try:
            output, elapsed = run_workflow(api, selected, text, str(case["language"]))
            row["reference"] = case["reference"]
            row["output"] = output
            row.update(evaluate_text(case, output))
            row["wall_s"] = round(elapsed, 3)
        except RuntimeError as error:
            row.update({"error": str(error), "passed": False})
        output_rows.append(row)

    integrated = None
    if stt_rows:
        source = next((row for row in stt_rows if row["id"] == "nb01"), None)
        if source and source.get("transcript"):
            try:
                output, elapsed = run_workflow(api, workflow, str(source["transcript"]), "nb")
                integrated = {
                    "audio_case": source["id"],
                    "workflow": workflow["name"],
                    "stt_text": source["transcript"],
                    "cleanup_text": output,
                    "required_terms_missing": missing_required_terms(output, ["hjemmefra", "rapporten", "lunsj"]),
                    "wall_s": round(elapsed, 3),
                }
                integrated["passed"] = not integrated["required_terms_missing"]
            except RuntimeError as error:
                integrated = {"audio_case": source["id"], "error": str(error), "passed": False}
    return {
        "local_llm_model": local_llm_model,
        "cases": output_rows,
        "audio_to_cleanup": integrated,
        "passed": all(row["passed"] for row in output_rows) and (integrated is None or integrated["passed"]),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discovery-file", type=Path, default=Path(os.environ.get("TYPEWHISPER_API_DISCOVERY", DEV_DISCOVERY)))
    parser.add_argument("--engine", default=DEFAULT_ENGINE)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--run-workflows", action="store_true", help="Run the two existing named local cleanup workflows")
    parser.add_argument("--cleanup-workflow", default=DEFAULT_BOKMAL_WORKFLOW)
    parser.add_argument("--nynorsk-workflow", default=DEFAULT_NYNORSK_WORKFLOW)
    parser.add_argument("--local-llm-model", default="gemma-4-e4b-it-4bit")
    parser.add_argument("--report", type=Path, help="Also write the JSON results to this path")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        api = LocalAPI(args.discovery_file)
        document, cases = load_cases(FIXTURE_FILE)
        stt_report = run_stt(api, args, document, cases)
        report: dict[str, Any] = {"stt": stt_report}

        if args.run_workflows:
            _, workflow_cases = load_cases(WORKFLOW_FILE)
            workflow = exact_workflow(api, args.cleanup_workflow)
            nynorsk = exact_workflow(api, args.nynorsk_workflow)
            report["workflows"] = run_workflow_cases(
                api,
                workflow_cases,
                workflow,
                nynorsk,
                args.local_llm_model,
                stt_report["cases"],
            )
        report["passed"] = stt_report["passed"] and report.get("workflows", {}).get("passed", True)
    except (RuntimeError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2

    serialized = json.dumps(report, ensure_ascii=False, indent=2)
    print(serialized)
    if args.report:
        args.report.write_text(serialized + "\n", encoding="utf-8")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
