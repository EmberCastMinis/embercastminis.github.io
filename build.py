#!/usr/bin/env python3
"""Génère le site vitrine EmbercastMinis à partir de data/figurines.json.

Usage :  python build.py
Produit : index.html, figurines/<slug>/index.html, panier/index.html, mentions-legales.html,
          qr/<slug>.png, qr/planche.html, sitemap.xml, .nojekyll
Dépendance : pip install qrcode[pil]
"""
import json, hashlib, shutil
from urllib.parse import quote
from html import escape as e
from pathlib import Path

ROOT = Path(__file__).parent
DATA = json.loads((ROOT / "data/figurines.json").read_text(encoding="utf-8"))
S, G, T, FIGS = DATA["site"], DATA["gammes"], DATA["tailles"], DATA["figurines"]
LIV = DATA.get("livraison", {})
PACKS = DATA.get("packs", {})  # packs vendus en lot : {nom: {prix, nb}}
BASE = S["url_base"].rstrip("/")
ORDRE_TAILLES = list(T)
FORMES = {"rond": "rond", "carre": "carré", "rect": "rectangulaire"}

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
         '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@600;700'
         '&family=Nunito+Sans:wght@400;700;800&display=swap" rel="stylesheet">')

LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 2l12 7v14l-12 7L4 23V9z" '
        'fill="none" stroke="currentColor" stroke-width="2"/><path d="M16 8c3 4 6 6 6 11a6 6 0 0 1-12 0'
        'c0-3 2-4 3-6 1 2 2 3 3 3 0-3-1-5 0-8z" fill="#ff5a36"/></svg>')


def hue(slug):
    return int(hashlib.md5(slug.encode()).hexdigest()[:4], 16) % 360


def prix(f):
    return f.get("prix") or G[f["gamme"]]["prix"]


def lot(f):
    """Le pack vendu en lot auquel appartient la figurine, ou None."""
    return PACKS.get(f.get("pack", ""))


def prix_txt(f):
    return f"{prix(f)} €"


def pslug(nom):
    import re, unicodedata
    s = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def eur(x):
    return ("%.2f" % x).replace(".", ",") + " €"


def offerte_txt():
    """Phrase sur la livraison offerte, vide si aucun seuil."""
    o = LIV.get("offerte_des")
    return f"Livraison offerte en point relais dès {o} € d'achat." if o else ""


def livraison_des():
    """Lowest paid shipping price, for the 'livraison dès' line."""
    px = [g[1] for o in LIV.get("options", []) for g in o["grille"][:1] if g[1] > 0]
    return eur(min(px)) if px else ""


def sur_mesure(f):
    return f.get("catalogue") == "sur-mesure"


def gl(f):
    """Libellé de gamme affiché : réalisation sur-mesure, starter pack ou gamme du catalogue."""
    if sur_mesure(f):
        return "Réalisation sur-mesure"
    if f.get("pack", "").startswith("Starter pack"):
        return "Starter pack"
    return G[f["gamme"]]["label"]


def socle(f):
    return f"{T[f['taille']]['socle']} {FORMES.get(f.get('forme_socle', 'rond'), '')}".strip()


def media(f, rel, large=False):
    """Vidéo 3D > YouTube > photo > visuel de remplacement."""
    if large and f.get("video"):
        poster = f' poster="{rel}{e(f["image"])}"' if f.get("image") else ""
        return (f'<video src="{rel}{e(f["video"])}"{poster} autoplay muted loop playsinline controls '
                f'aria-label="Vidéo 3D de {e(f["nom"])}"></video>')
    if large and f.get("youtube"):
        return (f'<iframe src="https://www.youtube-nocookie.com/embed/{e(f["youtube"])}?rel=0" '
                f'title="Vidéo 3D de {e(f["nom"])}" allow="autoplay; encrypted-media; picture-in-picture" '
                'allowfullscreen loading="lazy"></iframe>')
    if f.get("image"):
        return f'<img src="{rel}{e(f["image"])}" alt="{e(f["nom"])}" loading="lazy">'
    return f'<span class="ph" aria-hidden="true">{e(f["nom"][0])}</span>'


def card(f, rel):
    tag = '<span class="tag">Nouveau</span>' if f.get("nouveau") else ""
    return f'''<a class="card" href="{rel}figurines/{e(f["slug"])}/index.html"
  data-gamme="{e(f["gamme"])}" data-taille="{e(f["taille"])}" data-pack="{e(f.get("pack", ""))}"
  data-q="{e((f["nom"] + " " + f.get("pack", "") + " " + f.get("description", "")).lower())}">
  <div class="thumb" style="--h:{hue(f["slug"])}">{media(f, rel)}{tag}</div>
  <div class="body"><h3>{e(f["nom"])}</h3>
  <span class="meta">{e(gl(f))} · taille {e(T[f["taille"]]["label"].lower())} · socle {e(socle(f))}</span>
  <span class="price">{e(prix_txt(f))}</span></div></a>'''


def form_ajout(id_, rel, pack=False):
    """Choix du montage + quantité + bouton Ajouter au panier (même prix pour les deux montages)."""
    quoi = "Figurines" if pack else "Figurine"
    return f'''<form class="ajout" data-id="{e(id_)}">
<fieldset><legend>Montage</legend>
<label><input type="radio" name="opt" value="separe" checked> En 2 pièces : socle séparé, pour peindre plus facilement</label>
<label><input type="radio" name="opt" value="assemble"> Assemblée : {quoi.lower()} et socle d'une seule pièce</label>
</fieldset>
<div class="row"><label>Quantité <input name="q" type="number" min="1" max="99" value="1" inputmode="numeric"></label>
<button class="btn" type="submit">Ajouter au panier</button></div>
<p class="ajoute" hidden role="status">Ajouté au panier. <a href="{rel}panier/index.html">Voir le panier →</a></p>
</form>'''


def head(title, desc, rel, extra=""):
    return f'''<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="claude:search" content="Site vitrine d'une petite boutique de figurines en résine imprimées en 3D pour jeux de rôle et wargames. On y parcourt le catalogue, on filtre par gamme, taille et pack, et chaque figurine a sa page avec vidéo 3D. Thème sombre de forge, prune et braise.">
<meta name="description" content="{e(desc)}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<link rel="icon" href="{rel}assets/favicon.png">
{FONTS}<link rel="stylesheet" href="{rel}assets/style.css">{extra}
<script src="{rel}assets/panier.js" defer></script>
<style>.nav-panier{{font-weight:800;color:var(--ember2)!important;white-space:nowrap}}
.ajout{{margin-top:22px;display:grid;gap:14px}}
.ajout fieldset{{border:1px solid var(--line);border-radius:14px;padding:12px 16px;margin:0;display:grid;gap:8px}}
.ajout legend{{font-weight:800;padding:0 6px}}
.ajout fieldset label{{display:flex;gap:10px;align-items:center;min-height:40px;cursor:pointer}}
.ajout input[type=radio]{{width:20px;height:20px;accent-color:#c81e14}}
.ajout .row{{display:flex;gap:12px;flex-wrap:wrap;align-items:center}}
.ajout .row label{{display:flex;gap:10px;align-items:center;font-weight:700}}
.ajout input[type=number]{{width:76px;min-height:46px;font:inherit;font-size:16px;text-align:center;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:10px}}
.ajoute{{margin:0;font-weight:700;color:var(--ember2)}}</style>
</head><body>
<header class="top"><div class="wrap">
<a class="logo" href="{rel}index.html"><img src="{rel}assets/logo.png" alt="{e(S["nom"])}" width="164" height="40"></a>
<nav aria-label="Principale"><a href="{rel}index.html#catalogue">Catalogue</a><a href="{rel}index.html#packs">Packs</a>
<a href="{rel}index.html#tarifs">Tarifs</a><a href="{rel}index.html#sur-mesure">Sur-mesure</a><a href="{rel}index.html#realisations">Réalisations</a>
<a href="{rel}index.html#livraison">Livraison</a><a href="{rel}index.html#acheter">Où acheter</a><a href="{rel}index.html#contact">Contact</a>
<a class="nav-panier" href="{rel}panier/index.html">Panier<span data-nb-panier></span></a></nav>
</div></header>'''


