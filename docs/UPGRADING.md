# Back up and upgrade the Norwegian fork

The default branch of [the personal fork](https://github.com/okms/typewhisper-mac) is `norwegian-local`. Push customizations to `origin`. Fetch new features from [the upstream project](https://github.com/TypeWhisper/typewhisper-mac) using the remote named `upstream`. Local `main` tracks `upstream/main` in this checkout. A plain merge preserves the history of your Norwegian branch.

## Local state

Debug and Release use separate bundle IDs, preferences, Keychain namespaces, and data folders:

| | Debug fork | Upstream Release |
|---|---|---|
| Bundle/preferences domain | `com.typewhisper.mac.dev` | `com.typewhisper.mac` |
| Application Support | `~/Library/Application Support/TypeWhisper-Dev/` | `~/Library/Application Support/TypeWhisper/` |
| Preferences plist | `~/Library/Preferences/com.typewhisper.mac.dev.plist` | `~/Library/Preferences/com.typewhisper.mac.plist` |
| API-key Keychain prefix | `com.typewhisper.mac.dev.apikey.` | `com.typewhisper.mac.apikey.` |

Application Support holds SwiftData files (`history.store`, `workflows.store`, `dictionary.store`, `snippets.store`, `profiles.store`, `usage-statistics.store`, `prompt-actions.store`) and any adjacent `-wal`/`-shm` files; History audio in `audio/`; installed plug-ins in `Plugins/`; and plug-in state in `PluginData/<plugin-id>/`. Local LLM model snapshots use `PluginData/com.typewhisper.local-llm-mlx/models/<repository-id>/`. The Norwegian Parakeet model is in `Models/KlangPianissimo/`. Back up the whole folder to retain history, weights, plug-ins, and metadata together.

Provider keys and account secrets live in Keychain, not those folders or the preferences plist. They are build-scoped; re-enter missing keys in Settings after migration, or rely on configured iCloud Keychain sync. Never put secrets in Git or commands. Treat exported preferences as sensitive because managed preferences can contain a license key.

`api-discovery.json` contains local API discovery data, including its bearer token; `api-port` is runtime state. Exclude both from backups and Git; the app regenerates them. Model repositories can contain `.cache/` metadata inside Application Support; the `ditto` backup retains it. TypeWhisper does not define `~/.cache` as its canonical state or weight location; separate tools may place rebuildable caches there. The in-app portable User Data export omits weights, plug-in bundles, voice profiles, and these runtime files, so it is not a full rollback backup.

## Switching to an upstream release

Replacing or rebuilding the daily app leaves its Application Support folder on disk. For an offline backup of Gemma, copy the entire `PluginData/com.typewhisper.local-llm-mlx/models/` tree. The repository snapshot contains symlinks into the shared `models/blobs/` directory. Klang's runtime files are together in `Models/KlangPianissimo/`.

Once an upstream release supports your preferred Norwegian speech engine and cleanup provider, make the private backup below. Export the desired categories from the fork's User Data settings. Quit the fork, open the direct-distribution upstream app and import the export there. Install or select the speech and cleanup models supported in that release. Check the provider selected in each imported workflow, since plugin and model IDs can change between builds. Run a short dictation with a compound word, a product name and a negation before retiring the fork. You can return to the local build and its separate data directory during the trial. Keep the personal GitHub fork as an archive if you stop maintaining it.

## Comparing Apple Intelligence with Gemma

On the configured Mac, both Bokmål workflows are enabled with the Always trigger. For ordinary dictation, the higher matching row wins. In Settings → Workflows, click ↑ on `Norsk språkvask (Bokmål) – Apple` to use Apple Intelligence, or ↑ on `Norsk språkvask (Bokmål)` to return to Gemma. The rows are adjacent, with Gemma initially first. Each has its own provider override and the same instructions. App- or website-specific matches take priority over Always. To compare the same raw transcript, open each workflow in Settings → Workflows → Edit, paste it into Try It Out and choose Run Test. Both rows are included in a workflow export. macOS manages the on-device Apple model.

## Private backup

Quit TypeWhisper first. Run from the checkout root. This stores a private copy outside the repository, includes the daily app bundle for paired rollback, and uses `ditto` to retain symlinks and macOS metadata. The copy can be large.

```bash
set -euo pipefail
APP_SUPPORT_NAME="TypeWhisper-Dev"       # Release: TypeWhisper
PREFERENCES_DOMAIN="com.typewhisper.mac.dev" # Release: com.typewhisper.mac
APP_SUPPORT="$HOME/Library/Application Support/$APP_SUPPORT_NAME"
BACKUP_ROOT="$HOME/Library/Application Support/TypeWhisper-Backups"
REPO_ROOT="$(cd "$(git rev-parse --show-toplevel)" && pwd -P)"
APP_BUNDLE="${TYPEWHISPER_APP_BUNDLE:-$REPO_ROOT/build/TypeWhisper NO.app}"
APP_BUNDLE_NAME="$(basename "$APP_BUNDLE")"
mkdir -p "$BACKUP_ROOT"
BACKUP_ROOT="$(cd "$BACKUP_ROOT" && pwd -P)"
case "$BACKUP_ROOT/" in "$REPO_ROOT/"*) echo "Backup must be outside the repository." >&2; exit 1;; esac
STAMP="$(date +%Y%m%d-%H%M%S)"
DEST="$BACKUP_ROOT/$APP_SUPPORT_NAME-$STAMP"
STATE_DEST="$DEST/Application Support/$APP_SUPPORT_NAME"
mkdir "$DEST"; mkdir -p "$STATE_DEST"; chmod 700 "$DEST" "$DEST/Application Support" "$STATE_DEST"
if [[ -d "$APP_SUPPORT" ]]; then
  while IFS= read -r -d '' item; do
    name="$(basename "$item")"
    case "$name" in api-discovery.json|api-port) continue;; esac
    ditto --rsrc --extattr --acl "$item" "$STATE_DEST/$name"
  done < <(find "$APP_SUPPORT" -mindepth 1 -maxdepth 1 -print0)
fi
defaults export "$PREFERENCES_DOMAIN" "$DEST/preferences.plist"
chmod 600 "$DEST/preferences.plist"
ditto --rsrc --extattr --acl "$APP_BUNDLE" "$DEST/$APP_BUNDLE_NAME"
printf 'Backup: %s\n' "$DEST"
```

For a Release backup, change the two marked values. Keep the folder encrypted and private. Git is only for source; do not commit user stores, audio, weights, plug-ins, Keychain exports, or backups.
For a Release app outside the checkout, set `TYPEWHISPER_APP_BUNDLE` to its installed `.app` path.

## Merge upstream

On a clean checkout, configure `upstream` once if it is missing, then make an integration branch from the fork's local line:

```bash
git remote add upstream https://github.com/TypeWhisper/typewhisper-mac.git # only if absent
git fetch upstream --prune
git switch norwegian-local
git status --short --branch
git switch -c "integrate/upstream-main-$(date +%Y%m%d)"
git merge --no-ff upstream/main
```

Resolve conflicts on the integration branch, review schema changes, and run the Xcode tests before replacing the daily bundle. The [verification report](TEST_REPORT.md) includes the exact commands. Use a separate macOS account for an isolated runtime rehearsal when an upstream update changes a database schema. Check data-path isolation, plug-in embedding, model catalogs and revisions, and the workflow seed. The Norwegian installers have `--verify-only` modes for validating the installed pinned model files:

```bash
python3 scripts/install-pianissimo.py --verify-only
scripts/install-norwegian-llm.sh --verify-only
```

After verification, `scripts/build-norwegian.sh` updates the stable `build/TypeWhisper NO.app` path. Launch from that same path so macOS can retain its app permission identity:

```bash
scripts/build-norwegian.sh
open "build/TypeWhisper NO.app"
```

Then merge the integration branch to `norwegian-local` and push normally:

```bash
git switch norwegian-local
git merge --no-ff integrate/upstream-main-YYYYMMDD
git push origin norwegian-local
```

Use the integration branch's actual date suffix. If the push is rejected because the remote advanced, fetch `origin`, merge `origin/norwegian-local`, resolve conflicts, and push again. Never force-push. Keep Norwegian-only changes out of `main`.

## Workflows and model revisions

On a fresh direct-distribution first run, Bokmål and Nynorsk workflows seed only if the workflow store is empty and setup is incomplete. Existing workflows are preserved; the app does not overwrite them with new preset text. Review **Settings → Workflows** after upgrades. Edit a preset to adopt revised instructions, or delete it there if unwanted. A deleted seed is not recreated on a later launch. Back up `workflows.store` with preferences so the workflows and seed marker stay consistent.

Use the Norwegian installer verification commands before changing or restoring model weights. Parakeet is pinned to `KlangAI/pianissimo-no-coreml` revision `d93fe7c49d87ab03355507324a58118990a025a3`; the Norwegian MLX installer pins `mlx-community/gemma-4-e4b-it-4bit` revision `475b9088d29754a3379866cf5aeb6b41acd313c2`. The upstream Local LLM catalog resolves an unspecified revision to `main`. Keep using the Norwegian installer for the fork's pinned setup. Review model card, license, language support, and disk requirements before changing pins.

## Restore or roll back

Quit the app, make a fresh backup of the current state, and check `BACKUP` before continuing. The following replaces both state and app, and requires typing `RESTORE`. It preserves the current copies next to their original paths:

```bash
set -euo pipefail
BACKUP="$HOME/Library/Application Support/TypeWhisper-Backups/TypeWhisper-Dev-YYYYMMDD-HHMMSS"
APP_SUPPORT_NAME="TypeWhisper-Dev"       # Release: TypeWhisper
PREFERENCES_DOMAIN="com.typewhisper.mac.dev" # Release: com.typewhisper.mac
APP_SUPPORT="$HOME/Library/Application Support/$APP_SUPPORT_NAME"
STATE_BACKUP="$BACKUP/Application Support/$APP_SUPPORT_NAME"
REPO_ROOT="$(cd "$(git rev-parse --show-toplevel)" && pwd -P)"
APP_BUNDLE="${TYPEWHISPER_APP_BUNDLE:-$REPO_ROOT/build/TypeWhisper NO.app}"
APP_BUNDLE_NAME="$(basename "$APP_BUNDLE")"
test -d "$STATE_BACKUP"
test -d "$BACKUP/$APP_BUNDLE_NAME"
plutil -lint "$BACKUP/preferences.plist"
printf 'Replace app, state, and preferences from %s? Type RESTORE: ' "$BACKUP"
read -r answer; [[ "$answer" == RESTORE ]]
STAMP="$(date +%Y%m%d-%H%M%S)"
if [[ -e "$APP_SUPPORT" ]]; then mv "$APP_SUPPORT" "$APP_SUPPORT.pre-restore-$STAMP"; fi
ditto --rsrc --extattr --acl "$STATE_BACKUP" "$APP_SUPPORT"
if [[ -e "$APP_BUNDLE" ]]; then mv "$APP_BUNDLE" "$APP_BUNDLE.pre-restore-$STAMP"; fi
mkdir -p "$(dirname "$APP_BUNDLE")"
ditto --rsrc --extattr --acl "$BACKUP/$APP_BUNDLE_NAME" "$APP_BUNDLE"
defaults import "$PREFERENCES_DOMAIN" "$BACKUP/preferences.plist"
open "$APP_BUNDLE"
```

For Release, use its matching backup/app bundle and set the two marked values; set `TYPEWHISPER_APP_BUNDLE` to its installed path. Keychain keys are not included; re-enter them or allow Keychain sync. The API discovery token is regenerated. After a schema migration, roll back the old app and matching state together: opening a newer SwiftData store with the old app may reset incompatible stores. Keep the `.pre-restore-*` copies until history, workflows, profiles, and plug-ins check out.
