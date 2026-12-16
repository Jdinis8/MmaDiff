#!/usr/bin/env bash
set -euo pipefail
root=$(pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
vers=$(python -c 'import json; print(json.load(open("vscode/package.json"))["version"])')
unzip -q "dist/mmadiff-$vers.vsix" -d "$tmp"
# VS Code accepts private packages locally, so verify visibility separately.
grep -Fq '<GalleryFlags>Public</GalleryFlags>' "$tmp/extension.vsixmanifest"
git init -q "$tmp/demo"
cd "$tmp/demo"
git config user.name Test
git config user.email test@example.org
file='equations α.nb'
cp "$root/tests/notebooks/basics.nb" "$file"
git add .
git commit -qm start
sed -i 's/{"2", "+", "2"}/{"3", "+", "2"}/' "$file"
git add .
sed -i 's/{"3", "+", "2"}/{"4", "+", "2"}/' "$file"
before=$(git write-tree)
timeout 120 xvfb-run -a code --verbose --disable-workspace-trust --disable-extensions \
  --user-data-dir "$tmp/user" --extensions-dir "$tmp/extensions" \
  --extensionDevelopmentPath="$tmp/extension" --extensionTestsPath="$root/vscode/test.js" \
  "$tmp/demo" > "$tmp/test.log" 2>&1 || { tail -80 "$tmp/test.log"; exit 1; }
test -f staged.pass && test -f working.pass || { tail -80 "$tmp/test.log"; exit 1; }
# Install the same artifact a user downloads. Exercise both right-click menus.
cp "$file" another.nb
cp "$root/tests/notebooks/orbit.nb" Orbit.nb
sed 's/"e", " "/"ecc", " "/;s/Mean motion/Mean angular motion/;s/"M"}/"Mtotal"}/' Orbit.nb > Revised.nb
export MMADIFF_SCREENSHOT="$root/dist/preview.png"
mkdir -p "$tmp/profile/User"
echo '{"workbench.secondarySideBar.defaultVisibility":"hidden","editor.minimap.enabled":false,"diffEditor.renderSideBySide":true,"diffEditor.useInlineViewWhenSpaceIsLimited":false,"workbench.startupEditor":"none","window.titleBarStyle":"custom","workbench.list.openMode":"doubleClick","git.openRepositoryInParentFolders":"never","extensions.autoUpdate":false}' > "$tmp/profile/User/settings.json"
code --user-data-dir "$tmp/profile" --extensions-dir "$tmp/installed" --install-extension "$root/dist/mmadiff-$vers.vsix"
timeout 120 xvfb-run -a node "$root/vscode/menus.js" "$tmp"
test "$(git write-tree)" = "$before"
