"""Publie sur le site les photos validées du dossier Google Drive « Photos du site ».
Chaque sous-dossier = un album. Lancé chaque nuit par GitHub Actions.
Variables : GOOGLE_API_KEY (secret GitHub), DOSSIER_PHOTOS (identifiant du dossier, dans le workflow)."""
# Premier lancement : 12/12/2026 ; liste d exclusion des mineurs ajoutée le même jour (v2)
import io, json, os, re, sys, unicodedata
import requests
from PIL import Image, ImageOps

API = "https://www.googleapis.com/drive/v3/files"
KEY = os.environ.get("GOOGLE_API_KEY", "")
RACINE = os.environ.get("DOSSIER_PHOTOS", "")
SORTIE = "photos"
TAILLE, VIGNETTE = 1600, 480

def lister(parent, mime_filtre):
    out, token = [], None
    while True:
        p = {"q": f"'{parent}' in parents and trashed = false and {mime_filtre}", "key": KEY,
             "fields": "nextPageToken, files(id, name, mimeType, createdTime, imageMediaMetadata/time, md5Checksum)",
             "pageSize": 1000, "orderBy": "name"}
        if token:
            p["pageToken"] = token
        r = requests.get(API, params=p, timeout=30)
        r.raise_for_status()
        j = r.json()
        out += j.get("files", [])
        token = j.get("nextPageToken")
        if not token:
            return out

def slug(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-") or "album"

def main():
    if not KEY or not RACINE:
        print("Clé Google ou dossier non configuré : albums non mis à jour.")
        return
    os.makedirs(SORTIE, exist_ok=True)
    exclues = set()
    if os.path.exists("data/photos-exclues.txt"):
        exclues = {l.strip() for l in open("data/photos-exclues.txt", encoding="utf-8") if l.strip() and not l.startswith("#")}
    albums, gardes = [], set()
    for dossier in lister(RACINE, "mimeType = 'application/vnd.google-apps.folder'"):
        s = slug(dossier["name"])
        photos = []
        for f in lister(dossier["id"], "mimeType contains 'image/'"):
            if f["id"] in exclues:
                continue
            base = f"{s}/{f['id']}"
            grand, petit = f"{SORTIE}/{base}.jpg", f"{SORTIE}/{base}-v.jpg"
            gardes.update([grand, petit])
            if not (os.path.exists(grand) and os.path.exists(petit)):
                r = requests.get(f"{API}/{f['id']}", params={"alt": "media", "key": KEY}, timeout=120)
                r.raise_for_status()
                im = ImageOps.exif_transpose(Image.open(io.BytesIO(r.content))).convert("RGB")
                os.makedirs(os.path.dirname(grand), exist_ok=True)
                g = im.copy(); g.thumbnail((TAILLE, TAILLE)); g.save(grand, "JPEG", quality=82)  # sans données EXIF (GPS)
                v = im.copy(); v.thumbnail((VIGNETTE, VIGNETTE)); v.save(petit, "JPEG", quality=78)
            date = (f.get("imageMediaMetadata") or {}).get("time") or f.get("createdTime", "")
            photos.append({"src": grand, "vignette": petit, "date": date[:10].replace(":", "-")})
        if photos:
            photos.sort(key=lambda p: p["date"])
            albums.append({"titre": dossier["name"], "id": s, "date": photos[-1]["date"], "photos": photos})
    # supprime les photos retirées du Drive
    for racine, _, fichiers in os.walk(SORTIE):
        for n in fichiers:
            chemin = os.path.join(racine, n).replace(os.sep, "/")
            if chemin not in gardes:
                os.remove(chemin)
    albums.sort(key=lambda a: a["date"], reverse=True)
    os.makedirs("data", exist_ok=True)
    with open("data/albums.json", "w", encoding="utf-8") as fh:
        json.dump({"albums": albums}, fh, ensure_ascii=False, indent=1)
    print(len(albums), "albums,", sum(len(a["photos"]) for a in albums), "photos")

if __name__ == "__main__":
    main()
