#!/usr/bin/env bash
set -euo pipefail

pre_commit="$PWD/scripts/pre-commit.sh"
format_java="$PWD/scripts/format-java.sh"

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE

# 1. Verify scripts/pre-commit.sh staged-file routing inside a clean temp git repository.
repo="$work/repo"
mkdir -p "$repo"
cd "$repo"
git init -q
git config user.name Test
git config user.email test@example.invalid
git config core.hooksPath /dev/null

mkdir -p \
  .agents/skills/testing \
  .husky \
  app/src/main/java/be/hershalpandya/appforkids \
  app/src/main/assets/art/games \
  app/src/main/diagrams \
  app/src/petitsPas/assets/games \
  app/src/petitsPas/assets/audio \
  app/src/test \
  app/src/petitsPasDebug/res/values \
  app/src/proefApp/res/values \
  app/src/proefApp/assets/audio \
  config \
  docs \
  gradle \
  scripts \
  tests

touch \
  README.md \
  .agents/skills/testing/SKILL.md \
  .husky/pre-commit \
  app/build.gradle \
  build.gradle \
  gradle/play-pack.gradle \
  app/lint-baseline.xml \
  app/src/main/AndroidManifest.xml \
  app/src/main/java/be/hershalpandya/appforkids/MainActivity.java \
  app/src/main/java/be/hershalpandya/appforkids/Helper.java \
  app/src/main/assets/art/games/star.webp \
  app/src/main/diagrams/assiettes-2-1.py \
  app/src/petitsPas/assets/games/compter-les-etoiles.json \
  app/src/petitsPas/assets/classification-v1.json \
  app/src/petitsPas/play-packs.json \
  app/src/petitsPas/starter-approvals.json \
  app/src/petitsPas/vocabulary-digests.json \
  app/src/petitsPas/assets/audio/manifest.json \
  app/src/petitsPas/audio-bundles.json \
  app/src/test/screenshot-fingerprints.txt \
  app/src/petitsPasDebug/res/values/strings.xml \
  app/src/proefApp/res/values/strings.xml \
  app/src/proefApp/assets/audio/manifest.json \
  app/src/proefApp/heard-clips.json \
  config/apps.json \
  docs/guide.md \
  pyproject.toml \
  scripts/prose-only.sh \
  scripts/pre-commit.sh \
  scripts/release.py \
  scripts/retry-on-network-error.sh \
  scripts/scan-skills.sh \
  tests/pre-commit-scope.sh

git add .
git commit -qm baseline

assert_plan() {
  local label=$1 expected=$2 actual
  actual=$(bash "$pre_commit" --dry-run)
  if [[ $actual != "$expected" ]]; then
    printf 'Scope mismatch for %s:\n--- expected ---\n%s\n--- actual ---\n%s\n' \
      "$label" "$expected" "$actual" >&2
    exit 1
  fi
}

assert_refused() {
  local label=$1 expected=$2 output
  if output=$(bash "$pre_commit" --dry-run 2>&1); then
    printf 'Expected %s to be refused, got:\n%s\n' "$label" "$output" >&2
    exit 1
  fi
  if [[ $output != *"$expected"* ]]; then
    printf 'Expected %s to name « %s », got:\n%s\n' "$label" "$expected" "$output" >&2
    exit 1
  fi
}

reset_index() {
  git reset -q --hard HEAD
  git clean -qfd
}

# Prose-only commit exits early with zero extra checks.
echo change >> README.md
echo change >> docs/guide.md
git add README.md docs/guide.md
assert_plan "prose-only" ""
reset_index

# Skills-only commit runs no extra checks beyond lint-staged.
echo change >> .agents/skills/testing/SKILL.md
git add .agents/skills/testing/SKILL.md
assert_plan "skills-only" ""
reset_index

# Re-recorded fingerprints alone add no local check; pull request CI renders every screen.
echo change >> app/src/test/screenshot-fingerprints.txt
git add app/src/test/screenshot-fingerprints.txt
assert_plan "screenshot-fingerprints" ""
reset_index

# Python-only commit runs lint:python, typecheck, and test:fast only.
echo "# change" >> scripts/release.py
git add scripts/release.py
assert_plan "python-only" $'npm run lint:python\nnpm run typecheck\nnpm run test:fast'
reset_index

# Release metadata commit (games json / approvals / vocabulary) runs Python checks only.
echo "{}" >> app/src/petitsPas/assets/games/compter-les-etoiles.json
echo "{}" >> app/src/petitsPas/starter-approvals.json
echo "{}" >> app/src/petitsPas/assets/classification-v1.json
git add app/src/petitsPas/assets/games/compter-les-etoiles.json \
  app/src/petitsPas/starter-approvals.json \
  app/src/petitsPas/assets/classification-v1.json
assert_plan "release-metadata" $'npm run lint:python\nnpm run typecheck\nnpm run test:fast'
reset_index

