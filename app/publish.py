"""Publish kit for a finished map: everything a map maker needs to share it the way the popular maps ship
(Swiss Alps, Cascadia Falling, the Open Skies maps): a zip with the packed map attached to a GitHub release, and a
listing in the Nuclear Option Mod Manager's registry (NOMNOM) as an add-on of NOCustomMaps.

Writes <out>/<mapId>/publish/:
    <mapId>.zip            the .nomapz (or .nomap), README.txt and the missions folder
    <mapId>.zip.sha256     "sha256:<hex>  <bytes>" (the registry's hash field)
    nomm-manifest.json     the registry entry, ready for a pull request to NOMNOM's modManifests/
    cover.png              1280x720 from the map's preview picture (the mod manager shows one image per entry)
    HOW-TO-PUBLISH.txt     the steps, in order
"""
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path

from . import paths

GAME_VERSION = "0.35.3"
LOADER_MIN = paths.NOCUSTOMMAPS_MIN  # the first NOCustomMaps that loads maps on game 0.35 (Unity 6)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _cover(build: Path, dest: Path) -> bool:
    from PIL import Image
    for name in ("preview.png", "map.png", "roads_preview.png"):
        src = build / name
        if src.exists():
            im = Image.open(src).convert("RGB")
            w, h = im.size
            tw, th = (w, int(w * 9 / 16)) if w * 9 / 16 <= h else (int(h * 16 / 9), h)
            left, top = (w - tw) // 2, (h - th) // 2
            im.crop((left, top, left + tw, top + th)).resize((1280, 720), Image.LANCZOS).save(dest, optimize=True)
            return True
    return False


def make_kit(mid: str, github_owner: str = "", github_repo: str = "") -> dict:
    from .build import built_map
    info = built_map(mid)
    if not info:
        raise ValueError("That map has not finished building yet.")
    out = paths.OUT / mid
    build = paths.BUILD / mid
    cfg = json.loads((paths.MAPS / mid / "map.json").read_text(encoding="utf-8"))
    kit = out / "publish"
    if kit.exists():
        shutil.rmtree(kit)
    kit.mkdir(parents=True)
    ship = out / info["file"]
    zpath = kit / f"{mid}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_STORED) as z:     # the .nomapz is already compressed
        z.write(ship, ship.name)
        if (out / "README.txt").exists():
            z.write(out / "README.txt", "README.txt")
        missions = out / "missions"
        if missions.exists():
            for f in sorted(missions.rglob("*")):
                if f.is_file():
                    z.write(f, str(Path("missions") / f.relative_to(missions)))
    digest, size = _sha256(zpath), zpath.stat().st_size
    (kit / f"{mid}.zip.sha256").write_text(f"sha256:{digest}  {size}\n", encoding="utf-8")
    owner = github_owner.strip() or "YOUR-GITHUB-NAME"
    repo = github_repo.strip() or f"{mid}-map"
    ver = cfg.get("version", "1.0.0")
    tag = f"{mid}-v{ver}"
    short = re.sub(r"[^A-Za-z0-9]", "", cfg["displayName"].title()) or mid
    bases = info.get("airbases", 0)
    manifest = {
        "id": f"NOCustomMaps.{re.sub(r'[^A-Za-z0-9]', '', cfg['author']) or 'Author'}.{short}",
        "displayName": cfg["displayName"],
        "description": (f"{cfg['displayName']}: a real-world map for NOCustomMaps, {round(cfg['tilesPerSide'] * 5.12)} km "
                        f"square with real terrain, roads, towns and {bases} airfields. The host and every player "
                        f"need the same version. Made with Open Skies."),
        "tags": ["Terrain", "Map"],
        "urls": [{"name": "info", "url": f"https://github.com/{owner}/{repo}"}],
        "authors": [cfg["author"]],
        "isClientOrServer": "Both",
        "githubOwner": owner,
        "githubRepoName": repo,
        "autoUpdateArtifacts": "True",
        "releaseTagPrefix": f"{mid}-v",
        "releaseAssetName": zpath.name,
        "artifacts": [{
            "fileName": zpath.name, "version": ver, "category": "release", "type": "addon", "gameVersion": GAME_VERSION,
            "downloadUrl": f"https://github.com/{owner}/{repo}/releases/download/{tag}/{zpath.name}",
            "hash": f"sha256:{digest}",
            "extends": {"id": "NOCustomMaps", "version": LOADER_MIN},
        }],
    }
    (kit / "nomm-manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    has_cover = _cover(build, kit / "cover.png")
    steps = f"""Publishing {cfg['displayName']} ({mid}, version {ver})

1. Make a public GitHub repository, for example {owner}/{repo}. Put cover.png and a README in it.
2. Make a release there with the tag  {tag}  and attach  {zpath.name}  ({size / 2**20:,.0f} MB).
   GitHub keeps release files up to 2 GB; the mod manager can fail on downloads above about 1 GB.
3. Check nomm-manifest.json: your GitHub name, the repository, the description. Add "isAiAssisted" if the
   registry's rules apply to how you made it.
4. Open a pull request to the Nuclear Option Mod Manager registry (github.com/KopterBuzz/NOMNOM), adding the file
   to modManifests/ under the name {manifest['id']}.json.
5. Missions: upload them to the Steam Workshop from the game's mission editor. Their pages should say the map is
   needed and link your release. Every rebuild of the map changes its name in the game
   ({info['prefab']}), so make missions on the build you publish.

Zip SHA-256: {digest}
"""
    (kit / "HOW-TO-PUBLISH.txt").write_text(steps, encoding="utf-8")
    return {"folder": str(kit), "zip": zpath.name, "sizeMB": round(size / 2**20), "sha256": digest,
            "manifest": "nomm-manifest.json", "cover": has_cover}
