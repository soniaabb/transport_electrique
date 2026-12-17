# Habillage du tableau de bord : palette rose / bordeaux, styles et illustrations dessinées en SVG.
# Tout est dessiné ici (aucune image à télécharger) : le tableau de bord marche aussi sans internet.

# ---------- Palette ----------
BORDEAUX = "#7a1734"      # titres, textes forts
BORDEAUX_FONCE = "#4a0e22"
FRAMBOISE = "#b0305c"     # couleur principale des graphiques
ROSE = "#e86aa6"
ROSE_PALE = "#f8c8d8"
POUDRE = "#fde4ec"        # fonds de cartes
FOND = "#fff6f9"          # fond de page
CORAIL = "#f47b52"
OR = "#e8b23a"
TURQUOISE = "#2a9d8f"
GRIS = "#9c7f89"          # gris rosé pour les éléments secondaires

# Une couleur fixe par filière. L'ordre (nucléaire, éolien, gaz, hydraulique, solaire, bioénergies, fioul, charbon)
# est celui des empilements : il a été vérifié pour que deux couleurs voisines restent distinctes,
# y compris pour les daltoniens.
COULEURS = {
    "nucleaire": "#b0305c", "eolien": "#2a9d8f", "gaz": "#f47b52", "thermique": "#f47b52",
    "hydraulique": "#3b6fb6", "solaire": "#d9a21b", "bioenergies": "#e86aa6",
    "fioul": "#8f63d6", "charbon": "#9a4a2a",
}
ORDRE_NATIONAL = ["nucleaire", "eolien", "gaz", "hydraulique", "solaire", "bioenergies", "fioul", "charbon"]
ORDRE_REGIONAL = ["nucleaire", "eolien", "thermique", "hydraulique", "solaire", "bioenergies"]
SERIES = ["#b0305c", "#2a9d8f", "#f47b52"]       # 3 séries au plus sur un même graphique


# ---------- Feuille de style ----------
CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,800&family=Nunito:wght@400;600;700;800&display=swap');

