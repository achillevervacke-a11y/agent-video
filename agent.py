"""Agent vidéo : histoire (Gemini) -> voix (Gemini TTS) -> animation 3D -> MP4."""
import base64, io, json, os, re, subprocess, sys, time, wave, urllib.request, urllib.error
import numpy as np
from playwright.sync_api import sync_playwright

TEST = "--test" in sys.argv
KEY = os.environ.get("GEMINI_API_KEY", "")
MODELES_TEXTE = ["gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-2.5-flash"]
MODELES_VOIX = ["gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts"]
PLANS = {"ext": "la maison vue de dehors, la nuit",
         "depart": "dans le salon, la mère et l'enfant près de la porte",
         "horloge": "gros plan sur l'horloge",
         "toc": "la porte tremble, on frappe (texte = TOC. TOC. TOC.)",
         "peur": "l'enfant effrayé", "calme": "l'enfant qui réfléchit ou parle",
         "porte": "l'enfant face à la porte fermée",
         "dehors": "dehors, une grande créature à tête de haut-parleur devant la maison",
         "tel": "gros plan sur le téléphone qui affiche le message",
         "porte2": "la porte en lumière rouge, moment menaçant"}
R = 24000

def appel(modeles, corps):
    erreur = ""
    for m in modeles:
        for essai in range(3):
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                data=json.dumps(corps).encode(),
                headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    return json.load(r)["candidates"][0]["content"]["parts"]
            except urllib.error.HTTPError as e:
                erreur = f"{m} : {e.code} {e.read().decode()[:300]}"
                if e.code not in (429, 500, 503): break
            except Exception as e:
                erreur = f"{m} : {e}"
            time.sleep(40 * (essai + 1))
        print("Modèle indisponible :", erreur)
    sys.exit("Aucun modèle n'a répondu. " + erreur)

def verifier(h):
    for c in ("titre", "regle", "heure", "expediteur", "message", "scenes", "resume", "question"):
        if c not in h: raise ValueError("champ manquant : " + c)
    if not 8 <= len(h["scenes"]) <= 16: raise ValueError("il faut 8 à 16 scènes")
    for s in h["scenes"]:
        if s["plan"] not in PLANS: raise ValueError("plan inconnu : " + s["plan"])
        if not s["texte"].strip(): raise ValueError("scène sans texte")
    mots = sum(len(s["texte"].split()) for s in h["scenes"])
    if not 120 <= mots <= 220: raise ValueError(f"{mots} mots, il en faut 140 à 190")

def ecrire(mission):
    consignes = open("consignes.txt", encoding="utf-8").read()
    prompt = f"""Tu écris une courte vidéo TikTok en français, récit à la première personne, suspense, sans gore.
Univers : un enfant seul chez lui la nuit. Histoire et personnages originaux.
Consignes du créateur :
{consignes}
Mission : {mission}
Plans disponibles (n'en invente aucun, et ne raconte que ce que ces plans peuvent montrer) :
{json.dumps(PLANS, ensure_ascii=False, indent=1)}
Réponds en JSON : {{"titre":"","regle":"moins de 40 caractères","heure":"22:03","expediteur":"Maman","message":"6 mots maximum",
"scenes":[{{"plan":"ext","texte":""}}],"question":"question OUI/NON de moins de 45 caractères","resume":"résumé en 3 phrases de toute l'histoire jusqu'ici"}}
10 à 14 scènes, 140 à 190 mots au total."""
    for _ in range(3):
        p = appel(MODELES_TEXTE, {"contents": [{"parts": [{"text": prompt}]}],
                                  "generationConfig": {"responseMimeType": "application/json"}})
        try:
            h = json.loads("".join(x.get("text", "") for x in p)); verifier(h); return h
        except Exception as e:
            print("Histoire refusée :", e); prompt += f"\nCorrige : {e}"
    sys.exit("Impossible d'obtenir une histoire valide.")

def voix(texte):
    if TEST:
        n = int(R * max(1.2, len(texte.split()) * .33)); return (np.sin(np.arange(n) * .05) * 2000).astype(np.int16)
    p = appel(MODELES_VOIX, {"contents": [{"parts": [{"text": "Lis en français, comme un narrateur d'histoire à suspense : " + texte}]}],
        "generationConfig": {"responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": os.environ.get("VOIX", "Charon")}}}}})
    d = p[0]["inlineData"]; brut = base64.b64decode(d["data"])
    if brut[:4] == b"RIFF":
        with wave.open(io.BytesIO(brut)) as w: brut = w.readframes(w.getnframes())
    son = np.frombuffer(brut, dtype="<i2")
    if len(son) < R // 2: sys.exit("Voix vide pour : " + texte)
    time.sleep(22)  # respecte les quotas gratuits
    return son

