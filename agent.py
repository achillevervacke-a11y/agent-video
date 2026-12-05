"""Agent vidéo : histoire (Gemini) -> voix (Gemini TTS) -> animation 3D -> MP4."""
import base64, io, json, os, random, subprocess, sys, time, wave, urllib.request, urllib.error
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
         "dehors": "dehors, la créature debout devant la maison",
         "tel": "gros plan sur le téléphone qui affiche le message",
         "porte2": "la porte en lumière rouge, moment menaçant"}
R = 24000
DEBIT = 2.9  # mots par seconde visés
HEROS = ["Tom", "Lina", "Noé", "Sacha", "Inès", "Malo", "Jade", "Yanis"]
MENACES = ["elle imite la voix d'un proche", "elle connaît un secret que personne ne devrait savoir", "elle prétend être un voisin blessé",
           "elle répète tout avec une minute d'avance", "elle livre un colis que personne n'a commandé", "elle affirme que le héros est déjà dehors"]
REGLES = ["ne jamais répondre", "ne pas regarder par la fenêtre", "ne pas dire son prénom", "garder une lumière allumée",
          "ne pas compter les coups à la porte", "ne croire aucun message", "ne rien accepter de l'extérieur"]
CREATURES = ["une grande silhouette à tête de haut-parleur", "une très haute silhouette maigre à tête de lanterne", "une silhouette massive faite de cartons empilés"]

def decor():
    c = random.choice
    return {"pull": c(["#e0a030", "#3f8fd0", "#c8465a", "#52a870", "#8a62c0"]), "cheveux": c(["#3b2417", "#16131a", "#b9762f", "#7a3a22"]),
            "porte": c(["#7b3f2a", "#2f5f6b", "#4d3b73", "#3f6a42"]), "mur": c(["#8d9c9a", "#a89a80", "#8e8aa8", "#9a8087"]),
            "facade": c(["#8a6f6a", "#66798a", "#7d8566", "#8a7a92"]), "creature": random.randrange(3)}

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
    if not 175 <= mots <= 260: raise ValueError(f"{mots} mots, il en faut 200 à 230")

def ecrire(mission, historique, d, nouveau):
    consignes = open("consignes.txt", encoding="utf-8").read()
    idee = (f"Héros : {random.choice(HEROS)}. Menace : {random.choice(MENACES)}. Règle : {random.choice(REGLES)}." if nouveau
            else "Garde le même héros, la même menace et la même règle.")
    deja = "\n".join("- " + x for x in historique[-12:]) or "- aucune"
    prompt = f"""Tu écris une courte vidéo TikTok en français, récit à la première personne, suspense, sans gore.
Univers : un enfant seul chez lui la nuit. Histoire et personnages originaux.
Consignes du créateur :
{consignes}
Mission : {mission}
{idee}
La créature est {CREATURES[d["creature"]]}.
Histoires déjà publiées, à ne pas répéter (ni titre, ni accroche, ni chute) :
{deja}
Plans disponibles (n'en invente aucun, et ne raconte que ce que ces plans peuvent montrer) :
{json.dumps(PLANS, ensure_ascii=False, indent=1)}
Varie l'ordre des plans ; la première scène n'est pas toujours la même.
Réponds en JSON : {{"titre":"","regle":"moins de 40 caractères","heure":"22:03","expediteur":"","message":"6 mots maximum",
"scenes":[{{"plan":"","texte":""}}],"question":"question OUI/NON de moins de 45 caractères","resume":"résumé en 3 phrases de toute l'histoire jusqu'ici, avec le nom du héros"}}
12 à 15 scènes, 200 à 230 mots au total. Compte les mots avant de répondre."""
    for _ in range(5):
        p = appel(MODELES_TEXTE, {"contents": [{"parts": [{"text": prompt}]}],
                                  "generationConfig": {"responseMimeType": "application/json", "temperature": 1.2}})
        try:
            h = json.loads("".join(x.get("text", "") for x in p)); verifier(h); return h
        except Exception as e:
            print("Histoire refusée :", e); prompt += f"\nCorrige : {e}"
    sys.exit("Impossible d'obtenir une histoire valide.")

def voix(textes):
    """Un seul appel pour toute la narration (ménage le quota gratuit)."""
    if TEST:
        pause = np.zeros(int(R * .8), dtype=np.int16)
        return np.concatenate([x for t in textes for x in ((np.sin(np.arange(int(R * len(t.split()) * .55)) * .05) * 2000).astype(np.int16), pause)])
    p = appel(MODELES_VOIX, {"contents": [{"parts": [{"text":
            "Lis ce récit en français avec un débit rapide et dynamique, comme un narrateur TikTok, avec de très courtes pauses :\n\n" + "\n\n".join(textes)}]}],
        "generationConfig": {"responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": os.environ.get("VOIX") or "Puck"}}}}})
    brut = b"".join(base64.b64decode(x["inlineData"]["data"]) for x in p if "inlineData" in x)
    if brut[:4] == b"RIFF":
        with wave.open(io.BytesIO(brut)) as w: brut = w.readframes(w.getnframes())
    son = np.frombuffer(brut, dtype="<i2")
    if len(son) < R * 20: sys.exit("Voix trop courte ou vide.")
    return son