# The Google Play split runs Python checks only.
echo "{}" >> app/src/petitsPas/play-packs.json
git add app/src/petitsPas/play-packs.json
assert_plan "play-packs" $'npm run lint:python\nnpm run typecheck\nnpm run test:fast'
reset_index

# The root build file and the shared pack script each run petitsPas Debug lint.
for file in build.gradle gradle/play-pack.gradle; do
  echo "// change" >> "$file"
  git add "$file"
  assert_plan "$file" './gradlew :app:lintPetitsPasDebug'
  reset_index
done

# Shared Java commit formats only the staged Java file and runs petitsPas Debug lint.
echo "// change" >> app/src/main/java/be/hershalpandya/appforkids/MainActivity.java
git add app/src/main/java/be/hershalpandya/appforkids/MainActivity.java
assert_plan "java-only" $'bash scripts/format-java.sh --check app/src/main/java/be/hershalpandya/appforkids/MainActivity.java\n./gradlew :app:lintPetitsPasDebug'
reset_index

# Deleted Java file skips format-java.sh but still triggers Android lint.
git rm -q app/src/main/java/be/hershalpandya/appforkids/Helper.java
assert_plan "deleted-java" './gradlew :app:lintPetitsPasDebug'
reset_index

# Flavor-only resource edit runs only that flavor's Debug lint.
echo "<!-- change -->" >> app/src/proefApp/res/values/strings.xml
git add app/src/proefApp/res/values/strings.xml
assert_plan "proefApp-res" './gradlew :app:lintProefAppDebug'
reset_index

# Build-type-qualified flavor folder maps to its base flavor Debug lint.
echo "<!-- change -->" >> app/src/petitsPasDebug/res/values/strings.xml
git add app/src/petitsPasDebug/res/values/strings.xml
assert_plan "petitsPasDebug-res" './gradlew :app:lintPetitsPasDebug'
reset_index

# Non-flavor build-type/test folders route to default petitsPas Debug lint.
mkdir -p app/src/debug/res/values app/src/androidTest/java
touch app/src/debug/res/values/strings.xml app/src/androidTest/java/SmokeTest.java
git add app/src/debug/res/values/strings.xml app/src/androidTest/java/SmokeTest.java
assert_plan "non-flavor-source-sets" $'bash scripts/format-java.sh --check app/src/androidTest/java/SmokeTest.java\n./gradlew :app:lintPetitsPasDebug'
reset_index

# config/apps.json triggers both Python checks and petitsPas Debug lint.
echo "{}" >> config/apps.json
git add config/apps.json
assert_plan "config-apps" $'npm run lint:python\nnpm run typecheck\nnpm run test:fast\n./gradlew :app:lintPetitsPasDebug'
reset_index

# Manifest edits check each touched app's recordings; the MP3s themselves are not in git.
echo "{}" >> app/src/petitsPas/assets/audio/manifest.json
echo "{}" >> app/src/proefApp/assets/audio/manifest.json
git add app/src/petitsPas/assets/audio/manifest.json app/src/proefApp/assets/audio/manifest.json
assert_plan "audio-edits" $'uv run --locked python scripts/tracked_media.py\nuv run --locked python scripts/audio_bundles.py check --app petits-pas\nuv run --locked python scripts/read_aloud.py check --app petits-pas\nuv run --locked python scripts/audio_bundles.py check --app proef-app\nuv run --locked python scripts/read_aloud.py check --app proef-app'
reset_index

# A forced recording or golden picture is refused.
mkdir -p app/src/test/screenshots
echo picture > app/src/test/screenshots/home.png
git add -f app/src/test/screenshots/home.png
assert_plan "forced-picture" 'uv run --locked python scripts/tracked_media.py'
reset_index

# So does a new lock file.
echo "{}" >> app/src/petitsPas/audio-bundles.json
git add app/src/petitsPas/audio-bundles.json
assert_plan "bundle-lock" $'uv run --locked python scripts/audio_bundles.py check --app petits-pas\nuv run --locked python scripts/read_aloud.py check --app petits-pas'
reset_index

# A lock file, changed or new, that is left out of the commit is refused.
echo "{}" >> app/src/petitsPas/assets/audio/manifest.json
echo "{}" >> app/src/petitsPas/audio-bundles.json
git add app/src/petitsPas/assets/audio/manifest.json
assert_refused "unstaged-lock" "git add app/src/petitsPas/audio-bundles.json"
reset_index
echo "{}" >> app/src/proefApp/assets/audio/manifest.json
echo "{}" > app/src/proefApp/audio-bundles.json
git add app/src/proefApp/assets/audio/manifest.json
assert_refused "new-unstaged-lock" "git add app/src/proefApp/audio-bundles.json"
reset_index

# Saved speech-to-text answers run the same check.
echo heard >> app/src/proefApp/heard-clips.json
git add app/src/proefApp/heard-clips.json
assert_plan "saved-hearings" $'uv run --locked python scripts/audio_bundles.py check --app proef-app\nuv run --locked python scripts/read_aloud.py check --app proef-app'
reset_index

