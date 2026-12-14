"""Update an installed, editable Windows Studio. No Git or GitHub login required."""
import hashlib
import json
import os
from pathlib import Path
from contextlib import suppress
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
import urllib.parse
import urllib.request
import zipfile

REPO = "danielveresbelgium/churro-document-studio"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "src/churro_document_studio"
SITE = Path(".venv/Lib/site-packages")
SCRIPTS = Path(".venv/Scripts")
LAUNCHER = SCRIPTS / "churro-document-studio.exe"
LIMIT = 64 * 1024 * 1024
REQUIRED = {
    "pyproject.toml", "README.md", "Start-Studio.bat", "Install-Studio.ps1",
    "update.bat", "scripts/update.py", f"{PACKAGE}/studio.py",
    f"{PACKAGE}/engine.py", f"{PACKAGE}/fast.py", f"{PACKAGE}/restoration/engine.py",
    f"{PACKAGE}/restoration/studio.py", f"{PACKAGE}/restoration/viewer.py",
}


class UpdateError(Exception):
    pass


def version(value):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value):
        raise UpdateError(f"Expected a stable version, received {value!r}.")
    return tuple(map(int, value.split(".")))


def project(folder):
    with (folder / "pyproject.toml").open("rb") as stream:
        info = tomllib.load(stream)["project"]
    if info["name"] != "churro-document-studio":
        raise UpdateError("This is not a Churro Document Studio installation.")
    version(info["version"])
    return info


class GitHubOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        dest = urllib.parse.urlsplit(newurl)
        if dest.scheme != "https" or dest.netloc not in {
            "release-assets.githubusercontent.com", "objects.githubusercontent.com",
        }:
            raise UpdateError("Unexpected download location. Update stopped.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, limit):
    request = urllib.request.Request(url, headers={"User-Agent": "Churro-Studio-Updater"})
    with urllib.request.build_opener(GitHubOnly()).open(request, timeout=30) as response:
        data = response.read(limit + 1)
        if len(data) > limit:
            raise UpdateError("Unexpected download size.")
        return data


def download(release, number, stage):
    name = f"Churro-Document-Studio-{number}-Windows.zip"
    url = f"https://github.com/{REPO}/releases/download/v{number}/{name}"
    asset = next((a for a in release["assets"] if a["name"] == name), None)
    if not asset or asset["browser_download_url"] != url:
        raise UpdateError("Official Windows package not available yet. Try again later.")
    digest = asset.get("digest") or ""
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest) or not 0 < asset["size"] <= LIMIT:
        raise UpdateError("Missing or invalid GitHub SHA-256 or package size.")
    data = fetch(url, asset["size"])
    if len(data) != asset["size"] or "sha256:" + hashlib.sha256(data).hexdigest() != digest:
        raise UpdateError("Download incomplete or SHA-256 mismatch. No files installed.")
    archive = stage / "release.zip"
    archive.write_bytes(data)
    unpack(archive, stage, number)


def managed(name):
    return name in {
        "pyproject.toml", "Start-Studio.bat", "Install-Studio.ps1", "update.bat",
        "LICENSE", "README.md", "README-NL.md", "CHANGELOG.md", "SECURITY.md",
        "THIRD_PARTY_NOTICES.md", "CONTRIBUTING.md", "scripts/update.py",
        "scripts/check.ps1", "assets/studio.png", "assets/segments.png",
        f"{PACKAGE}/studio.ico",
    } or re.fullmatch(r"(?:src/churro_document_studio/(?:\w+/)*\w+\.py|docs/[\w.-]+\.md|tests/test_\w+\.py)", name)


def unpack(archive, stage, number):
    seen = set()
    reserved = getattr(os.path, "isreserved", lambda _: False)
    with zipfile.ZipFile(archive) as z:
        if sum(i.file_size for i in z.infolist()) > LIMIT:
            raise UpdateError("Package expands beyond the size limit.")
        for item in z.infolist():
            if item.is_dir():
                continue
            prefix, _, name = item.filename.partition("/")
            if prefix != "Churro-Document-Studio" or not managed(name):
                continue  # Never deploy examples, data, environments or repository internals.
            path = Path(name)
            if name.casefold() in seen or any(
                reserved(part) for part in path.parts
            ) or stat.S_ISLNK(item.external_attr >> 16):
                raise UpdateError("Unsafe or duplicate package entry.")
            seen.add(name.casefold())
            target = stage / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(item))
    if not all((stage / f).is_file() for f in REQUIRED) or project(stage)["version"] != number:
        raise UpdateError("Wrong release version or missing program files.")


def target(root, relative):
    path = root / relative
    if not path.is_relative_to(root) or ".." in path.parts:
        raise UpdateError("Path outside Studio.")
    for part in (path, *path.parents):
        if part == root:
            break
        if part.is_symlink() or part.is_junction():
            raise UpdateError(f"Refusing to replace a link: {part}")
    return path


def replace(source, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as temp:
        tmp = Path(temp.name)
    try:
        shutil.copy2(source, tmp)
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)


def environment_files(root, dependencies):
    for base in (SITE, SCRIPTS):
        location = target(root, base)
        if dependencies:
            paths = [location]
        elif base == SITE:
            paths = [*location.glob("churro_document_studio-*.dist-info"),
                     location / "churro_document_studio.pth"]
        else:
            paths = [root / LAUNCHER]
        for path in paths:
            for file in path.rglob("*") if path.is_dir() else [path]:
                if file.is_file():
                    yield target(root, file.relative_to(root)).relative_to(root)


