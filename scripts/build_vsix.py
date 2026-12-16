"""Build an offline VS Code extension from the tested pure Python wheel."""

import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "vscode"
DIST = ROOT / "dist"
MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
  <Metadata>
    <Identity Language="en-US" Id="mmadiff" Version="{version}" Publisher="Jdinis8"/>
    <DisplayName>MmaDiff</DisplayName>
    <Description xml:space="preserve">{description}</Description>
    <Tags>{keywords}</Tags>
    <Categories>SCM Providers</Categories>
    <GalleryFlags>Public</GalleryFlags>
    <Properties>
      <Property Id="Microsoft.VisualStudio.Code.Engine" Value="{engine}"/>
      <Property Id="Microsoft.VisualStudio.Code.ExtensionDependencies" Value="vscode.git"/>
    </Properties>
    <Icon>extension/{icon}</Icon>
    <License>extension/LICENSE.txt</License>
  </Metadata>
  <Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation>
  <Dependencies/>
  <Assets>
    <Asset Type="Microsoft.VisualStudio.Services.Icons.Default" Path="extension/{icon}" Addressable="true"/>
    <Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/>
    <Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/README.md" Addressable="true"/>
  </Assets>
</PackageManifest>"""


def main():
    meta = json.loads((APP / "package.json").read_text(encoding="utf-8"))
    version = meta["version"]
    (wheel,) = [
        p for p in DIST.glob("*.whl") if p.name.lower() == f"mmadiff-{version}-py3-none-any.whl"
    ]
    target = DIST / f"mmadiff-{version}.vsix"
    types = {
        "json": "application/json",
        "png": "image/png",
        "js": "application/javascript",
        "py": "text/plain",
        "whl": "application/octet-stream",
        "vsixmanifest": "text/xml",
        "md": "text/markdown",
        "txt": "text/plain",
    }
    with ZipFile(target, "w", compression=ZIP_DEFLATED) as package:
        package.writestr(
            "extension.vsixmanifest",
            MANIFEST.format(
                version=version,
                description=meta["description"],
                engine=meta["engines"]["vscode"],
                icon=meta["icon"],
                keywords=",".join(meta["keywords"]),
            ),
        )
        package.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            + "".join(
                f'<Default Extension="{key}" ContentType="{value}"/>'
                for key, value in types.items()
            )
            + "</Types>",
        )
        for name in ("extension.js", "package.json", "preview.py", "README.md", meta["icon"]):
            package.write(APP / name, "extension/" + name)
        package.write(ROOT / "LICENSE", "extension/LICENSE.txt")
        package.write(wheel, "extension/renderer.whl")
    print(target)


if __name__ == "__main__":
    main()
