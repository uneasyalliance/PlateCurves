#!/usr/bin/env bash
set -uo pipefail

ZIP_PREFIX="plate_curve_grapher"
TARGET_DIR="$HOME/software/PlateCurves"

DOWNLOADS="$HOME/Downloads"

die() {
    echo "Error: $*" >&2
    exit 1
}

# --- Target directory must exist ---------------------------------------------
[[ -d "$TARGET_DIR" ]] || die "target directory '$TARGET_DIR' does not exist"

# --- Exactly one matching zip in ~/Downloads ---------------------------------
shopt -s nullglob
matches=("$DOWNLOADS/${ZIP_PREFIX}"*.zip)
shopt -u nullglob

if (( ${#matches[@]} == 0 )); then
    die "no files matching '${ZIP_PREFIX}*.zip' in $DOWNLOADS"
elif (( ${#matches[@]} > 1 )); then
    echo "Error: found ${#matches[@]} files matching '${ZIP_PREFIX}*.zip' in $DOWNLOADS (expected exactly one):" >&2
    printf '  %s\n' "${matches[@]}" >&2
    exit 1
fi

SRC_ZIP="${matches[0]}"
ZIP_NAME="$(basename "$SRC_ZIP")"
DEST_ZIP="$TARGET_DIR/$ZIP_NAME"
echo "Found: $SRC_ZIP"

# --- Git: no unstaged modifications or untracked files -----------------------
git -C "$TARGET_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1 \
    || die "'$TARGET_DIR' is not inside a git repository"

if ! git -C "$TARGET_DIR" diff --quiet; then
    echo "Error: there are unstaged modified files:" >&2
    git -C "$TARGET_DIR" diff --name-only >&2
    exit 1
fi

untracked="$(git -C "$TARGET_DIR" ls-files --others --exclude-standard)"
if [[ -n "$untracked" ]]; then
    echo "Error: there are untracked files:" >&2
    echo "$untracked" >&2
    exit 1
fi

# --- Move zip into TARGET_DIR (ask if already there) -------------------------
if [[ -e "$DEST_ZIP" ]]; then
    while true; do
        read -r -p "'$DEST_ZIP' already exists. [r]eplace or [q]uit? " answer </dev/tty
        case "$answer" in
            r|R) break ;;
            q|Q) echo "Quitting at user request."; exit 1 ;;
            *)   echo "Please enter r or q." ;;
        esac
    done
fi

mv -f "$SRC_ZIP" "$DEST_ZIP" || die "failed to move '$SRC_ZIP' to '$TARGET_DIR'"
echo "Moved to $DEST_ZIP"

# --- Unzip, overwriting existing files ---------------------------------------
unzip -o -q "$DEST_ZIP" -d "$TARGET_DIR" || die "failed to unzip '$DEST_ZIP'"
echo "Unzipped into $TARGET_DIR"

# --- Remove the moved zip ----------------------------------------------------
rm -f "$DEST_ZIP" || die "failed to remove '$DEST_ZIP'"
echo "Removed $DEST_ZIP"

# --- clear cache --------------------------------------------------------------
find . -name __pycache__ -prune -exec rm -rf {} +

# --- Run checks --------------------------------------------------------------
cd "$TARGET_DIR" || die "could not cd into '$TARGET_DIR'"

echo "------- run_all.py -----------"
python3 tests/run_all.py
echo "------- test_real_qt.py ------"
python3 tests_qt/test_real_qt.py
echo "------- mypy -----------------"
mypy plate_curve_grapher.py
echo "------------------------------"
echo "All steps completed."