def rendre(h, etiquette, vote):
    pistes, scenes = [], []
    liste = h["scenes"] + ([{"plan": "vote", "texte": ""}] if vote else [])
    for s in liste:
        if s["plan"] == "vote":
            v = voix(h["question"] + " Réponds oui ou non en commentaire.")
        else: v = voix(s["texte"])
        a = len(v) / R; d = a + (3.0 if s["plan"] == "vote" else .55)
        scenes.append({"plan": s["plan"], "texte": s["texte"], "audio": a, "duree": d}); pistes.append(v)
    total = sum(s["duree"] for s in scenes)
    if total < 62: scenes[-1]["duree"] += 62 - total; total = 62
    mix = np.zeros(int(total * R) + R); t = np.arange(len(mix)) / R
    mix += 500 * np.sin(2 * np.pi * 55 * t) + 350 * np.sin(2 * np.pi * 58.3 * t)
    debut = 0
    for s, v in zip(scenes, pistes):
        i = int((debut + .15) * R); mix[i:i + len(v)] += v[:len(mix) - i]
        if s["plan"] == "toc":
            for k in range(3):
                x = np.arange(R // 4) / R; j = int((debut + k * s["audio"] / 3) * R)
                mix[j:j + len(x)] += 16000 * np.exp(-x * 22) * np.sin(2 * np.pi * 110 * x)
        debut += s["duree"]
    with wave.open("son.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes(np.clip(mix, -32767, 32767).astype(np.int16).tobytes())
    data = dict(h, scenes=scenes, etiquette=etiquette)
    open("histoire.js", "w", encoding="utf-8").write("const STORY=" + json.dumps(data, ensure_ascii=False) + ";")
    os.makedirs("sortie", exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--allow-file-access-from-files"])
        pg = b.new_page(viewport={"width": 720, "height": 1280}); erreurs = []
        pg.on("pageerror", lambda e: erreurs.append(str(e)))
        pg.goto("file://" + os.path.abspath("moteur.html")); pg.evaluate("document.fonts.load('900 40px Poppins').then(()=>1)")
        if erreurs: sys.exit("Erreur du moteur : " + str(erreurs))
        ff = subprocess.Popen("ffmpeg -y -loglevel error -f image2pipe -framerate 30 -i - -i son.wav -vf scale=1080:1920 -c:v libx264 -preset veryfast -crf 22 -pix_fmt yuv420p -c:a aac -shortest sortie/tmp.mp4".split(), stdin=subprocess.PIPE)
        for n in range(int(pg.evaluate("TOTAL") * 30)):
            ff.stdin.write(base64.b64decode(pg.evaluate("t=>frame(t)", n / 30)))
        ff.stdin.close()
        if ff.wait(): sys.exit("ffmpeg a échoué")
    os.replace("sortie/tmp.mp4", "sortie/video.mp4")
    open("sortie/legende.txt", "w", encoding="utf-8").write(f"{h['titre']} ({etiquette})\n{h['question'] if vote else ''}\n#histoire #suspense #animation\nActive l'étiquette « contenu généré par IA ».\n")
    return total

def main():
    etat = json.load(open("etat.json")) if os.path.exists("etat.json") else {"position": 0, "resume": "", "question": ""}
    pos = etat["position"] % 6  # 0,1,2 : histoires seules ; 3,4,5 : trilogie
    ep = pos - 2
    if pos < 3:
        mission, etiquette, vote = "histoire complète en une vidéo, avec une chute surprenante.", "Histoire complète", False
    elif ep == 1:
        mission, etiquette, vote = "épisode 1 sur 3 d'une nouvelle histoire, qui s'arrête en plein suspense avant la question.", "Épisode 1/3", True
    else:
        oui, non = os.environ.get("OUI", "").strip(), os.environ.get("NON", "").strip()
        if not (oui.isdigit() and non.isdigit()):
            print("En attente des votes : relance à la main en indiquant les nombres de OUI et de NON."); return
        if int(oui) == int(non):
            print("Égalité : attends une voix de plus, puis relance."); return
        choix = "OUI" if int(oui) > int(non) else "NON"
        mission = (f"épisode {ep} sur 3. Histoire jusqu'ici : {etat['resume']} Question posée : {etat['question']} "
                   f"Le public a répondu {choix}. Commence par un récapitulatif d'une phrase et respecte ce choix. "
                   + ("Termine en plein suspense avant la question." if ep == 2 else "Termine l'histoire."))
        etiquette, vote = f"Épisode {ep}/3", ep < 3
    if TEST:
        h = {"titre": "Test", "regle": "N'ouvre pas après 22 h", "heure": "22:03", "expediteur": "Maman", "message": "J'arrive dans cinq minutes.",
             "question": "Faut-il ouvrir la porte ?", "resume": "Test.",
             "scenes": [{"plan": k, "texte": "Ceci est un essai de la chaîne de montage complète."} for k in PLANS]}
    else:
        if not KEY: sys.exit("Clé GEMINI_API_KEY absente.")
        h = ecrire(mission)
    duree = rendre(h, etiquette, vote)
    if not TEST:
        json.dump({"position": etat["position"] + 1, "resume": h["resume"], "question": h["question"]}, open("etat.json", "w"), ensure_ascii=False)
    print(f"Vidéo prête : {duree:.0f} s")

main()
