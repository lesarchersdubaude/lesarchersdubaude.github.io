"""Envoie une notification push (OneSignal) pour chaque nouveauté du club :
- nouvelle actualité du club (contenu/actus.json), datée de moins de 14 jours ;
- nouveau concours organisé par le club dans le calendrier FFTA (data/calendrier.json).
Les nouveautés déjà notifiées sont notées dans data/notifications-envoyees.json : jamais deux fois la même.
Variable : ONESIGNAL_REST_API_KEY (secret GitHub). Option --initialiser : tout marquer comme déjà envoyé, sans rien envoyer."""
import datetime, json, os, re, sys
import requests

APP_ID = "b5bc647a-28d2-4ac2-99ed-bf544f956a0e"
SITE = "https://lesarchersdubaude.github.io/"
ICONE = SITE + "img/icon-192.png"
ETAT = "data/notifications-envoyees.json"
MAX_PAR_PASSAGE = 3  # garde-fou : jamais plus de 3 notifications d'un coup

def lire(p, defaut):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return defaut

def nouveautes():
    out, aujourd_hui = [], datetime.date.today()
    for a in lire("contenu/actus.json", []):
        try:
            d = datetime.date.fromisoformat(str(a.get("date", ""))[:10])
        except ValueError:
            continue
        if (aujourd_hui - d).days > 14 or not a.get("titre"):
            continue
        texte = re.sub(r"\*\*(.+?)\*\*", r"\1", a.get("texte", "")).strip().split("\n")[0]
        out.append(("actu:" + a.get("date", "") + ":" + a["titre"], "Les Archers du Baude", a["titre"] + (" : " + texte[:110] + "…" if len(texte) > 110 else (" : " + texte if texte else "")), SITE + "#actus"))
    for c in lire("data/calendrier.json", {}).get("concours", []):
        if re.search(r"ROBION|BAUDE", c.get("club", ""), re.I) and not c.get("annule"):
            out.append(("concours:" + c.get("url", ""), "Concours au club", f"{c.get('titre', 'Concours')} ({c.get('dates', '')}) : les inscriptions sont annoncées sur le calendrier FFTA.", SITE + "#calendrier"))
    return out

def envoyer(cle, titre, texte, lien):
    cle = cle.strip()
    essais = [("Total Subscriptions", "Key "), ("Subscribed Users", "Key "), ("Active Subscriptions", "Key ")]
    for segment, prefixe in essais:
        r = requests.post("https://api.onesignal.com/notifications?c=push", timeout=30,
                          headers={"Authorization": prefixe + cle, "Content-Type": "application/json"},
                          json={"app_id": APP_ID, "target_channel": "push", "included_segments": [segment],
                                "headings": {"en": titre, "fr": titre}, "contents": {"en": texte, "fr": texte},
                                "url": lien, "chrome_web_icon": ICONE})
        if "--test" in sys.argv:
            os.makedirs("data", exist_ok=True)
            open("data/test-notification.txt", "a", encoding="utf-8").write(f"{datetime.datetime.now().isoformat(timespec='seconds')} [{segment} / {prefixe.strip()}] {r.status_code} {r.text[:400]}\n")
        rep = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        if r.ok and rep.get("id"):
            return True
        if r.ok and "not subscribed" in r.text and segment == essais[-1][0]:  # personne d'abonné : inutile de réessayer
            print("Envoyé :", titre, "-", texte[:60], "|", r.text[:120])
            return True
        print("Réponse OneSignal (" + segment + ") :", r.status_code, r.text[:200])
    return False

def main():
    if "--test" in sys.argv:
        cle = os.environ.get("ONESIGNAL_REST_API_KEY", "")
        if not cle:
            sys.exit("Clé OneSignal absente.")
        ok = envoyer(cle, "Les Archers du Baude", "Test : les notifications du club fonctionnent !", SITE + "#actus")
        sys.exit(0 if ok else "Échec de l'envoi de test.")
    deja = set(lire(ETAT, []))
    a_envoyer = [n for n in nouveautes() if n[0] not in deja]
    if "--initialiser" in sys.argv:
        deja.update(n[0] for n in a_envoyer); a_envoyer = []
    cle = os.environ.get("ONESIGNAL_REST_API_KEY", "")
    if a_envoyer and not cle:
        print("Clé OneSignal absente : rien n'est envoyé (les nouveautés restent en attente).")
        return
    for n in a_envoyer[:MAX_PAR_PASSAGE]:
        if envoyer(cle, *n[1:]):
            deja.add(n[0])
    os.makedirs("data", exist_ok=True)
    json.dump(sorted(deja), open(ETAT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