def foot(rel):
    return f'''<footer class="foot"><div class="wrap">
<div><h3>{e(S["nom"])}</h3><p>{e(S["slogan_court"])}. Conçues et imprimées en Aveyron.</p></div>
<div><h3>Contact</h3><p><a href="mailto:{e(S["email"])}">{e(S["email"])}</a></p></div>
<div><h3>Infos</h3><p><a href="{rel}mentions-legales.html">Mentions légales</a><br>TVA non applicable, art. 293 B du CGI.</p></div>
<small>© {e(S["nom"])} — figurines vendues brutes, non peintes.</small>
</div></footer>'''


HERO_SVG = '''<div class="hero-art" role="img" aria-label="Emblème EmbercastMinis : un dé à vingt faces dans les flammes">
<img src="assets/embleme-grand.webp" alt="" width="720" height="742">
<div class="sparks" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div></div>'''


def build_index():
    CAT = [f for f in FIGS if not sur_mesure(f)]
    SM = [f for f in FIGS if sur_mesure(f)]
    packs = {}
    for f in CAT:
        if f.get("pack"):
            packs.setdefault(f["pack"], []).append(f)
    opt_g = "".join(f'<option value="{k}">{e(v["label"])} — {v["prix"]} €</option>' for k, v in G.items())
    tailles_utilisees = [t for t in ORDRE_TAILLES if any(f["taille"] == t for f in CAT)]
    opt_t = "".join(f'<option value="{t}">{e(T[t]["label"])}</option>' for t in tailles_utilisees)
    chips = "".join(f'<button type="button" class="chip" data-pack="{e(p)}">{e(p)}</button>' for p in sorted(packs))
    cards = "".join(card(f, "") for f in CAT)
    sm_cards = "".join(card(f, "") for f in SM)
    pack_tiles = "".join(f'''<a class="pack" href="packs/{pslug(p)}/index.html" style="--h:{hue(p)}">
<strong>{e(p)}</strong><span>{(f'{PACKS[p]["nb"]} figurines · {PACKS[p]["prix"]} € le pack') if p in PACKS else (f'{len(fs)} figurine' + ('s' if len(fs) > 1 else '') + f' · dès {min(prix(x) for x in fs)} €')}</span>
<span class="names">{e(", ".join([x["nom"] for x in fs] + PACKS.get(p, {}).get("a_venir", [])))}</span><span class="go">Voir le contenu du pack →</span></a>''' for p, fs in sorted(packs.items()))
    tarifs = "".join(f'''<div class="tarif"><span class="p">{v["prix"]} €</span><h3>{e(v["label"])}</h3><p>{e(v["desc"])}</p></div>''' for v in G.values())
    bp = S.get("boutique_partenaire", {})
    lieux = []
    if bp.get("nom"):
        lien = f'<a href="{e(bp["lien"])}">Voir la boutique</a>' if bp.get("lien") else ""
        lieux.append(f'<div class="lieu"><h3>En boutique</h3><p><strong>{e(bp["nom"])}</strong>, {e(bp.get("ville", ""))}. Figurines prêtes à peindre, socle monobloc.</p>{lien}</div>')
    else:
        lieux.append('<div class="lieu"><h3>En boutique</h3><p>Une boutique partenaire en Aveyron propose les figurines au même prix, socle monobloc prêt à peindre.</p></div>')
    if S.get("etsy"):
        lieux.append(f'<div class="lieu"><h3>Sur Etsy</h3><p>Tout le catalogue, livré chez vous, socle séparé ou monobloc au choix.</p><a class="btn" href="{e(S["etsy"])}">Ouvrir la boutique Etsy</a></div>')
    lieux.append('<div class="lieu"><h3>Sur ce site</h3><p>Ajoutez figurines et packs au panier, choisissez la livraison, puis envoyez la commande en un e-mail. Vous recevez la facture et le lien de paiement en retour.</p><a class="btn" href="panier/index.html">Voir le panier</a></div>')

    html = head(f'{S["nom"]} — {S["slogan_court"]}',
                "Figurines originales en résine pour D&D et jeux de plateau : socles aux tailles standard, poses dynamiques, packs à thème et sur-mesure.", "")
    html += f'''
<style>
.hero{{background:radial-gradient(ellipse at 75% 60%,var(--glow),transparent 60%),var(--bg);padding:clamp(40px,6vw,80px) 0}}
.hero .wrap{{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);gap:clamp(20px,4vw,56px);align-items:center}}
.hero p.lead{{font-size:19px;color:var(--soft);max-width:34em}}
.hero .cta{{display:flex;gap:12px;flex-wrap:wrap;margin-top:26px}}
.hero-art{{position:relative;display:grid;place-items:center}}.hero-art img{{width:min(100%,460px);height:auto;filter:drop-shadow(0 0 40px rgba(220,40,20,.45))}}
.sparks{{position:absolute;inset:0;pointer-events:none}}.sparks i{{position:absolute;bottom:18%;width:5px;height:5px;border-radius:50%;background:#ff7a4a;box-shadow:0 0 8px #ff4a20;animation:rise 4.5s ease-in infinite}}
.sparks i:nth-child(1){{left:22%}}.sparks i:nth-child(2){{left:35%;animation-delay:-1s}}.sparks i:nth-child(3){{left:48%;animation-delay:-2.2s}}.sparks i:nth-child(4){{left:60%;animation-delay:-.6s}}.sparks i:nth-child(5){{left:72%;animation-delay:-3s}}.sparks i:nth-child(6){{left:30%;animation-delay:-3.6s}}.sparks i:nth-child(7){{left:55%;animation-delay:-1.7s}}.sparks i:nth-child(8){{left:78%;animation-delay:-2.6s}}

@keyframes rise{{from{{transform:translateY(0);opacity:1}}to{{transform:translateY(-260px);opacity:0}}}}
@media(max-width:760px){{.hero .wrap{{grid-template-columns:1fr}}.hero-art img{{width:min(70%,320px)}}}}
.atouts{{background:linear-gradient(100deg,#5e0a06,#b3170e 45%,#e2381f 80%,#ff6a3a);color:#fff;padding:30px 0}}
.atouts .wrap{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));gap:18px 30px}}
.atouts strong{{display:block;font-size:17px}}.atouts span{{font-size:15px}}
</style>
<main>
<section class="hero"><div class="wrap">
<div><h1>Des figurines qui ont du mouvement, à poser sur la battle map.</h1>
<p class="lead">Créatures et héros originaux imprimés en résine, en Aveyron. Socles aux tailles de jeu standard, décor jusqu'au bord, et une vidéo 3D pour chaque modèle.</p>
<div class="cta"><a class="btn" href="#catalogue">Voir le catalogue</a><a class="btn ghost" href="#sur-mesure">Demander un sur-mesure</a></div></div>
{HERO_SVG}
</div></section>

<div class="atouts"><div class="wrap">
<div><strong>Socles aux tailles de jeu</strong><span>25, 50, 75 ou 100 mm selon la catégorie de taille, proportions respectées entre créatures.</span></div>
<div><strong>Socle séparé ou monobloc</strong><span>Séparé pour peindre plus facilement, ou d'une pièce, prêt à jouer.</span></div>
<div><strong>Poses dynamiques</strong><span>Des figurines en action, qui prennent appui sur le décor quitte à déborder du socle.</span></div>
<div><strong>Une vidéo 3D par figurine</strong><span>Scannez le QR code du catalogue ou du stand pour la voir sous tous les angles.</span></div>
</div></div>

<style>
.filters{{display:flex;flex-wrap:wrap;gap:12px;margin:8px 0 14px}}
.filters input,.filters select{{min-height:46px;font:inherit;font-size:16px;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:12px;padding:0 14px}}
.filters input{{flex:1 1 220px}}
.chips{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:26px}}
.chip{{min-height:40px;padding:0 16px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--ink);font:inherit;font-weight:700;font-size:15px;cursor:pointer}}
.chip[aria-pressed=true]{{background:var(--ink);color:var(--bg);border-color:var(--ink)}}
.count{{color:var(--soft);font-size:15px;margin:0 0 18px}}
.empty{{display:none;padding:40px;text-align:center;color:var(--soft)}}
.sample{{font-size:13px;color:var(--soft);margin-top:18px}}
</style>
<section id="catalogue"><div class="wrap">
<h2>Catalogue</h2>
<div class="filters">
<input id="q" type="search" placeholder="Rechercher : gnome, nain, troll…" aria-label="Rechercher une figurine">
<select id="fg" aria-label="Gamme"><option value="">Toutes les gammes</option>{opt_g}</select>
<select id="ft" aria-label="Taille"><option value="">Toutes les tailles</option>{opt_t}</select>
</div>
<div class="chips" id="chips"><button type="button" class="chip" data-pack="" aria-pressed="true">Tous les packs</button>{chips}</div>
<p class="count" id="count"></p>
<div class="grid" id="grid">{cards}</div>
<p class="empty" id="empty">Aucune figurine ne correspond. <a href="#sur-mesure">Et en sur-mesure ?</a></p>
</div></section>

<style>
#packs{{background:var(--bg2)}}
.packs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:20px}}
.pack{{text-decoration:none;font:inherit;color:var(--ink);cursor:pointer;border:0;border-radius:18px;padding:26px;min-height:170px;display:flex;flex-direction:column;gap:6px;
background:radial-gradient(circle at 90% 10%,hsl(var(--h) 70% 50% / .35),transparent 55%),var(--card)}}
.pack strong{{font-family:Cinzel,serif;font-size:22px}}.pack span{{color:var(--soft);font-size:15px}}
.pack .go{{color:var(--ember2);font-weight:800;margin-top:auto}}
.pack:hover{{box-shadow:0 10px 30px var(--glow)}}
</style>
<section id="packs"><div class="wrap">
<h2>Packs à thème</h2><p class="meta" style="margin-bottom:24px">Une scène complète pour votre prochaine partie : héros, monstres et décor qui vont ensemble.</p>
<div class="packs">{pack_tiles}</div>
</div></section>

<style>
.tarifs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:20px;margin-top:10px}}
.tarif{{border-top:4px solid var(--ember);background:var(--card);border-radius:0 0 16px 16px;padding:22px}}
.tarif .p{{font-family:Cinzel,serif;font-size:46px;font-weight:700;color:var(--ember2);line-height:1}}
.tarif h3{{margin:12px 0 4px}}.tarif p{{margin:0;color:var(--soft);font-size:15px}}
</style>
<section id="tarifs"><div class="wrap">
<h2>Tarifs</h2>
<div class="tarifs">{tarifs}</div>
<p class="meta" style="margin-top:20px">Frais de port en plus, dès {livraison_des()} : <a href="#livraison">voir les tarifs d'envoi</a>. {offerte_txt()} Prix TTC par figurine, socle compris, vendue brute (non peinte). TVA non applicable, art. 293 B du CGI. Starter packs : 25 € les 5 figurines, ou 8 € la figurine à l’unité. Sur-mesure sur devis.</p>
</div></section>

<style>
#sur-mesure{{background:#1a1322;color:#f1e8dc}}
#sur-mesure .wrap{{display:grid;grid-template-columns:minmax(0,.8fr) minmax(0,1.2fr);gap:40px}}
#sur-mesure p{{color:#cfc2d4}}
.steps{{display:grid;gap:14px}}
.step{{display:grid;grid-template-columns:44px 1fr;gap:16px;align-items:start;background:#2b2037;border-radius:16px;padding:18px}}
.step i{{width:44px;height:44px;border-radius:50%;background:#c81e14;display:grid;place-items:center;font-style:normal;font-weight:800;color:#fff}}
.step strong{{display:block;color:#fff}}.step span{{color:#cfc2d4;font-size:15px}}
@media(max-width:760px){{#sur-mesure .wrap{{grid-template-columns:1fr}}}}
</style>
<section id="sur-mesure"><div class="wrap">
<div><h2>Votre personnage, en résine</h2><p>Le héros de votre campagne, le boss final de votre MJ, un monstre maison : je le conçois et l'imprime à la bonne taille de jeu.</p>
<a class="btn" href="#contact">Décrire mon idée</a></div>
<div class="steps">
<div class="step"><i>1</i><div><strong>Vous décrivez le personnage</strong><span>Race, classe, équipement, pose, taille de jeu. Une image de référence aide beaucoup.</span></div></div>
<div class="step"><i>2</i><div><strong>Je vous envoie un devis</strong><span>Selon la taille et le niveau de détail.</span></div></div>
<div class="step"><i>3</i><div><strong>Vous validez le modèle 3D</strong><span>Une vidéo du modèle avant impression, pour corriger ce qui doit l'être.</span></div></div>
<div class="step"><i>4</i><div><strong>J'imprime et j'expédie</strong><span>Socle séparé ou monobloc, au choix.</span></div></div>
</div>
</div></section>

<style>
.lieux{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:20px}}
.lieu{{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:24px;display:flex;flex-direction:column;align-items:flex-start;gap:4px}}
.lieu p{{color:var(--soft);margin:0 0 12px}}
</style>
<section id="realisations" style="background:var(--bg2)"><div class="wrap">
<h2>Réalisations sur-mesure</h2><p class="meta" style="margin-bottom:24px">Des personnages créés à la demande de joueurs pour leur campagne, à 13 € pièce.</p>
<div class="grid">{sm_cards}</div>
</div></section>


<style>
#livraison .grid2{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:28px;align-items:start}}
@media(max-width:820px){{#livraison .grid2{{grid-template-columns:1fr}}}}
.opts{{display:grid;gap:12px}}
.opt{{display:grid;grid-template-columns:1fr auto;gap:4px 16px;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px 18px}}
.opt strong{{font-size:17px}}.opt .px{{font-weight:800;font-size:20px;color:var(--ember2);grid-row:span 2;align-self:center}}
.opt span.d{{color:var(--soft);font-size:14.5px}}
.opt.off{{opacity:.45}}.opt.best{{border-color:var(--ember);box-shadow:0 0 0 1px var(--ember)}}
.calc{{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:22px}}
.calc label{{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid var(--line);font-weight:700}}
.calc input{{width:84px;min-height:44px;font:inherit;font-size:16px;text-align:center;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:10px}}
.calc .poids{{color:var(--soft);font-size:14px;margin-top:12px}}
</style>
<section id="livraison"><div class="wrap">
<h2>Frais de port</h2>
<p class="meta" style="margin-bottom:24px">Indiquez ce que vous commandez : le tableau affiche le prix de chaque mode d'envoi. Les frais de port s'ajoutent au prix des figurines. <strong>{offerte_txt()}</strong></p>
<div class="grid2">
<div class="calc">
<label>Figurines socle 25 mm <input id="n25" type="number" min="0" max="50" value="1" inputmode="numeric"></label>
<label>Figurines socle 50 mm <input id="n50" type="number" min="0" max="20" value="0" inputmode="numeric"></label>
<label>Figurines socle 75 mm <input id="n75" type="number" min="0" max="10" value="0" inputmode="numeric"></label>
<p class="poids" id="poids"></p>
<p class="meta" style="font-size:14px;margin:0">Un starter pack = 5 figurines socle 25 mm.</p>
</div>
<div class="opts" id="opts"></div>
</div>
<p class="meta" style="font-size:13.5px;margin-top:18px">{e(LIV.get("note", ""))}</p>
</div></section>

<section id="acheter"><div class="wrap"><h2>Où acheter</h2><div class="lieux">{"".join(lieux)}</div></div></section>

<style>
#contact{{background:var(--bg2)}}
.mail{{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-top:18px}}
.mail code{{font-size:clamp(18px,3vw,26px);font-weight:800;font-family:inherit;color:var(--ink)}}
</style>
<section id="contact"><div class="wrap">
<h2>Contact</h2><p class="meta">Commande, pack, sur-mesure ou revente en boutique : une question, un e-mail.</p>
<div class="mail"><code id="mail">{e(S["email"])}</code>
<a class="btn" href="mailto:{e(S["email"])}">Écrire un e-mail</a>
<button class="btn ghost" type="button" id="copy">Copier l'adresse</button></div>
</div></section>
</main>
{foot("")}
<script>
{{
const q=document.getElementById('q'),fg=document.getElementById('fg'),ft=document.getElementById('ft'),
cards=[...document.querySelectorAll('#grid .card')],count=document.getElementById('count'),empty=document.getElementById('empty'),
chips=[...document.querySelectorAll('#chips .chip')];
let pack='';
function apply(){{
  const t=q.value.trim().toLowerCase();let n=0;
  for(const c of cards){{
    const ok=(!t||c.dataset.q.includes(t))&&(!fg.value||c.dataset.gamme===fg.value)&&(!ft.value||c.dataset.taille===ft.value)&&(!pack||c.dataset.pack===pack);
    c.hidden=!ok;if(ok)n++;
  }}
  count.textContent=n+' figurine'+(n>1?'s':'');empty.style.display=n?'none':'block';
  for(const b of chips)b.setAttribute('aria-pressed',b.dataset.pack===pack);
}}
function setPack(p){{pack=p;apply();}}
q.addEventListener('input',apply);fg.addEventListener('change',apply);ft.addEventListener('change',apply);
for(const b of chips)b.addEventListener('click',()=>setPack(b.dataset.pack));
document.getElementById('copy').addEventListener('click',async e=>{{
  try{{await navigator.clipboard.writeText(document.getElementById('mail').textContent);e.target.textContent='Adresse copiée';}}
  catch(_){{e.target.textContent='Copie impossible';}}
}});
apply();
const LIV={json.dumps(LIV, ensure_ascii=False)};
const nb=id=>Math.max(0,parseInt(document.getElementById(id).value)||0);
function calc(){{
  const c={{"25 mm":nb('n25'),"50 mm":nb('n50'),"75 mm":nb('n75')}};
  const tot=c["25 mm"]+c["50 mm"]+c["75 mm"];
  const g=LIV.poids_g.emballage+Object.keys(c).reduce((s,k)=>s+c[k]*LIV.poids_g[k],0);
  document.getElementById('poids').textContent=tot?('Poids estimé du colis : '+g+' g'):'';
  let best=null;
  const rows=LIV.options.map(o=>{{
    let p=null;
    const ok=tot>0&&(!o.max_figs||tot<=o.max_figs)&&(!o.tailles||Object.keys(c).every(k=>!c[k]||o.tailles.includes(k)));
    if(ok){{const b=o.grille.find(x=>g<=x[0]);if(b)p=b[1];}}
    if(p!==null&&p>0&&(best===null||p<best))best=p;
    return {{o,p}};
  }});
  const box=document.getElementById('opts');box.textContent='';
  for(const {{o,p}} of rows){{
    const d=document.createElement('div');d.className='opt'+(p===null?' off':'')+(p!==null&&p===best?' best':'');
    const s=document.createElement('strong');s.textContent=o.nom;
    const x=document.createElement('span');x.className='px';x.textContent=p===null?'—':(p===0?'Gratuit':p.toFixed(2).replace('.',',')+' €');
    const t=document.createElement('span');t.className='d';t.textContent=p===null&&tot?('Non disponible pour cette commande. '+o.detail):o.detail;
    d.append(s,x,t);box.append(d);
  }}
}}
for(const id of ['n25','n50','n75'])document.getElementById(id).addEventListener('input',calc);
calc();
}}
</script>
</body></html>'''
    (ROOT / "index.html").write_text(html, encoding="utf-8")