def check_pins(root, info):
    from importlib.metadata import distributions

    def normalized(name):
        return re.sub(r"[-_.]+", "-", name).lower()

    installed = {normalized(dist.name): dist.version
                 for dist in distributions(path=[str(root / SITE)]) if dist.name}
    changes = []
    for pin in info["dependencies"]:
        name, sep, expected = pin.partition("==")
        if not sep or not expected:
            raise UpdateError("Unsupported dependency format. Use the release installer.")
        if installed.get(normalized(name)) != expected:
            changes.append(pin)
    return changes


def verify(root, stage, files):
    info = project(stage)
    for file in files:
        if (root / file).read_bytes() != (stage / file).read_bytes():
            raise UpdateError(f"Installed file failed verification: {file}")
    if not (root / LAUNCHER).is_file() or check_pins(root, info):
        raise UpdateError("Missing launcher or incompatible Python packages.")
    with tempfile.TemporaryDirectory() as home:
        subprocess.run(
            [str(root / SCRIPTS / "python.exe"), "-I", "-B", "-c",
             "from importlib.metadata import version; from pathlib import Path; import sys; "
             "from churro_document_studio import studio, restore_tools; "
             "from churro_document_studio.restoration import engine; "
             "assert Path(studio.__file__).resolve().is_relative_to(Path.cwd() / 'src'); "
             "assert version('churro-document-studio') == sys.argv[1]", info["version"]],
            cwd=root, env={**os.environ, "CHURRO_STUDIO_HOME": home}, check=True, timeout=90,
        )


def install(root, stage, uv, backup, changes, previous):
    files = [p.relative_to(stage) for p in stage.rglob("*")
             if p.is_file() and managed(p.relative_to(stage).as_posix())]
    changed = []
    for f in files:
        dest = target(root, f)
        if not dest.exists() or dest.read_bytes() != (stage / f).read_bytes():
            changed.append(f)
            if dest.exists():
                replace(dest, backup / f)
    written = []
    started = False
    try:
        for f in changed:
            replace(stage / f, root / f)
            written.append(f)
        started = True
        subprocess.run(
            [uv, "--no-config", "pip", "install", "--python", str(root / SCRIPTS / "python.exe"),
             *([] if changes else ["--no-deps"]), "-e", "."],
            cwd=root, check=True, timeout=600,
        )
        verify(root, stage, files)
    except BaseException:
        print(f"Installation failed. Restoring previous files from {backup} ...")
        for f in reversed(written):
            if (backup / f).exists():
                replace(backup / f, root / f)
            else:
                (root / f).unlink(missing_ok=True)
        if started:
            added = set(environment_files(root, changes)) - previous
            for f in added:
                (root / f).unlink(missing_ok=True)
            # Empty metadata directories can look like installed distributions to uv.
            new_dirs = {d for f in added for d in f.parents if SITE in d.parents}
            for folder in sorted(new_dirs, key=lambda d: len(d.parts), reverse=True):
                with suppress(OSError):
                    (root / folder).rmdir()
            for f in previous:
                dest = root / f
                if not dest.exists() or dest.read_bytes() != (backup / f).read_bytes():
                    replace(backup / f, dest)
        print("Previous installation restored.")
        raise


def update(root):
    current = project(root)["version"]
    print(f"Churro Document Studio    Installed: {current}")
    release = json.loads(fetch(API, 2 * 1024 * 1024))
    if release["draft"] or release["prerelease"] or not release["tag_name"].startswith("v"):
        raise UpdateError("Not a stable release. No changes made.")
    number = release["tag_name"][1:]
    print(f"Latest stable release: {number}")
    if version(number) <= version(current):
        print("Studio is up to date.")
        return
    notes = release.get("body") or ""
    print("".join(c for c in notes if c.isprintable() or c in "\n\t"))
    if input(f"Install {number}? [y/N] ").strip().lower() not in ("y", "yes", "j", "ja"):
        print("Cancelled. No changes made.")
        return
    uv = shutil.which("uv")
    if not uv:
        raise UpdateError("Install uv as described in README.md, then retry.")
    with tempfile.TemporaryDirectory(prefix="churro-update-") as tmp:
        stage = Path(tmp)
        print("Downloading and verifying the official Windows package...")
        download(release, number, stage)
        changes = check_pins(root, project(stage))
        if changes:
            print("Required desktop packages:", ", ".join(changes))
        backups = target(root, ".studio-backups")
        backups.mkdir(exist_ok=True)
        backup = Path(tempfile.mkdtemp(prefix=current + "-", dir=backups))
        print("Backup:", backup)
        previous = set(environment_files(root, changes))
        for f in previous:
            replace(root / f, backup / f)
        if changes:
            # Keep the original Qt DLLs unlocked while uv replaces dependencies.
            sys.path.insert(0, str(backup / SITE))
        from PySide6.QtCore import QLockFile

        home = Path(os.getenv("CHURRO_STUDIO_HOME") or
                    Path(os.environ["LOCALAPPDATA"]) / "ChurroDocumentStudio")
        home.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(home / "studio.lock"))
        while not lock.tryLock(0):
            if lock.error() != QLockFile.LockError.LockFailedError:
                raise UpdateError("Cannot lock Studio. Check folder permissions.")
            if input("Close Studio and press Enter to retry, or Q to cancel: ").strip():
                print("Cancelled. Studio has not been changed.")
                return
        try:
            if project(root)["version"] != current:
                raise UpdateError("Version changed. Run update.bat again.")
            install(root, stage, uv, backup, changes, previous)
        finally:
            lock.unlock()
    print(f"Update complete. Churro Document Studio {number} is ready.")


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    try:
        update(ROOT)
    except (Exception, KeyboardInterrupt) as exc:
        print(f"Update stopped: {str(exc) or type(exc).__name__}")
        print("Check your connection, available disk space and folder permissions.")
        sys.exit(1)
