"""Copy the effect textures into Roblox Studio's content folder, so effects show on this PC
before anything is uploaded. Run it again after a Studio update.
    python install_local.py
Only you see these files. For a published game, upload them and set FxKit.textures to the ids."""
import glob
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
TEXTURES = os.path.join(HERE, "..", "textures")


def studios():
    roots = [os.path.join(os.environ.get(v, ""), "Roblox", "Versions") for v in ("LOCALAPPDATA", "ProgramFiles(x86)", "ProgramFiles")]
    found = [p for r in roots for p in glob.glob(os.path.join(r, "*", "content")) if glob.glob(os.path.join(p, "..", "RobloxStudio*.exe"))]
    mac = "/Applications/RobloxStudio.app/Contents/Resources/content"
    return found + ([mac] if os.path.isdir(mac) else [])


if __name__ == "__main__":
    contents = studios()
    if not contents:
        raise SystemExit("Roblox Studio was not found")
    for content in contents:
        target = os.path.join(content, "textures", "fxkit")
        os.makedirs(target, exist_ok=True)
        files = glob.glob(os.path.join(TEXTURES, "*.png"))
        for f in files:
            shutil.copy(f, target)
        print(len(files), "textures ->", target)