def build_figurine(f):
    rel = "../../"
    url = f'{BASE}/figurines/{f["slug"]}/'
    taille = T[f["taille"]]
    i = ORDRE_TAILLES.index(f["taille"])
    geant = ""
    if f.get("variante_geante") and i + 1 < len(ORDRE_TAILLES):
        tg = T[ORDRE_TAILLES[i + 1]]
        geant = f'<tr><th>Version géante</th><td>Disponible : taille {e(tg["label"].lower())}, socle {e(tg["socle"])}</td></tr>'
    commander = form_ajout("f:" + f["slug"], rel)
    if S.get("etsy"):
        commander += f'<div class="acts"><a class="btn ghost" href="{e(S["etsy"])}">Aussi sur Etsy</a></div>'
    autres = [x for x in FIGS if x.get("pack") == f.get("pack") and x["slug"] != f["slug"]] if f.get("pack") else []
    autres_html = (f'<section class="more"><div class="wrap"><h2>Du même pack : {e(f["pack"])}</h2>'
                   f'<div class="grid">{"".join(card(x, rel) for x in autres)}</div></div></section>') if autres else ""
    pack = f'<p class="pk">{e(f["pack"])}</p>' if f.get("pack") else ""
    desc = f.get("description", "")
    html = head(f'{f["nom"]} — {S["nom"]}', desc or f["nom"], rel,
                f'<link rel="canonical" href="{e(url)}">')
    html += f'''
<style>
.fig .wrap{{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:clamp(24px,4vw,56px);align-items:start;padding-top:clamp(24px,4vw,48px);padding-bottom:clamp(40px,6vw,80px)}}
.stage{{aspect-ratio:1;border-radius:22px;overflow:hidden;display:grid;place-items:center;position:relative;
background:radial-gradient(circle at 50% 72%,hsl(var(--h) 70% 45% / .55),transparent 62%),var(--bg2)}}
.stage video,.stage img,.stage iframe{{width:100%;height:100%;object-fit:cover;border:0}}
.stage .ph{{font-family:Cinzel,serif;font-size:140px;color:hsl(var(--h) 80% 70%);text-shadow:0 0 50px hsl(var(--h) 90% 50%)}}
.stage .soon{{position:absolute;bottom:16px;left:0;right:0;text-align:center;color:var(--soft);font-size:14px}}
.crumb{{font-size:14px;color:var(--soft);margin-bottom:14px}}.crumb a{{color:var(--soft)}}
.pk{{color:var(--ember2);font-weight:800;margin:0 0 6px}}
.big{{font-family:Cinzel,serif;font-size:44px;font-weight:700;color:var(--ember2);line-height:1;margin:8px 0 4px}}
.tva{{font-size:13px;color:var(--soft)}}
.spec{{width:100%;border-collapse:collapse;margin:22px 0;font-size:15.5px}}
.spec th,.spec td{{text-align:left;padding:10px 0;border-bottom:1px solid var(--line);vertical-align:top}}
.spec th{{width:40%;color:var(--soft);font-weight:700}}
.acts{{display:flex;gap:12px;flex-wrap:wrap;margin-top:22px}}
.note{{background:var(--bg2);border-radius:14px;padding:14px 16px;font-size:15px;color:var(--soft);margin-top:20px}}
.more{{background:var(--bg2)}}
@media(max-width:800px){{.fig .wrap{{grid-template-columns:1fr}}}}
</style>
<main><section class="fig" style="padding:0"><div class="wrap">
<div class="stage" style="--h:{hue(f["slug"])}">{media(f, rel, large=True)}{"" if (f.get("video") or f.get("youtube")) else '<span class="soon">Vidéo 3D bientôt disponible</span>'}</div>
<div>
<p class="crumb"><a href="{rel}index.html#{"realisations" if sur_mesure(f) else "catalogue"}">{"Réalisations sur-mesure" if sur_mesure(f) else "Catalogue"}</a> / {e(f["nom"])}</p>
{pack}<h1>{e(f["nom"])}</h1>
<p class="big">{prix(f)} €</p><p class="tva">TTC, socle compris, figurine brute non peinte. TVA non applicable, art. 293 B du CGI.</p>
<p>{e(desc)}</p>
<table class="spec">
<tr><th>Gamme</th><td>{e(gl(f))}</td></tr>
<tr><th>Taille de créature</th><td>{e(taille["label"])}</td></tr>
<tr><th>Socle</th><td>{e(socle(f))}, décoré jusqu'au bord</td></tr>
<tr><th>Montage</th><td>Socle séparé (pour peindre) ou monobloc, au choix</td></tr>
{geant}
</table>
{commander}
{(f'<p class="note">Aussi dans le <a href="{rel}packs/{pslug(f["pack"])}/index.html">{e(f["pack"])}</a> : les {lot(f)["nb"]} figurines pour {lot(f)["prix"]} € au lieu de {lot(f)["nb"] * prix(f)} €.</p>') if lot(f) else ""}
<p class="note">Frais de port dès {livraison_des()} (point relais), offerts en remise en main propre. {offerte_txt()} <a href="{rel}index.html#livraison">Calculer les frais de port</a></p>
<p class="note">Une envie de variante, d'une autre pose ou d'une arme différente ? <a href="{rel}index.html#sur-mesure">Le sur-mesure est sur devis.</a></p>
</div></div></section>
{autres_html}</main>
{foot(rel)}
</body></html>'''
    out = ROOT / "figurines" / f["slug"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")


def build_pack(p, info):
    rel = "../../"
    fs = [f for f in FIGS if f.get("pack") == p]
    attente = "".join(f'''<div class="card"><div class="thumb" style="--h:{hue(n)}"><span class="ph" aria-hidden="true">{e(n[0])}</span></div>
<div class="body"><h3>{e(n)}</h3><span class="meta">Rendu 3D en cours</span><span class="price">8 €</span></div></div>''' for n in info.get("a_venir", []))
    unit = sum(prix(f) for f in fs) + 8 * len(info.get("a_venir", []))
    sujet = f"Commande : {p}"
    html = head(f"{p} — {S['nom']}", f"{p} : {info['nb']} figurines résine pour {info['prix']} €.", rel)
    html += f'''
<style>
.ph-top{{padding:clamp(32px,5vw,64px) 0 10px}}
.ph-top .wrap{{display:flex;flex-wrap:wrap;gap:20px 40px;align-items:end;justify-content:space-between}}
.offer{{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap}}
.offer .big{{font-family:Cinzel,serif;font-size:52px;font-weight:700;color:var(--ember2);line-height:1}}
.offer s{{color:var(--soft);font-size:20px}}
.crumb{{font-size:14px;color:var(--soft);margin-bottom:10px}}.crumb a{{color:var(--soft)}}
</style>
<main><section class="ph-top"><div class="wrap">
<div><p class="crumb"><a href="{rel}index.html#packs">Packs</a> / {e(p)}</p><h1>{e(p)}</h1>
<p class="meta">{info["nb"]} figurines résine à peindre, socles 25 mm décorés jusqu'au bord, livrées en 2 pièces chacune.</p></div>
<div><div class="offer"><span class="big">{info["prix"]} €</span><s>{unit} € à l'unité</s></div>
<p class="meta" style="margin:6px 0 14px">TTC, TVA non applicable, art. 293 B du CGI. Figurines aussi vendues à l'unité (8 €). Frais de port en plus : <a href="{rel}index.html#livraison">calculer</a>.</p>
{form_ajout("p:" + pslug(p), rel, pack=True)}</div>
</div></section>
<section style="padding-top:30px"><div class="wrap"><h2 style="font-size:26px">Contenu du pack</h2>
<div class="grid">{"".join(card(f, rel) for f in fs)}{attente}</div></div></section></main>
{foot(rel)}</body></html>'''
    out = ROOT / "packs" / pslug(p)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")


def build_panier():
    """Page panier : récapitulatif, frais de port automatiques, livraison, envoi de la commande par un seul e-mail."""
    rel = "../"
    cat = {}
    for f in FIGS:
        cat["f:" + f["slug"]] = {"nom": f["nom"], "prix": prix(f), "socles": [T[f["taille"]]["socle"]],
                                 "url": f'figurines/{f["slug"]}/index.html', "img": f.get("image", "")}
    for p, info in PACKS.items():
        fs = [f for f in FIGS if f.get("pack") == p]
        socles = [T[f["taille"]]["socle"] for f in fs] + ["25 mm"] * len(info.get("a_venir", []))
        cat["p:" + pslug(p)] = {"nom": p, "prix": info["prix"], "socles": socles,
                                "url": f"packs/{pslug(p)}/index.html", "img": "", "pack": True}
    mr_brand = S.get("mondial_relay_code", "").strip()
    cfg = {"email": S["email"], "nom": S["nom"], "mr": mr_brand}
    html = head(f'Panier — {S["nom"]}', "Votre panier EmbercastMinis : figurines, montage, livraison et envoi de la commande.", rel,
                '<meta name="robots" content="noindex">')
    html += f'''
<style>
.pan .wrap{{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:clamp(20px,3vw,40px);align-items:start;padding-top:clamp(24px,4vw,48px);padding-bottom:clamp(40px,6vw,80px)}}
@media(max-width:860px){{.pan .wrap{{grid-template-columns:1fr}}}}
.bloc{{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:20px;margin-bottom:20px}}
.bloc h2{{font-size:22px;margin-bottom:14px}}
.ligne{{display:grid;grid-template-columns:64px minmax(0,1fr) auto;gap:14px;align-items:center;padding:12px 0;border-bottom:1px solid var(--line)}}
.ligne:last-child{{border-bottom:0}}
.ligne .vig{{width:64px;height:64px;border-radius:12px;overflow:hidden;background:var(--bg2);display:grid;place-items:center;font-family:Cinzel,serif;font-size:24px;color:var(--ember2)}}
.ligne .vig img{{width:100%;height:100%;object-fit:cover}}
.ligne a.nom{{font-weight:800;color:var(--ink);text-decoration:none}}.ligne a.nom:hover{{text-decoration:underline}}
.ligne .sous{{display:block;font-size:14px;color:var(--soft)}}
.ligne select{{min-height:40px;font:inherit;font-size:15px;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:0 8px;margin-top:6px;max-width:100%}}
.qte{{display:flex;align-items:center;gap:6px;margin-top:6px}}
.qte button,.suppr{{min-width:40px;min-height:40px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--ink);font:inherit;font-weight:800;cursor:pointer}}
.suppr{{padding:0 12px;font-weight:700;font-size:14px}}
.qte output{{min-width:28px;text-align:center;font-weight:800}}
.ligne .px{{font-weight:800;font-size:18px;text-align:right}}
.livs{{display:grid;gap:10px}}
.liv{{display:grid;grid-template-columns:24px minmax(0,1fr) auto;gap:4px 12px;align-items:center;border:1px solid var(--line);border-radius:14px;padding:12px 14px;cursor:pointer}}
.liv input{{width:20px;height:20px;accent-color:#c81e14}}
.liv .d{{grid-column:2/4;font-size:14px;color:var(--soft)}}
.liv .p{{font-weight:800;color:var(--ember2)}}
.liv.off{{opacity:.45;cursor:not-allowed}}
.champs{{display:grid;gap:12px}}
.champs label{{display:grid;gap:6px;font-weight:700}}
.champs input,.champs textarea{{min-height:46px;font:inherit;font-size:16px;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:10px 12px}}
.champs textarea{{min-height:90px}}
.aide{{font-size:14px;color:var(--soft);font-weight:400;margin:0}}
#Zone_Widget{{margin-top:8px}}
.recap{{position:sticky;top:20px}}
.recap dl{{display:grid;grid-template-columns:1fr auto;gap:8px 12px;margin:0 0 16px}}
.recap dt{{color:var(--soft)}}.recap dd{{margin:0;font-weight:800;text-align:right}}
.recap .tot{{font-family:Cinzel,serif;font-size:28px;color:var(--ember2)}}
.recap .btn{{width:100%;justify-content:center;margin-top:10px}}
.err{{color:var(--ember2);font-weight:700;margin:10px 0 0}}
.seuil{{margin:0 0 12px;padding:10px 12px;border-radius:12px;background:var(--bg2);font-weight:700;font-size:15px}}
.vide{{text-align:center;padding:30px 10px}}
[hidden]{{display:none!important}}
</style>
<main><section class="pan" style="padding:0"><div class="wrap">
<div>
<h1>Votre panier</h1>
<div class="bloc" id="bloc-articles"><div id="articles"></div>
<div class="vide" id="vide" hidden><p>Votre panier est vide.</p><a class="btn" href="{rel}index.html#catalogue">Voir le catalogue</a></div></div>

<div id="suite">
<div class="bloc"><h2>Livraison</h2>
<p class="aide" id="poids" style="margin-bottom:12px"></p>
<div class="livs" id="livs" role="radiogroup" aria-label="Mode de livraison"></div>
<div class="champs" id="mr" hidden style="margin-top:14px">
<div id="Zone_Widget"></div>
<label for="mr-pt">Point relais choisi
<input id="mr-pt" autocomplete="off" placeholder="Nom, adresse ou numéro du point relais"></label>
<p class="aide" id="mr-aide">Indiquez le point relais Mondial Relay le plus pratique pour vous (son nom et sa ville suffisent). Vous le trouvez sur le site de Mondial Relay, rubrique « trouver un point relais ».</p>
</div>
</div>

<div class="bloc"><h2>Vos coordonnées</h2>
<div class="champs">
<label for="c-nom">Nom et prénom<input id="c-nom" autocomplete="name"></label>
<label for="c-adr" id="l-adr">Adresse de livraison<textarea id="c-adr" autocomplete="street-address"></textarea></label>
<label for="c-cp">Code postal et ville<input id="c-cp" autocomplete="postal-code"></label>
<label for="c-tel">Téléphone (pour le transporteur)<input id="c-tel" type="tel" autocomplete="tel"></label>
<label for="c-msg">Message (facultatif)<textarea id="c-msg" placeholder="Une précision, une date de remise en main propre…"></textarea></label>
</div></div>
</div>
</div>

<aside class="bloc recap" id="recap" aria-label="Récapitulatif">
<h2>Récapitulatif</h2>
<dl><dt>Articles</dt><dd id="r-art">0,00 €</dd><dt>Livraison</dt><dd id="r-liv">—</dd><dt>Total</dt><dd class="tot" id="r-tot">0,00 €</dd></dl>
<p class="seuil" id="seuil" role="status" hidden></p>
<p class="aide">TTC, TVA non applicable, art. 293 B du CGI.</p>
<button class="btn" type="button" id="envoyer">Envoyer ma commande par e-mail</button>
<button class="btn ghost" type="button" id="copier">Copier le récapitulatif</button>
<p class="err" id="err" role="alert" hidden></p>
<p class="aide" style="margin-top:14px">Votre messagerie s'ouvre avec la commande déjà rédigée : il ne reste qu'à l'envoyer. Si rien ne s'ouvre, copiez le récapitulatif et envoyez-le à <a href="mailto:{e(S["email"])}">{e(S["email"])}</a>. Vous recevez en retour la facture avec le lien de paiement. La commande part à réception du paiement.</p>
<button class="btn ghost" type="button" id="vider" style="margin-top:6px">Vider le panier</button>
</aside>
</div></section></main>
{foot(rel)}
<script>
document.addEventListener('DOMContentLoaded',()=>{{
const CAT={json.dumps(cat, ensure_ascii=False)};
const LIV={json.dumps(LIV, ensure_ascii=False)};
const CFG={json.dumps(cfg, ensure_ascii=False)};
const REL='{rel}';
const MONT={{separe:'en 2 pièces (socle séparé)',assemble:'assemblée (monobloc)'}};
const $=id=>document.getElementById(id);
const eur=x=>x.toFixed(2).replace('.',',')+' €';
let livChoix=null;
function articles(){{return ECMPanier.lire().filter(i=>CAT[i.id]);}}
function poids(p){{return LIV.poids_g.emballage+p.reduce((s,i)=>s+i.q*CAT[i.id].socles.reduce((t,k)=>t+(LIV.poids_g[k]??LIV.poids_g['75 mm']),0),0);}}
function nbFigs(p){{return p.reduce((s,i)=>s+i.q*CAT[i.id].socles.length,0);}}
function totalArt(p){{return p.reduce((s,i)=>s+CAT[i.id].prix*i.q,0);}}
function offerte(p,o){{return !!(LIV.offerte_des&&totalArt(p)>=LIV.offerte_des&&LIV.offerte_sur&&o.nom.includes(LIV.offerte_sur));}}
function optionsLiv(p){{
  const g=poids(p);
  return LIV.options.map((o,k)=>{{const b=o.grille.find(x=>g<=x[0]);let px=p.length&&b?b[1]:null;const off=px!==null&&px>0&&offerte(p,o);if(off)px=0;return {{k,o,p:px,off}};}});
}}
function estMR(o){{return /mondial/i.test(o.nom);}}
function estDomicile(o){{return /domicile/i.test(o.nom);}}
function rendre(){{
  const p=articles();
  const box=$('articles');box.textContent='';
  $('vide').hidden=p.length>0;$('suite').hidden=!p.length;$('recap').hidden=!p.length;
  for(const it of p){{
    const c=CAT[it.id];
    const l=document.createElement('div');l.className='ligne';
    const v=document.createElement('div');v.className='vig';
    if(c.img){{const im=document.createElement('img');im.src=REL+c.img;im.alt='';v.append(im);}}else v.textContent=c.nom[0];
    const mid=document.createElement('div');
    const a=document.createElement('a');a.className='nom';a.href=REL+c.url;a.textContent=c.nom;
    const s=document.createElement('span');s.className='sous';s.textContent=eur(c.prix)+(c.pack?' le pack de '+c.socles.length:' la figurine');
    const sel=document.createElement('select');sel.setAttribute('aria-label','Montage de '+c.nom);
    for(const [k,t] of Object.entries(MONT)){{const o=document.createElement('option');o.value=k;o.textContent=k==='separe'?'En 2 pièces':'Assemblée';o.selected=it.o===k;sel.append(o);}}
    sel.addEventListener('change',()=>{{const all=ECMPanier.lire();const x=all.find(i=>i.id===it.id&&i.o===it.o);const y=all.find(i=>i.id===it.id&&i.o===sel.value);
      if(x){{if(y&&y!==x){{y.q=Math.min(99,y.q+x.q);all.splice(all.indexOf(x),1);}}else x.o=sel.value;}}ECMPanier.ecrire(all);rendre();}});
    const q=document.createElement('div');q.className='qte';
    const moins=document.createElement('button');moins.type='button';moins.textContent='−';moins.setAttribute('aria-label','Retirer un '+c.nom);
    const n=document.createElement('output');n.textContent=it.q;
    const plus=document.createElement('button');plus.type='button';plus.textContent='+';plus.setAttribute('aria-label','Ajouter un '+c.nom);
    const sup=document.createElement('button');sup.type='button';sup.className='suppr';sup.textContent='Retirer';sup.setAttribute('aria-label','Retirer '+c.nom+' du panier');
    const chg=d=>{{const all=ECMPanier.lire();const x=all.find(i=>i.id===it.id&&i.o===it.o);if(!x)return;x.q+=d;if(x.q<=0)all.splice(all.indexOf(x),1);else x.q=Math.min(99,x.q);ECMPanier.ecrire(all);rendre();}};
    moins.addEventListener('click',()=>chg(-1));plus.addEventListener('click',()=>chg(1));sup.addEventListener('click',()=>chg(-999));
    q.append(moins,n,plus,sup);
    mid.append(a,s,sel,q);
    const px=document.createElement('div');px.className='px';px.textContent=eur(c.prix*it.q);
    l.append(v,mid,px);box.append(l);
  }}
  const opts=optionsLiv(p);
  if(livChoix===null||!opts[livChoix]||opts[livChoix].p===null){{const ok=opts.filter(x=>x.p!==null);const best=ok.filter(x=>x.off)[0]||ok.filter(x=>x.p>0).sort((a,b)=>a.p-b.p)[0]||ok[0];livChoix=best?best.k:null;}}
  const lb=$('livs');lb.textContent='';
  for(const x of opts){{
    const lab=document.createElement('label');lab.className='liv'+(x.p===null?' off':'');
    const r=document.createElement('input');r.type='radio';r.name='liv';r.value=x.k;r.disabled=x.p===null;r.checked=x.k===livChoix;
    r.addEventListener('change',()=>{{livChoix=x.k;rendre();}});
    const t=document.createElement('strong');t.textContent=x.o.nom;
    const pr=document.createElement('span');pr.className='p';pr.textContent=x.p===null?'—':(x.off?'Offerte':(x.p===0?'Gratuit':eur(x.p)));
    const d=document.createElement('span');d.className='d';d.textContent=x.p===null&&p.length?'Non disponible pour ce poids. '+x.o.detail:x.o.detail;
    lab.append(r,t,pr,d);lb.append(lab);
  }}
  const g=poids(p);$('poids').textContent=p.length?(nbFigs(p)+' figurine'+(nbFigs(p)>1?'s':'')+', colis estimé à '+g+' g (petit carton et calage compris).'):'';
  const ch=livChoix!==null?opts[livChoix]:null;
  const mr=ch&&estMR(ch.o);$('mr').hidden=!mr;if(mr)chargerWidget();
  const dom=ch&&estDomicile(ch.o);$('l-adr').hidden=!dom;
  const totArt=p.reduce((s,i)=>s+CAT[i.id].prix*i.q,0);
  $('r-art').textContent=eur(totArt);
  $('r-liv').textContent=ch?(ch.off?'Offerte':(ch.p===0?'Gratuit':eur(ch.p))):'—';
  const reste=LIV.offerte_des?LIV.offerte_des-totArt:0;
  $('seuil').hidden=!LIV.offerte_des||!p.length;
  $('seuil').textContent=reste>0?('Plus que '+eur(reste)+' d’achat pour la livraison offerte en point relais.'):'Livraison offerte en point relais : seuil de '+LIV.offerte_des+' € atteint.';
  $('r-tot').textContent=eur(totArt+(ch&&ch.p?ch.p:0));
}}
let widgetCharge=false;
function chargerWidget(){{
  if(widgetCharge||!CFG.mr)return;widgetCharge=true;
  $('mr-aide').textContent='Cherchez votre code postal sur la carte puis cliquez sur le point relais de votre choix.';
  const css=document.createElement('link');css.rel='stylesheet';css.href='https://unpkg.com/leaflet@1.9.4/dist/leaflet.css';document.head.append(css);
  const js=(src,cb)=>{{const s=document.createElement('script');s.src=src;s.onload=cb;s.onerror=()=>{{$('mr-aide').textContent='La carte Mondial Relay ne s\\'est pas chargée : indiquez le point relais à la main.';}};document.head.append(s);}};
  js('https://code.jquery.com/jquery-3.7.1.min.js',()=>js('https://unpkg.com/leaflet@1.9.4/dist/leaflet.js',()=>js('https://widget.mondialrelay.com/parcelshop-picker/jquery.plugin.mondialrelay.parcelshoppicker.min.js',()=>{{
    window.jQuery('#Zone_Widget').MR_ParcelShopPicker({{Brand:CFG.mr,Country:'FR',PostCode:($('c-cp').value.match(/\\d{{5}}/)||[''])[0],ColLivMod:'24R',NbResults:'7',Responsive:true,ShowResultsOnMap:true,EnableLeaflet:true,
      OnParcelShopSelected:d=>{{$('mr-pt').value=[d.ID,d.Nom,d.Adresse1,d.CP,d.Ville].filter(Boolean).join(' – ');}}}});
  }})));
}}
function texte(){{
  const p=articles();const opts=optionsLiv(p);const ch=livChoix!==null?opts[livChoix]:null;
  const totArt=p.reduce((s,i)=>s+CAT[i.id].prix*i.q,0);
  const L=['Bonjour,','','Je souhaite commander :'];
  for(const i of p){{const c=CAT[i.id];L.push('- '+i.q+' × '+c.nom+(c.pack?' (pack de '+c.socles.length+')':'')+', '+MONT[i.o]+' : '+eur(c.prix*i.q));}}
  L.push('','Articles : '+eur(totArt));
  if(ch){{L.push('Livraison : '+ch.o.nom+' : '+(ch.off?'offerte':(ch.p===0?'gratuit':eur(ch.p))));
    if(estMR(ch.o))L.push('Point relais : '+$('mr-pt').value.trim());}}
  L.push('Total : '+eur(totArt+(ch&&ch.p?ch.p:0)),'');
  L.push('Nom : '+$('c-nom').value.trim());
  if(ch&&estDomicile(ch.o))L.push('Adresse : '+$('c-adr').value.trim().replace(/\\s*\\n\\s*/g,', '));
  L.push('Code postal et ville : '+$('c-cp').value.trim());
  if($('c-tel').value.trim())L.push('Téléphone : '+$('c-tel').value.trim());
  if($('c-msg').value.trim())L.push('','Message : '+$('c-msg').value.trim());
  L.push('','Merci de m\\'envoyer la facture avec le lien de paiement.');
  return L.join('\\n');
}}
function verifier(){{
  const p=articles();const opts=optionsLiv(p);const ch=livChoix!==null?opts[livChoix]:null;const err=[];
  if(!p.length)err.push('Le panier est vide.');
  if(!ch)err.push('Choisissez un mode de livraison.');
  if(!$('c-nom').value.trim())err.push('Indiquez votre nom.');
  if(!$('c-cp').value.trim())err.push('Indiquez votre code postal et votre ville.');
  if(ch&&estMR(ch.o)&&!$('mr-pt').value.trim())err.push('Indiquez le point relais choisi.');
  if(ch&&estDomicile(ch.o)&&!$('c-adr').value.trim())err.push('Indiquez l\\'adresse de livraison.');
  $('err').hidden=!err.length;$('err').textContent=err.join(' ');
  return !err.length;
}}
$('envoyer').addEventListener('click',()=>{{
  if(!verifier())return;
  location.href='mailto:'+CFG.email+'?subject='+encodeURIComponent('Commande '+CFG.nom+' – '+$('c-nom').value.trim())+'&body='+encodeURIComponent(texte());
}});
$('copier').addEventListener('click',async ev=>{{
  if(!verifier())return;
  try{{await navigator.clipboard.writeText(texte());ev.target.textContent='Récapitulatif copié';}}catch(_){{ev.target.textContent='Copie impossible';}}
}});
$('vider').addEventListener('click',()=>{{ECMPanier.ecrire([]);rendre();}});
document.querySelectorAll('.champs input,.champs textarea').forEach(i=>i.addEventListener('input',()=>{{$('err').hidden=true;}}));
window.addEventListener('storage',rendre);
rendre();
}});
</script>
</body></html>'''
    out = ROOT / "panier"
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")


def build_mentions():
    m = S["mentions"]
    html = head(f'Mentions légales — {S["nom"]}', "Mentions légales du site EmbercastMinis.", "")
    html += f'''<main><section><div class="wrap" style="max-width:760px">
<h1>Mentions légales</h1>
<h2 style="font-size:22px;margin-top:30px">Éditeur du site</h2>
<p>{e(m["editeur"])}<br>SIRET : {e(m["siret"])}<br>Adresse : {e(m["adresse"])}<br>Contact : <a href="mailto:{e(S["email"])}">{e(S["email"])}</a><br>
TVA non applicable, art. 293 B du CGI.</p>
<h2 style="font-size:22px;margin-top:30px">Hébergement</h2><p>{e(m["hebergeur"])}</p>
<h2 style="font-size:22px;margin-top:30px">Propriété intellectuelle</h2>
<p>Les modèles, images et vidéos présentés sur ce site sont des créations originales d'{e(S["nom"])}. Toute reproduction, y compris l'impression des modèles, est interdite sans autorisation.</p>
<h2 style="font-size:22px;margin-top:30px">Données personnelles</h2>
<p>Ce site ne dépose aucun cookie de suivi et ne collecte aucune donnée. Le panier est gardé uniquement dans votre navigateur (stockage local) pour que vous le retrouviez d'une page à l'autre ; rien n'est envoyé au site. La commande part par un e-mail que vous envoyez vous-même. Les e-mails reçus servent uniquement à traiter les commandes et à répondre aux demandes, et ne sont jamais transmis à des tiers.</p>
</div></section></main>{foot("")}</body></html>'''
    (ROOT / "mentions-legales.html").write_text(html, encoding="utf-8")


def build_qr():
    qd = ROOT / "qr"
    qd.mkdir(exist_ok=True)
    try:
        import qrcode
    except ImportError:
        print("! qrcode absent : pip install qrcode[pil] — QR codes non générés")
        return
    qrcode.make(f"{BASE}/", box_size=14, border=2, error_correction=qrcode.constants.ERROR_CORRECT_M).save(qd / "site.png")
    for f in FIGS:
        img = qrcode.make(f'{BASE}/figurines/{f["slug"]}/', box_size=12, border=2,
                          error_correction=qrcode.constants.ERROR_CORRECT_M)
        img.save(qd / f'{f["slug"]}.png')
    items = "".join(f'''<figure><img src="{e(f["slug"])}.png" alt="QR code {e(f["nom"])}">
<figcaption><strong>{e(f["nom"])}</strong><span>{e(gl(f))} · {e(prix_txt(f))}</span></figcaption></figure>''' for f in FIGS)
    html = f'''<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Planche QR codes — {e(S["nom"])}</title><meta name="robots" content="noindex">{FONTS}
<style>body{{font-family:"Nunito Sans",sans-serif;margin:24px;color:#1a1322}}h1{{font-family:Cinzel,serif}}
.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:16px}}
figure{{margin:0;border:1px dashed #bbb;border-radius:10px;padding:12px;text-align:center;break-inside:avoid}}
figure img{{width:100%;max-width:160px;margin:0 auto}}figcaption strong{{display:block}}figcaption span{{font-size:13px;color:#555}}
@media print{{h1,p{{display:none}}body{{margin:0}}}}</style></head><body>
<h1>Planche QR codes</h1><p>Imprimez cette page (Ctrl+P) pour le stand ou le catalogue. Chaque code ouvre la page de la figurine.</p>
<div class="g"><figure style="border:2px solid #c81e14"><img src="site.png" alt="QR code du site"><figcaption><strong>Le site {e(S["nom"])}</strong><span>tout le catalogue</span></figcaption></figure>{items}</div></body></html>'''
    (qd / "planche.html").write_text(html, encoding="utf-8")


def build_sitemap():
    urls = [f"{BASE}/"] + [f'{BASE}/figurines/{f["slug"]}/' for f in FIGS]
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           + "".join(f"  <url><loc>{e(u)}</loc></url>\n" for u in urls) + "</urlset>\n")
    (ROOT / "sitemap.xml").write_text(xml, encoding="utf-8")


if __name__ == "__main__":
    slugs = [f["slug"] for f in FIGS]
    assert len(slugs) == len(set(slugs)), "Deux figurines ont le même slug"
    for f in FIGS:
        assert f["gamme"] in G, f'Gamme inconnue pour {f["slug"]}'
        assert f["taille"] in T, f'Taille inconnue pour {f["slug"]}'
    # supprime les pages de figurines retirées du JSON
    if (ROOT / "figurines").exists():
        for d in (ROOT / "figurines").iterdir():
            if d.is_dir() and d.name not in slugs:
                shutil.rmtree(d)
    build_index()
    for f in FIGS:
        build_figurine(f)
    if (ROOT / "packs").exists():
        shutil.rmtree(ROOT / "packs")
    for p, info in PACKS.items():
        build_pack(p, info)
    build_panier()
    build_mentions()
    build_qr()
    build_sitemap()
    (ROOT / ".nojekyll").touch()
    print(f"OK : {len(FIGS)} figurines, site généré dans {ROOT}")
