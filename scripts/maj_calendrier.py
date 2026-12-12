"""Récupère chaque jour sur ffta.fr :
- les concours du Vaucluse et des départements voisins -> data/calendrier.json
- les dernières actualités de la FFTA (titre, date, lien) -> data/actus-ffta.json
Lancé chaque jour par GitHub Actions."""
import json, re, sys, datetime, urllib.parse
import requests
from bs4 import BeautifulSoup

# Identifiants internes du site ffta.fr : 85 = Vaucluse (84), 13 = Bouches-du-Rhône,
# 31 = Gard (30), 4 = Alpes-de-Haute-Provence, 25 = Drôme (26)
DEPS = [85, 13, 31, 4, 25]
MOIS = {m: i + 1 for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
                                         "août", "septembre", "octobre", "novembre", "décembre"])}

def dates(txt):
    """'Le 12 décembre 2026', 'Du 12 au 13 décembre 2026', 'Du 30 janvier au 01 février 2027'"""
    t = txt.lower()
    ms = re.findall(r"(\d{1,2})(?:\s+(janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre))?(?:\s+(\d{4}))?", t)
    ms = [m for m in ms if m[0]]
    if not ms:
        return None, None
    an = next((int(m[2]) for m in reversed(ms) if m[2]), None)
    mois_fin = next((MOIS[m[1]] for m in reversed(ms) if m[1]), None)
    j2 = int(ms[-1][0]); m2 = mois_fin
    j1 = int(ms[0][0]); m1 = MOIS[ms[0][1]] if ms[0][1] else m2
    a1 = an - 1 if m1 > m2 else an
    return datetime.date(a1, m1, j1).isoformat(), datetime.date(an, m2, j2).isoformat()

def calendrier():
    today = datetime.date.today()
    params = [("dep[%d]" % i, d) for i, d in enumerate(DEPS)] + [
        ("discipline", "All"), ("start", today.isoformat()),
        ("end", (today + datetime.timedelta(days=365)).isoformat()),
        ("sort_by", "start"), ("sort_order", "ASC")]
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0 (site du club Les Archers du Baude; lesarchersdubaude@gmail.com)"
    out, vus = [], set()
    for page in range(20):
        url = "https://www.ffta.fr/competitions?" + urllib.parse.urlencode(params + [("page", page)])
        r = s.get(url, timeout=30)
        r.raise_for_status()
        items = BeautifulSoup(r.text, "html.parser").select("article.competition_item")
        if not items:
            break
        for a in items:
            spans = a.select(".competition_item__infos > span")
            disc = spans[0].get_text(" ", strip=True) if spans else ""
            if disc.startswith("Para-tir"):
                continue  # doublon de l'épreuve valide, même concours
            lien = a.select_one(".competition_item__title a")
            url_ep = urllib.parse.urljoin("https://www.ffta.fr", lien["href"]) if lien else ""
            if url_ep in vus:
                continue
            vus.add(url_ep)
            txt_dates = a.select_one(".competition_item__dates").get_text(" ", strip=True)
            debut, fin = dates(txt_dates)
            mandat = a.select_one(".competition_item__mandat_btn")
            head = a.select_one(".competition_item__head")
            out.append({
                "debut": debut, "fin": fin, "dates": txt_dates,
                "titre": a.select_one(".competition_item__title").get_text(" ", strip=True),
                "discipline": disc,
                "club": spans[2].get_text(" ", strip=True) if len(spans) > 2 else "",
                "url": url_ep,
                "mandat": mandat["href"] if mandat else "",
                "annule": "annul" in (a.get_text(" ", strip=True).lower()),
            })
        if len(items) < 30:
            break
    if len(out) < 5:
        sys.exit("Trop peu de concours trouvés (%d) : le site FFTA a peut-être changé, fichier non modifié." % len(out))
    data = {"maj": today.isoformat(), "source": "https://www.ffta.fr/competitions", "concours": out}
    import os; os.makedirs("data", exist_ok=True)
    with open("data/calendrier.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(len(out), "concours enregistrés")

def actus():
    r = requests.get("https://www.ffta.fr/actualites", timeout=30,
                     headers={"User-Agent": "Mozilla/5.0 (site du club Les Archers du Baude; lesarchersdubaude@gmail.com)"})
    r.raise_for_status()
    out = []
    for a in BeautifulSoup(r.text, "html.parser").select("article.node--view-mode-miniature"):
        h2 = a.select_one("h2 a")
        date = a.select_one(".node__submitted small")
        if not h2 or not date:
            continue
        j, m, an = date.get_text(strip=True).split("/")
        badge = a.select_one(".badge-univers")
        out.append({"date": f"{an}-{m}-{j}", "titre": h2.get_text(" ", strip=True),
                    "rubrique": badge.get_text(" ", strip=True) if badge else "",
                    "url": urllib.parse.urljoin("https://www.ffta.fr", h2["href"])})
    if len(out) < 3:
        raise RuntimeError("Trop peu d'actualités trouvées (%d), fichier non modifié." % len(out))
    with open("data/actus-ffta.json", "w", encoding="utf-8") as f:
        json.dump({"maj": datetime.date.today().isoformat(), "source": "https://www.ffta.fr/actualites", "actus": out[:12]},
                  f, ensure_ascii=False, indent=1)
    print(len(out), "actualités enregistrées")

if __name__ == "__main__":
    import os
    os.makedirs("data", exist_ok=True)
    erreurs = []
    for tache in (calendrier, actus):
        try:
            tache()
        except BaseException as e:  # une partie en échec ne bloque pas l'autre
            erreurs.append(f"{tache.__name__} : {e}")
    if erreurs:
        sys.exit("\n".join(erreurs))