html, body, [class*="css"], .stApp {{ font-family: 'Nunito', system-ui, sans-serif; }}
.stApp {{
  background:
    radial-gradient(circle at 8% 4%, {POUDRE} 0, transparent 28%),
    radial-gradient(circle at 96% 30%, #fbd9e5 0, transparent 22%),
    {FOND};
}}
.block-container {{ padding-top: 3.6rem; max-width: 1280px; }}
h1, h2, h3 {{ font-family: 'Fraunces', Georgia, serif !important; color: {BORDEAUX} !important; }}
h3 {{ font-size: 1.35rem !important; margin-top: .6rem !important; }}
h3::after {{ content: ""; display: block; width: 46px; height: 4px; border-radius: 4px; margin-top: 6px;
            background: linear-gradient(90deg, {FRAMBOISE}, {ROSE}); }}
p, li, label, .stMarkdown {{ color: #3a1422; }}
[data-testid="stCaptionContainer"] p {{ color: #8a5a6b !important; font-style: italic; }}

/* Bandeau d'accueil */
.hero {{ position: relative; display: grid; grid-template-columns: 1.05fr 1fr; align-items: center; gap: 12px;
        border-radius: 28px; padding: 30px 34px 24px; margin-bottom: 18px; overflow: hidden;
        background: linear-gradient(120deg, {BORDEAUX_FONCE} 0%, {BORDEAUX} 38%, {FRAMBOISE} 72%, {ROSE} 100%);
        box-shadow: 0 18px 40px -18px rgba(122,23,52,.55); }}
.hero h1 {{ color: #fff !important; font-size: 2.6rem !important; line-height: 1.08; margin: 0 0 10px !important; padding: 0 !important; }}
.hero p {{ color: #ffe3ee !important; font-size: 1.05rem; margin: 0 0 14px; max-width: 46ch; }}
.hero .puces span {{ display: inline-block; background: rgba(255,255,255,.16); color: #fff; border: 1px solid rgba(255,255,255,.35);
                    border-radius: 999px; padding: 4px 12px; margin: 0 6px 6px 0; font-size: .85rem; font-weight: 700; }}
.hero img {{ width: 100%; height: auto; display: block; border-radius: 18px;
            -webkit-mask-image: linear-gradient(90deg, transparent 0, #000 14%); mask-image: linear-gradient(90deg, transparent 0, #000 14%); }}
@media (max-width: 900px) {{ .hero {{ grid-template-columns: 1fr; }} }}

/* Animations des illustrations */
.pale {{ transform-box: view-box; animation: tourne 5s linear infinite; }}
.pale.lent {{ animation-duration: 8s; }}
.vapeur {{ animation: monte 4s ease-in infinite; }}
.vapeur.v2 {{ animation-delay: 1.3s; }} .vapeur.v3 {{ animation-delay: 2.6s; }}
.clignote {{ animation: clignote 1.6s ease-in-out infinite; }}
.pouls {{ stroke-dasharray: 220; animation: pouls 2.4s linear infinite; }}
@keyframes tourne {{ to {{ transform: rotate(360deg); }} }}
@keyframes monte {{ 0% {{ transform: translateY(0); opacity: .9; }} 100% {{ transform: translateY(-28px); opacity: 0; }} }}
@keyframes clignote {{ 50% {{ opacity: .25; }} }}
@keyframes pouls {{ from {{ stroke-dashoffset: 440; }} to {{ stroke-dashoffset: 0; }} }}
@media (prefers-reduced-motion: reduce) {{ .pale, .vapeur, .clignote, .pouls {{ animation: none; }} }}

/* Onglets en pastilles */
.stTabs [data-baseweb="tab-list"] {{ gap: 8px; background: #fff; padding: 8px; border-radius: 999px;
                                    box-shadow: 0 6px 18px -10px rgba(122,23,52,.4); flex-wrap: wrap; }}
.stTabs [data-baseweb="tab"] {{ border-radius: 999px; padding: 8px 18px; height: auto; color: {BORDEAUX}; font-weight: 700; }}
.stTabs [aria-selected="true"] {{ background: linear-gradient(120deg, {BORDEAUX}, {FRAMBOISE}); color: #fff !important; }}
.stTabs [aria-selected="true"] p {{ color: #fff !important; }}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{ display: none; }}

/* Carte d'introduction illustrée, en haut de chaque onglet */
.intro {{ display: flex; gap: 22px; align-items: center; background: #fff; border-radius: 24px; padding: 16px 24px;
          margin: 14px 0 10px; border: 1px solid {ROSE_PALE}; box-shadow: 0 10px 26px -18px rgba(122,23,52,.5); }}
.intro img {{ flex: 0 0 150px; width: 150px; height: 112px; }}
.intro h2 {{ margin: 0 0 4px !important; padding: 0 !important; font-size: 1.55rem !important; }}
.intro p {{ margin: 0; color: #6b3a4b !important; max-width: 70ch; }}

/* Cartes de chiffres clés */
.kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 14px; margin: 10px 0 18px; }}
.kpi {{ background: #fff; border-radius: 20px; padding: 14px 16px; display: flex; gap: 12px; align-items: center;
        border: 1px solid {ROSE_PALE}; box-shadow: 0 8px 22px -16px rgba(122,23,52,.55); }}
.kpi .ico {{ flex: 0 0 46px; height: 46px; border-radius: 14px; display: grid; place-items: center;
             background: linear-gradient(135deg, {POUDRE}, #f9d2e0); }}
.kpi .ico img {{ width: 28px; height: 28px; }}
.kpi .lbl {{ font-size: .8rem; color: #8a5a6b; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; }}
.kpi .val {{ font-family: 'Fraunces', Georgia, serif; font-size: 1.55rem; color: {BORDEAUX}; font-weight: 800; line-height: 1.15; }}
.kpi .sub {{ font-size: .82rem; color: {FRAMBOISE}; font-weight: 700; }}

/* Graphiques et tableaux dans des cartes blanches */
[data-testid="stPlotlyChart"], [data-testid="stDataFrame"] {{ background: #fff; border-radius: 20px; padding: 10px 8px 4px;
    border: 1px solid {ROSE_PALE}; box-shadow: 0 8px 22px -18px rgba(122,23,52,.5); overflow: hidden; }}
[data-testid="stExpander"] details {{ background: #fff; border-radius: 16px; border: 1px solid {ROSE_PALE}; }}
[data-testid="stExpander"] summary p {{ color: {BORDEAUX} !important; font-weight: 700; }}

/* Alertes temps réel */
.alerte {{ display: flex; gap: 10px; align-items: center; background: #fff0f4; border-left: 5px solid {FRAMBOISE};
           border-radius: 14px; padding: 9px 14px; margin: 6px 0; color: {BORDEAUX_FONCE}; font-weight: 600; }}
.alerte img {{ flex: 0 0 22px; width: 22px; height: 22px; }}
.direct {{ display: inline-flex; align-items: center; gap: 8px; background: #fff; border: 1px solid {ROSE_PALE};
           border-radius: 999px; padding: 4px 14px; color: {BORDEAUX}; font-weight: 800; font-size: .9rem; }}
.direct i {{ width: 10px; height: 10px; border-radius: 50%; background: #e0245e; display: inline-block; }}

.pied {{ text-align: center; color: #9c7f89; font-size: .85rem; margin-top: 34px; }}
.pied img {{ height: 40px; vertical-align: middle; }}
</style>
"""

# ---------- Illustrations ----------
# Petites briques réutilisées
def _eolienne(x, y, h, lent=False):
    """Une éolienne : mât, nacelle et trois pales qui tournent autour du moyeu (x, y)."""
    pales = "".join(
        f'<path d="M{x} {y} q -4 {-h*.28} 0 {-h*.5} q 4 {h*.22} 0 {h*.5}z" fill="#fff" transform="rotate({a} {x} {y})"/>'
        for a in (0, 120, 240))
    return (f'<path d="M{x-2.2} {y} L{x-4} {y+h} L{x+4} {y+h} L{x+2.2} {y}z" fill="#fff" opacity=".95"/>'
            f'<g class="pale{" lent" if lent else ""}" style="transform-origin:{x}px {y}px">{pales}</g>'
            f'<circle cx="{x}" cy="{y}" r="3.2" fill="{ROSE_PALE}" stroke="#fff"/>')


def _tour_refroidissement(x, y, l, h):
    """Tour aéroréfrigérante (centrale nucléaire) avec sa vapeur."""
    return (f'<path d="M{x} {y+h} C{x+l*.22} {y+h*.55} {x+l*.2} {y+h*.25} {x+l*.08} {y} L{x+l*.92} {y} '
            f'C{x+l*.8} {y+h*.25} {x+l*.78} {y+h*.55} {x+l} {y+h}z" fill="#fbe0ea" stroke="#fff" stroke-width="1.5"/>'
            f'<path d="M{x+l*.14} {y+h*.33} H{x+l*.86}" stroke="{ROSE}" stroke-width="3" opacity=".6"/>'
            + "".join(f'<circle class="vapeur{c}" cx="{x+l*(.3+.2*i)}" cy="{y-8}" r="{9+i*2}" fill="#fff" opacity=".85"/>'
                      for i, c in enumerate(["", " v2", " v3"])))


def _pylone(x, y, h):
    """Pylône électrique en treillis."""
    l = h * .36
    return (f'<g stroke="#fff" stroke-width="1.6" fill="none" opacity=".9">'
            f'<path d="M{x} {y} L{x-l/2} {y+h} M{x} {y} L{x+l/2} {y+h}"/>'
            f'<path d="M{x-l*.62} {y+h*.18} H{x+l*.62} M{x-l*.48} {y+h*.36} H{x+l*.48}"/>'
            f'<path d="M{x-l*.12} {y+h*.36} L{x+l*.3} {y+h} M{x+l*.12} {y+h*.36} L{x-l*.3} {y+h}"/></g>')


def _soleil(x, y, r, couleur=OR):
    rayons = "".join(f'<rect x="{x-1.6}" y="{y-r-11}" width="3.2" height="8" rx="1.6" fill="{couleur}" '
                     f'transform="rotate({a} {x} {y})"/>' for a in range(0, 360, 45))
    return f'<g class="pale lent" style="transform-origin:{x}px {y}px">{rayons}</g><circle cx="{x}" cy="{y}" r="{r}" fill="{couleur}"/>'


def _nuage(x, y, s=1.0, couleur="#fff", op=.9):
    return (f'<g fill="{couleur}" opacity="{op}"><ellipse cx="{x}" cy="{y}" rx="{22*s}" ry="{11*s}"/>'
            f'<circle cx="{x-9*s}" cy="{y-6*s}" r="{10*s}"/><circle cx="{x+7*s}" cy="{y-9*s}" r="{13*s}"/></g>')


HERO_SVG = f"""
<svg viewBox="0 0 520 240" role="img" aria-label="Paysage : centrale, éoliennes, panneaux solaires, pylônes et maison">
  {_soleil(448, 52, 24)}
  {_nuage(90, 46, 1.1)} {_nuage(330, 34, .8, op=.75)}
  <path d="M0 196 C90 150 170 168 260 182 C360 198 430 160 520 170 V240 H0z" fill="#f7b8cd" opacity=".55"/>
  <path d="M0 214 C120 186 220 206 320 200 C410 194 470 206 520 200 V240 H0z" fill="#fbd3e1"/>
  {_tour_refroidissement(40, 118, 70, 84)}
  {_tour_refroidissement(98, 132, 54, 68)}
  {_pylone(196, 104, 98)}
  {_pylone(300, 118, 84)}
  <path d="M174 124 Q248 150 280 134 M218 124 Q262 146 320 134" stroke="#fff" stroke-width="1.2" fill="none" opacity=".8"/>
  {_eolienne(362, 104, 96)} {_eolienne(412, 122, 78, True)} {_eolienne(466, 112, 88)}
  <g transform="translate(222 196) skewX(-18)">
    <rect width="34" height="18" rx="2" fill="{FRAMBOISE}" stroke="#fff"/><rect x="38" width="34" height="18" rx="2" fill="{FRAMBOISE}" stroke="#fff"/>
    <path d="M11 0 V18 M23 0 V18 M49 0 V18 M61 0 V18 M0 9 H72" stroke="#fff" stroke-width=".8" opacity=".7"/>
  </g>
  <g transform="translate(150 178)">
    <rect width="40" height="30" fill="#fff"/><path d="M-6 2 L20 -18 L46 2z" fill="{BORDEAUX}"/>
    <rect class="clignote" x="7" y="8" width="10" height="9" fill="{OR}"/><rect x="24" y="12" width="9" height="18" fill="{ROSE}"/>
  </g>
</svg>"""

ILLUSTRATIONS = {
    "ensemble": f"""<svg viewBox="0 0 160 120" aria-hidden="true">
      <circle cx="80" cy="56" r="50" fill="{POUDRE}"/>
      <g class="clignote">{"".join(f'<rect x="78" y="6" width="4" height="12" rx="2" fill="{OR}" transform="rotate({a} 80 50)"/>' for a in (-60,-30,0,30,60))}</g>
      <path d="M80 22 a26 26 0 0 1 15 47 v9 h-30 v-9 a26 26 0 0 1 15 -47z" fill="#fff" stroke="{FRAMBOISE}" stroke-width="3"/>
      <path d="M72 58 l8 -12 l0 10 l8 0 l-8 12 l0 -10z" fill="{OR}"/>
      <rect x="66" y="80" width="28" height="6" rx="3" fill="{BORDEAUX}"/><rect x="69" y="88" width="22" height="6" rx="3" fill="{BORDEAUX}"/>
      <path d="M80 94 C80 108 112 102 120 114" stroke="{ROSE}" stroke-width="3" fill="none"/>
    </svg>""",
    "meteo": f"""<svg viewBox="0 0 160 120" aria-hidden="true">
      <circle cx="80" cy="60" r="50" fill="{POUDRE}"/>
      <rect x="62" y="16" width="18" height="70" rx="9" fill="#fff" stroke="{BORDEAUX}" stroke-width="3"/>
      <rect x="67" y="42" width="8" height="46" rx="4" fill="{FRAMBOISE}"/><circle cx="71" cy="92" r="14" fill="{FRAMBOISE}" stroke="{BORDEAUX}" stroke-width="3"/>
      <g stroke="#6fa8dc" stroke-width="3" stroke-linecap="round" class="pale lent" style="transform-origin:118px 38px">
        <path d="M118 22 V54 M104 30 L132 46 M104 46 L132 30"/></g>
      <g transform="translate(96 70)"><rect width="44" height="34" rx="6" fill="#fff" stroke="{ROSE}" stroke-width="3"/>
        <path d="M9 4 V30 M18 4 V30 M27 4 V30 M36 4 V30" stroke="{ROSE}" stroke-width="3"/></g>
      <path class="vapeur" d="M106 64 q4 -6 0 -12 M118 64 q4 -6 0 -12 M130 64 q4 -6 0 -12" stroke="{CORAIL}" stroke-width="2.5" fill="none"/>
    </svg>""",
    "mix": f"""<svg viewBox="0 0 160 120" aria-hidden="true">
      <circle cx="80" cy="62" r="50" fill="{POUDRE}"/>
      {_tour_refroidissement(22, 56, 44, 54).replace('fill="#fff" opacity=".85"', f'fill="{ROSE_PALE}" opacity=".9"').replace('stroke="#fff" stroke-width="1.5"', f'stroke="{BORDEAUX}" stroke-width="2"')}
      <g>{_eolienne(102, 44, 64).replace('fill="#fff"', f'fill="{FRAMBOISE}"')}</g>
      {_soleil(136, 24, 11)}
      <g transform="translate(118 92) skewX(-18)"><rect width="30" height="16" rx="2" fill="#3b6fb6" stroke="#fff"/></g>
    </svg>""",
    "regions": f"""<svg viewBox="0 0 160 120" aria-hidden="true">
      <circle cx="80" cy="60" r="52" fill="{POUDRE}"/>
      <path d="M58 14 L92 10 L104 24 L128 30 L124 54 L130 74 L114 96 L90 104 L80 112 L56 100 L36 98 L40 74 L30 56 L22 40 L42 34 L50 20z"
            fill="#fff" stroke="{BORDEAUX}" stroke-width="3" stroke-linejoin="round"/>
      <g fill="{FRAMBOISE}">
        <path d="M78 40 c-7 0 -11 5 -11 11 c0 8 11 18 11 18 s11 -10 11 -18 c0 -6 -4 -11 -11 -11z"/>
        <path d="M108 66 c-5 0 -8 4 -8 8 c0 6 8 13 8 13 s8 -7 8 -13 c0 -4 -3 -8 -8 -8z" fill="{ROSE}"/>
        <path d="M50 64 c-5 0 -8 4 -8 8 c0 6 8 13 8 13 s8 -7 8 -13 c0 -4 -3 -8 -8 -8z" fill="{CORAIL}"/></g>
      <circle cx="78" cy="51" r="4" fill="#fff"/>
      <path d="M78 58 Q92 64 104 72 M56 70 Q66 60 74 56" stroke="{OR}" stroke-width="2.5" stroke-dasharray="4 4" fill="none" class="pouls"/>
    </svg>""",
    "habitudes": f"""<svg viewBox="0 0 160 120" aria-hidden="true">
      <circle cx="80" cy="60" r="50" fill="{POUDRE}"/>
      <circle cx="70" cy="60" r="36" fill="#fff" stroke="{BORDEAUX}" stroke-width="4"/>
      {"".join(f'<rect x="68.5" y="28" width="3" height="7" rx="1.5" fill="{ROSE}" transform="rotate({a} 70 60)"/>' for a in range(0,360,30))}
      <g class="pale" style="transform-origin:70px 60px; animation-duration:12s"><rect x="68" y="34" width="4" height="27" rx="2" fill="{FRAMBOISE}"/></g>
      <rect x="68" y="58" width="20" height="4" rx="2" fill="{BORDEAUX}"/>
      <circle cx="70" cy="60" r="4" fill="{BORDEAUX}"/>
      {_soleil(126, 30, 10)}
      <path d="M134 88 a14 14 0 1 1 -12 -20 a10 10 0 0 0 12 20z" fill="{FRAMBOISE}"/>
    </svg>""",
    "echanges": f"""<svg viewBox="0 0 160 120" aria-hidden="true">
      <circle cx="80" cy="60" r="50" fill="{POUDRE}"/>
      <circle cx="80" cy="60" r="30" fill="#fff" stroke="{BORDEAUX}" stroke-width="3"/>
      <path d="M52 60 H108 M80 30 C66 44 66 76 80 90 C94 76 94 44 80 30" stroke="{ROSE}" stroke-width="2.5" fill="none"/>
      <g class="pale lent" style="transform-origin:80px 60px">
        <path d="M80 16 A44 44 0 0 1 124 60" stroke="{FRAMBOISE}" stroke-width="5" fill="none" stroke-linecap="round"/>
        <path d="M118 52 L124 64 L130 52z" fill="{FRAMBOISE}"/>
        <path d="M80 104 A44 44 0 0 1 36 60" stroke="{CORAIL}" stroke-width="5" fill="none" stroke-linecap="round"/>
        <path d="M30 68 L36 56 L42 68z" fill="{CORAIL}"/></g>
      <path d="M66 52 l14 -16 l0 14 l10 0 l-14 18 l0 -14z" fill="{OR}"/>
    </svg>""",
    "direct": f"""<svg viewBox="0 0 160 120" aria-hidden="true">
      <circle cx="80" cy="60" r="50" fill="{POUDRE}"/>
      <path class="pouls" d="M8 70 H48 L58 44 L70 96 L82 30 L94 80 L102 64 H152" stroke="{FRAMBOISE}" stroke-width="5"
            fill="none" stroke-linecap="round" stroke-linejoin="round"/>
      <circle class="clignote" cx="128" cy="30" r="9" fill="#e0245e"/>
      <path d="M112 16 a24 24 0 0 1 0 28 M144 16 a24 24 0 0 0 0 28" stroke="{ROSE}" stroke-width="3" fill="none" class="clignote"/>
    </svg>""",
}

ICONES = {
    "calendrier": f'<svg viewBox="0 0 24 24" fill="none" stroke="{BORDEAUX}" stroke-width="2" stroke-linecap="round"><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>',
    "donnees": f'<svg viewBox="0 0 24 24" fill="none" stroke="{BORDEAUX}" stroke-width="2"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/></svg>',
    "eclair": f'<svg viewBox="0 0 24 24"><path d="M13 2 4 14h7l-1 8 9-12h-7z" fill="{FRAMBOISE}"/></svg>',
    "feuille": f'<svg viewBox="0 0 24 24" fill="none" stroke="{TURQUOISE}" stroke-width="2" stroke-linecap="round"><path d="M5 19C5 9 11 4 20 4c0 9-5 15-15 15z"/><path d="M5 19 13 11"/></svg>',
    "nuage": f'<svg viewBox="0 0 24 24" fill="none" stroke="{BORDEAUX}" stroke-width="2"><path d="M7 18h10a4 4 0 0 0 0-8 6 6 0 0 0-11.5 1.5A3.3 3.3 0 0 0 7 18z"/></svg>',
    "thermometre": f'<svg viewBox="0 0 24 24" fill="none" stroke="{FRAMBOISE}" stroke-width="2"><path d="M10 14V5a2 2 0 0 1 4 0v9a4 4 0 1 1-4 0z"/></svg>',
    "alerte": f'<svg viewBox="0 0 24 24"><path d="M12 3 2 21h20z" fill="{FRAMBOISE}"/><path d="M12 10v5M12 18v.5" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/></svg>',
    "signal": f'<svg viewBox="0 0 24 24" fill="none" stroke="{BORDEAUX}" stroke-width="2" stroke-linecap="round"><path d="M3 12h4l3-7 4 14 3-7h4"/></svg>',
}


# ---------- Illustrations en <img> ----------
# Streamlit nettoie le HTML et retire les balises <svg>. On passe donc chaque dessin en image
# (data URI) ; ses animations sont embarquées dans le dessin lui-même.
import base64
import re

_ANIMATIONS = """
.pale { transform-box: view-box; animation: tourne 5s linear infinite; }
.pale.lent { animation-duration: 8s; }
.vapeur { animation: monte 4s ease-in infinite; }
.vapeur.v2 { animation-delay: 1.3s; } .vapeur.v3 { animation-delay: 2.6s; }
.clignote { animation: clignote 1.6s ease-in-out infinite; }
.pouls { stroke-dasharray: 220; animation: pouls 2.4s linear infinite; }
@keyframes tourne { to { transform: rotate(360deg); } }
@keyframes monte { 0% { transform: translateY(0); opacity: .9; } 100% { transform: translateY(-28px); opacity: 0; } }
@keyframes clignote { 50% { opacity: .25; } }
@keyframes pouls { from { stroke-dashoffset: 440; } to { stroke-dashoffset: 0; } }
@media (prefers-reduced-motion: reduce) { .pale, .vapeur, .clignote, .pouls { animation: none; } }
"""


def image(svg, classe="", alt=""):
    """Transforme un dessin SVG en balise <img> autonome."""
    svg = svg.strip().replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    svg = re.sub(r"(<svg[^>]*>)", lambda m: m.group(1) + f"<style>{_ANIMATIONS}</style>", svg, count=1)
    donnees = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f'<img class="{classe}" alt="{alt}" src="data:image/svg+xml;base64,{donnees}"/>'


# ---------- Petits composants HTML ----------
def bandeau():
    return f"""<div class="hero"><div>
      <h1>Électricité &amp; météo en France</h1>
      <p>Comment le froid, le vent et le soleil font varier la consommation et la production d'électricité,
         de 2013 à aujourd'hui, région par région, et en direct.</p>
      <div class="puces"><span>RTE éCO2mix</span><span>Météo-France</span><span>HDFS</span><span>Spark</span><span>Kafka</span></div>
    </div>{image(HERO_SVG, "dessin", "Paysage : centrale, éoliennes, panneaux solaires, pylônes et maison")}</div>"""


def intro(cle, titre, texte):
    return f'<div class="intro">{image(ILLUSTRATIONS[cle], "dessin")}<div><h2>{titre}</h2><p>{texte}</p></div></div>'


def cartes(elements):
    """elements = liste de (icône, libellé, valeur, sous-texte ou None)."""
    html = "".join(
        f'<div class="kpi"><div class="ico">{image(ICONES[i])}</div><div><div class="lbl">{l}</div>'
        f'<div class="val">{v}</div>{f"<div class=sub>{s}</div>" if s else ""}</div></div>'
        for i, l, v, s in elements)
    return f'<div class="kpis">{html}</div>'


def alerte(texte):
    return f'<div class="alerte">{image(ICONES["alerte"])}<span>{texte}</span></div>'


def pied():
    return (f'<div class="pied">{image(_mini_eoliennes())}<br>Projet Big Data · données RTE éCO2mix (ODRÉ) et Météo-France · '
            f'stockées dans HDFS, calculées avec Spark, temps réel via Kafka</div>')


def _mini_eoliennes():
    return (f'<svg viewBox="0 0 120 40" aria-hidden="true">'
            + _eolienne(30, 12, 26).replace('fill="#fff"', f'fill="{ROSE}"')
            + _eolienne(60, 8, 30, True).replace('fill="#fff"', f'fill="{FRAMBOISE}"')
            + _eolienne(90, 12, 26).replace('fill="#fff"', f'fill="{ROSE}"') + '</svg>')


# ---------- Mise en forme commune des graphiques Plotly ----------
MISE_EN_PAGE = dict(
    template="plotly_white", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
    font=dict(family="Nunito, system-ui, sans-serif", size=13, color="#4a1a2c"),
    margin=dict(l=10, r=10, t=36, b=10), hovermode="x unified",
    legend=dict(orientation="h", y=-0.2, font=dict(size=12.5)),
    hoverlabel=dict(bgcolor="#fff", bordercolor=ROSE, font=dict(color=BORDEAUX_FONCE)),
    colorway=SERIES,
)
AXES = dict(gridcolor="#f6dbe5", zerolinecolor="#efc3d3", linecolor="#efc3d3", tickfont=dict(color="#8a5a6b"))
