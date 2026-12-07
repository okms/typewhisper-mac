#!/bin/bash
set -euo pipefail

# Reproducible installer/verifier for the approved native MLX model.
MODEL_ID='mlx-community/gemma-4-e4b-it-4bit'
MODEL_COMMIT='475b9088d29754a3379866cf5aeb6b41acd313c2'
HF_VERSION='0.34.4'
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="$SCRIPT_DIR/model-pins/gemma-4-e4b-it-4bit.json"
DEFAULT_MODELS_DIR="$HOME/Library/Application Support/TypeWhisper-Dev/PluginData/com.typewhisper.local-llm-mlx/models"
MODELS_DIR="$DEFAULT_MODELS_DIR"
VERIFY_ONLY=0

usage() {
  echo 'Usage: scripts/install-norwegian-llm.sh [--verify-only] [--cache-dir PATH]'
}
while (($#)); do
  case "$1" in
    --verify-only) VERIFY_ONLY=1; shift ;;
    --cache-dir)
      if (($# < 2)); then echo 'Missing value for --cache-dir' >&2; usage >&2; exit 2; fi
      MODELS_DIR="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

REPO_DIR="$MODELS_DIR/models--mlx-community--gemma-4-e4b-it-4bit"

verify_cache() {
  python3 - "$REPO_DIR" "$MODEL_COMMIT" "$MODELS_DIR" "$MANIFEST" "$MODEL_ID" "${1:-verify}" <<'PY'
import hashlib
import json
import pathlib
import sys

repo = pathlib.Path(sys.argv[1])
expected_commit = sys.argv[2]
cache_root = pathlib.Path(sys.argv[3])
manifest_path = pathlib.Path(sys.argv[4])
expected_repository = sys.argv[5]
mode = sys.argv[6]
try:
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
except (OSError, json.JSONDecodeError) as exc:
    print(f'Cannot read pinned model manifest: {exc}')
    sys.exit(1)
if (manifest.get('schema_version') != 1 or manifest.get('revision') != expected_commit
        or manifest.get('repository') != expected_repository):
    print('Pinned model manifest does not match the installer revision')
    sys.exit(1)
files = manifest.get('files')
if not isinstance(files, dict) or not files:
    print('Pinned model manifest has no files')
    sys.exit(1)

errors = []
bad_files = []
if mode == 'verify':
    try:
        commit = (repo / 'refs' / 'main').read_text(encoding='ascii').strip()
    except OSError:
        commit = ''
    if commit != expected_commit:
        errors.append(f'refs/main is missing or is not the approved revision {expected_commit}')
snapshot = repo / 'snapshots' / expected_commit
if not snapshot.is_dir():
    errors.append('pinned snapshot directory is missing')

for rel, meta in sorted(files.items()):
    rel_path = pathlib.PurePosixPath(rel)
    if rel_path.is_absolute() or '..' in rel_path.parts:
        errors.append(f'unsafe path in manifest: {rel}')
        bad_files.append(rel)
        continue
    path = snapshot.joinpath(*rel_path.parts)
    try:
        target = path.resolve(strict=True)
    except (OSError, RuntimeError):
        errors.append(f'missing file or broken cache blob: {rel}')
        bad_files.append(rel)
        continue
    if not target.is_file():
        errors.append(f'missing file or broken cache blob: {rel}')
        bad_files.append(rel)
        continue
    try:
        target.relative_to(cache_root.resolve(strict=True))
    except (OSError, ValueError):
        errors.append(f'file resolves outside the Hugging Face cache: {rel}')
        bad_files.append(rel)
        continue
    size = meta.get('size')
    if not isinstance(size, int) or size < 0:
        errors.append(f'invalid size in manifest: {rel}')
        bad_files.append(rel)
        continue
    actual_size = target.stat().st_size
    if actual_size != size:
        errors.append(f'{rel}: size {actual_size}, expected {size}')
        bad_files.append(rel)
        continue
    if 'lfs_sha256' in meta:
        algorithm, expected = 'sha256', meta['lfs_sha256']
        digest = hashlib.sha256()
    elif 'git_blob_sha1' in meta:
        algorithm, expected = 'sha1', meta['git_blob_sha1']
        digest = hashlib.sha1(f'blob {size}\0'.encode('ascii'))
    else:
        errors.append(f'missing checksum in manifest: {rel}')
        bad_files.append(rel)
        continue
    try:
        with target.open('rb') as stream:
            for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b''):
                digest.update(chunk)
    except OSError as exc:
        errors.append(f'cannot read {rel}: {exc}')
        bad_files.append(rel)
        continue
    if digest.hexdigest() != expected:
        errors.append(f'{rel}: {algorithm} checksum mismatch')
        bad_files.append(rel)

for required in ('config.json', 'tokenizer.json', 'model.safetensors'):
    if required not in files:
        errors.append(f'required runtime file is absent from manifest: {required}')
if errors:
    if mode == 'invalid':
        for rel in sorted(set(bad_files)):
            print(rel)
        sys.exit(0)
    print('Norwegian LLM cache verification failed:')
    for error in errors:
        print(f'  - {error}')
    sys.exit(1)
print(f'Norwegian LLM cache verified: {manifest["repository"]} @ {expected_commit}')
print(f'  Checked all {len(files)} pinned files by size and checksum.')
PY
}

publish_main_ref() {
  mkdir -p "$REPO_DIR/refs"
  local ref_tmp="$REPO_DIR/refs/.main.$$"
  printf '%s\n' "$MODEL_COMMIT" > "$ref_tmp"
  mv -f "$ref_tmp" "$REPO_DIR/refs/main"
}

download_model_files() {
  HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_TELEMETRY=1 \
    uvx --from "huggingface_hub==$HF_VERSION" hf download "$MODEL_ID" "$@" \
      --revision "$MODEL_COMMIT" --cache-dir "$MODELS_DIR" >/dev/null
}

if ((VERIFY_ONLY)); then
  verify_cache verify
  exit $?
fi

# A complete valid cache exits offline without checking the Hub.
if verify_cache verify >/dev/null 2>&1; then
  echo 'No download needed.'
  exit 0
fi

# Restore only the branch pointer when the snapshot already verifies.
if verify_cache snapshot >/dev/null 2>&1; then
  publish_main_ref
  verify_cache verify
  exit $?
fi

if ! command -v uv >/dev/null 2>&1; then
  echo 'uv is required to run the pinned Hugging Face CLI (install uv first).' >&2
  exit 1
fi
mkdir -p "$MODELS_DIR"
# Disable implicit token forwarding and telemetry. The repository is public.
# First let the Hub fill missing files normally; only force-download files whose
# pinned checksums still fail. This leaves already-valid large blobs untouched.
echo "Downloading $MODEL_ID at approved revision $MODEL_COMMIT into the TypeWhisper-Dev cache."
download_model_files
if ! verify_cache snapshot >/dev/null 2>&1; then
  invalid_files=()
  while IFS= read -r invalid_file; do
    [[ -n "$invalid_file" ]] && invalid_files+=("$invalid_file")
  done < <(verify_cache invalid)
  if ((${#invalid_files[@]} == 0)); then
    verify_cache snapshot
    exit 1
  fi
  echo "Repairing ${#invalid_files[@]} invalid cached file(s)."
  download_model_files "${invalid_files[@]}" --force-download
  verify_cache snapshot
fi

# Publish refs/main only after the target snapshot passes the immutable manifest.
publish_main_ref
verify_cache verify