# Removing an app's folder asks for none of its tasks, which no longer exist.
git rm -rq app/src/proefApp
assert_plan "removed-app" './gradlew :app:lintPetitsPasDebug'
reset_index

# Art edit runs game_art check; diagram edit runs game_art check and diagram verify.
echo art >> app/src/main/assets/art/games/star.webp
git add app/src/main/assets/art/games/star.webp
assert_plan "art-only" 'uv run --locked python scripts/game_art.py check'
reset_index

echo diagram >> app/src/main/diagrams/assiettes-2-1.py
git add app/src/main/diagrams/assiettes-2-1.py
assert_plan "diagram-only" $'uv run --locked python scripts/game_art.py check\nuv run --locked python scripts/diagram.py verify --bundled'
reset_index

# Shell script edits trigger their corresponding test scripts.
echo "# change" >> .husky/pre-commit
git add .husky/pre-commit
assert_plan "husky-hook" 'bash tests/pre-commit-scope.sh'
reset_index

echo "# change" >> scripts/prose-only.sh
git add scripts/prose-only.sh
assert_plan "prose-only-script" $'bash tests/prose-only.sh\nnpm run lint:python\nnpm run typecheck\nnpm run test:fast'
reset_index

echo "# change" >> scripts/retry-on-network-error.sh
echo "# change" >> scripts/scan-skills.sh
git add scripts/retry-on-network-error.sh scripts/scan-skills.sh
assert_plan "shell-helpers" $'bash tests/retry-on-network-error.sh\nbash tests/scan-skills.sh\nnpm run lint:python\nnpm run typecheck\nnpm run test:fast'
reset_index

# Mixed Python + Java + prose commit runs all matching checks (no prose short-circuit).
echo "# change" >> README.md
echo "# change" >> scripts/release.py
echo "// change" >> app/src/main/java/be/hershalpandya/appforkids/MainActivity.java
git add README.md scripts/release.py app/src/main/java/be/hershalpandya/appforkids/MainActivity.java
assert_plan "mixed-commit" $'npm run lint:python\nnpm run typecheck\nnpm run test:fast\nbash scripts/format-java.sh --check app/src/main/java/be/hershalpandya/appforkids/MainActivity.java\n./gradlew :app:lintPetitsPasDebug'
reset_index

# 2. Verify scripts/format-java.sh accepts optional file paths (including spaces) and --fix/--check.
gjf_work="$work/gjf"
mkdir -p "$gjf_work/bin" "$gjf_work/app/src/main" "$gjf_work/scripts"
cp "$format_java" "$gjf_work/scripts/format-java.sh"
touch "$gjf_work/fake.jar"
jar_sha=$(shasum -a 256 "$gjf_work/fake.jar" | awk '{print $1}')
sed -i.bak "s/^sha256=.*/sha256=$jar_sha/" "$gjf_work/scripts/format-java.sh"
rm -f "$gjf_work/scripts/format-java.sh.bak"

cat > "$gjf_work/bin/java" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' "$@" > "$JAVA_ARGS_LOG"
EOF
chmod +x "$gjf_work/bin/java"

touch "$gjf_work/app/src/main/All.java" "$gjf_work/app/src/main/With Space.java"
cd "$gjf_work"

JAVA_ARGS_LOG="$gjf_work/args1.txt" \
JAVA_HOME="$gjf_work" \
GOOGLE_JAVA_FORMAT_JAR="$gjf_work/fake.jar" \
  bash scripts/format-java.sh --check "app/src/main/With Space.java"
expected_args1=$(printf '%s\n' -jar "$gjf_work/fake.jar" --dry-run --set-exit-if-changed "app/src/main/With Space.java")
[[ "$(cat "$gjf_work/args1.txt")" == "$expected_args1" ]] || {
  echo "Unexpected args for scoped --check" >&2
  cat "$gjf_work/args1.txt" >&2
  exit 1
}

JAVA_ARGS_LOG="$gjf_work/args2.txt" \
JAVA_HOME="$gjf_work" \
GOOGLE_JAVA_FORMAT_JAR="$gjf_work/fake.jar" \
  bash scripts/format-java.sh --fix "app/src/main/All.java"
expected_args2=$(printf '%s\n' -jar "$gjf_work/fake.jar" --replace "app/src/main/All.java")
[[ "$(cat "$gjf_work/args2.txt")" == "$expected_args2" ]] || {
  echo "Unexpected args for scoped --fix" >&2
  cat "$gjf_work/args2.txt" >&2
  exit 1
}

JAVA_ARGS_LOG="$gjf_work/args3.txt" \
JAVA_HOME="$gjf_work" \
GOOGLE_JAVA_FORMAT_JAR="$gjf_work/fake.jar" \
  bash scripts/format-java.sh --check
grep -qx -- "--dry-run" "$gjf_work/args3.txt"
grep -qx -- "$gjf_work/app/src/main/All.java" "$gjf_work/args3.txt"
grep -qx -- "$gjf_work/app/src/main/With Space.java" "$gjf_work/args3.txt"
