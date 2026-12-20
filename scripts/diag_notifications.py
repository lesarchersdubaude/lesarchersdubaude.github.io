"""Diagnostic en lecture seule : interroge OneSignal sur les dernières notifications et le nombre d'abonnés. N'envoie rien."""
import os, requests, datetime
APP_ID = "b5bc647a-28d2-4ac2-99ed-bf544f956a0e"
cle = os.environ["ONESIGNAL_REST_API_KEY"].strip()
h = {"Authorization": "Key " + cle}
out = []
r = requests.get(f"https://api.onesignal.com/apps/{APP_ID}", headers=h, timeout=30)
out.append(f"APP {r.status_code} " + (str({k: r.json().get(k) for k in ('players','messageable_players','chrome_web_origin','site_name')}) if r.ok else r.text[:300]))
r = requests.get(f"https://api.onesignal.com/notifications?app_id={APP_ID}&limit=6", headers=h, timeout=30)
if r.ok:
    for n in r.json().get("notifications", []):
        t = datetime.datetime.fromtimestamp(n.get("queued_at") or 0).isoformat()
        out.append(f"{t} | {(n.get('headings') or {}).get('fr','')} / {(n.get('contents') or {}).get('fr','')[:50]} | envoyés={n.get('successful')} échecs={n.get('failed')} erreurs={n.get('errored')} restants={n.get('remaining')} convertis={n.get('converted')} segments={n.get('included_segments')}")
else:
    out.append(f"NOTIFS {r.status_code} {r.text[:300]}")
open("data/diag-notifications.txt", "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(out))