def silences(son):
    pas = R // 100
    niveau = np.array([np.abs(son[i:i + pas].astype(float)).mean() for i in range(0, len(son) - pas, pas)])
    calme = niveau < max(120, np.percentile(niveau, 90) * .06)
    zones, i = [], 0
    while i < len(calme):
        j = i
        while j < len(calme) and calme[j] == calme[i]: j += 1
        if calme[i] and j - i >= 12: zones.append((i * pas, j * pas))
        i = j
    return zones

def raccourcir(son):
    """Ramène chaque pause à 0,22 s au maximum."""
    morceaux, fin, garde = [], 0, int(R * .11)
    for a, b in silences(son):
        if b - a > 2 * garde: morceaux.append(son[fin:a + garde]); fin = b - garde
    return np.concatenate(morceaux + [son[fin:]])

def accelerer(son, mots):
    facteur = min(1.5, max(1.0, (len(son) / R) / (mots / DEBIT)))
    if facteur < 1.02: return son
    r = subprocess.run(f"ffmpeg -loglevel error -f s16le -ar {R} -ac 1 -i - -af atempo={facteur:.3f} -f s16le -".split(),
                       input=son.tobytes(), capture_output=True, check=True)
    print(f"Voix accélérée x{facteur:.2f}")
    return np.frombuffer(r.stdout, dtype="<i2")

def decouper(son, textes):
    """Coupe la narration par scène, sur la pause la plus proche de la position attendue."""
    poids = np.cumsum([len(t) + 12 for t in textes]); pauses = [(a + b) // 2 for a, b in silences(son)]
    coupes = [0]
    for i, c in enumerate(poids[:-1]):
        vise = int(len(son) * c / poids[-1])
        proches = [x for x in pauses if abs(x - vise) < 2 * R and x > coupes[-1] + R // 2]
        coupes.append(min(proches, key=lambda x: abs(x - vise)) if proches else max(vise, coupes[-1] + R // 2))
    coupes.append(len(son))
    return [son[a:b] for a, b in zip(coupes, coupes[1:])]

def rendre(h, etiquette, vote, d):
    liste = h["scenes"] + ([{"plan": "vote", "texte": ""}] if vote else [])
    textes = [h["question"] + " Réponds oui ou non en commentaire." if s["plan"] == "vote" else s["texte"] for s in liste]
    mots = sum(len(t.split()) for t in textes)
    son = raccourcir(accelerer(raccourcir(voix(textes)), mots))
    pistes = decouper(son, textes); scenes = []
    for s, v in zip(liste, pistes):
        a = len(v) / R
        scenes.append({"plan": s["plan"], "texte": s["texte"], "audio": a, "duree": a + (3.0 if s["plan"] == "vote" else 0)})
    total = sum(s["duree"] for s in scenes)
    if total < 61: scenes[-1]["duree"] += 61 - total; total = 61
    mix = np.zeros(int(total * R) + R); t = np.arange(len(mix)) / R
    mix += 500 * np.sin(2 * np.pi * 55 * t) + 350 * np.sin(2 * np.pi * 58.3 * t)
    debut = 0
    for s, v in zip(scenes, pistes):
        i = int(debut * R); n = min(len(v), len(mix) - i); mix[i:i + n] += v[:n]
        if s["plan"] == "toc":
            for k in range(3):
                x = np.arange(R // 4) / R; j = int((debut + k * s["audio"] / 3) * R)
                mix[j:j + len(x)] += 16000 * np.exp(-x * 22) * np.sin(2 * np.pi * 110 * x)
        debut += s["duree"]
    with wave.open("son.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes(np.clip(mix, -32767, 32767).astype(np.int16).tobytes())
    data = dict(h, scenes=scenes, etiquette=etiquette, decor=d)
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
    historique = etat.get("historique") or ([etat["resume"]] if etat.get("resume") else [])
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
    nouveau = pos < 4
    d = decor() if nouveau or not etat.get("decor") else etat["decor"]
    if TEST:
        h = {"titre": "Test", "regle": "N'ouvre pas après 22 h", "heure": "22:03", "expediteur": "Maman", "message": "J'arrive dans cinq minutes.",
             "question": "Faut-il ouvrir la porte ?", "resume": "Test.",
             "scenes": [{"plan": k, "texte": "Ceci est un essai de la chaîne de montage complète."} for k in PLANS]}
    else:
        if not KEY: sys.exit("Clé GEMINI_API_KEY absente.")
        h = ecrire(mission, historique, d, nouveau)
    duree = rendre(h, etiquette, vote, d)
    if not TEST:
        json.dump({"position": etat["position"] + 1, "resume": h["resume"], "question": h["question"], "decor": d,
                   "historique": (historique + [h["titre"] + " : " + h["resume"]])[-20:]}, open("etat.json", "w"), ensure_ascii=False)
    print(f"Vidéo prête : {duree:.0f} s")

main()
