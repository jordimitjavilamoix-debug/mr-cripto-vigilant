# -*- coding: utf-8 -*-
"""Idea 505 (10.12.2026): «Afecta: TICKER» als avisos de notícies del vigilant.

Llegeix criptos_conegudes.json (el rànquing PÚBLIC de CoinGecko, les 300 primeres; cap cartera ni llista de ningú) i diu quines criptos
surten com a protagonistes als títols d'un grup. Les regles dels homònims són les del repartidor de MR. CRIPTO (idea 503), ja aplicades al fitxer:
  - ticker «lliure»: en MAJÚSCULES i paraula sencera (si el títol és tot en majúscules, només amb «$» o «(TIC)»);
  - ticker «$»: només «$TIC» o «(TIC)» (paraules corrents, sigles de mercat, ≤ 2 lletres);
  - nom no comú: sense distingir majúscules; nom comú («Near», «Curve»): només amb una paraula de projecte («Near Protocol») o al costat d'un atac;
  - un nom dins d'un nom més llarg d'una altra cripto no compta («Bitcoin» dins «Bitcoin Cash»), ni un ticker dins el nom d'una altra;
  - la cripto com a quantitat («Strategy buys 10,000 BTC») SÍ compta: l'avís l'afecta (la regla de «mitjà» del repartidor només decideix si un
    atac és contra la cripto, i aquí no es classifica cap atac).
Si el fitxer no hi és o falla, torna una llista buida: MAI fa caure l'avís."""
import json
import os
import re

FITXER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'criptos_conegudes.json')
MAX_AFECTA = 5
# Noms corrents al costat d'un atac de cripto («Curve exploit», «Exploit in Compound»); mai «attack»/«breach» («Attack on Sky News», «Data breach»)
# ni el nom seguit d'un guionet o d'una altra paraula en majúscula («Hack of Safe-deposit», «hack on Sky News»).
_ATAC_NOM = r"(?:exploit\w*|hack|hacks|hacked|drain\w*|heist)"
_NOM_SOL = r"(?![A-Za-z0-9-])(?!\s+[A-Z][a-z])"
MAJUS_SEMPRE = {'BTC', 'ETH', 'XRP', 'SOL', 'BNB', 'USDT', 'USDC', 'ADA', 'XMR', 'LTC', 'BCH', 'TRX'}   # també en titulars tot en majúscules
TICKER_EXCLOU = {'DOGE': re.compile(r"\bDOGE\s+(?:department|agency|cuts?|staffers?|office|savings|layoffs?|audits?|employees?|workers?|officials?)\b"
                                    r"|Musk'?s\s+DOGE|Department\s+of\s+Government\s+Efficiency|government\s+efficiency", re.I)}


def _vora(x):
    return r"(?<![A-Za-z0-9])" + x + r"(?![A-Za-z0-9])"


def majuscules(t):
    ll = [c for c in t if c.isalpha()]
    return len(ll) >= 12 and sum(c.isupper() for c in ll) / len(ll) > 0.7


class Afecta:
    def __init__(self, fitxer=FITXER):
        with open(fitxer, encoding='utf-8') as fh:
            d = json.load(fh)
        proj = d['projecte']
        self.pat = []
        for c in d['criptos']:
            sim, p = c['s'], []
            if c['ticker'] == 'lliure':
                p.append(('ticker', re.compile(r"(?<![A-Za-z0-9])\$?" + re.escape(sim) + r"(?![A-Za-z0-9])")))
            elif c['ticker'] == '$':
                p.append(('ticker $', re.compile(r"(?:\$" + re.escape(sim) + r"|\(" + re.escape(sim) + r"\))(?![A-Za-z0-9])")))
            for n in c['noms']:
                b_ = re.escape(n['n']).replace(r"\ ", r"\s+")
                if not n['comu']:
                    p.append(('nom', re.compile(_vora(b_), re.I)))
                else:
                    p.append(('nom', re.compile(_vora("(?:(?i:" + b_ + r")\s+" + proj + "|" + b_ + r"\s+(?i:" + proj + "))"))))
                    p.append(('nom+atac', re.compile(r"(?<![A-Za-z0-9-])(?P<n>" + b_ + r")(?:'s)?\s+(?:(?:is|was|has\s+been|gets|got)\s+)?(?i:" + _ATAC_NOM + r")(?![A-Za-z0-9])"
                                                     r"|(?i:" + _ATAC_NOM + r")\s+(?i:in|on|of|at|against|hits?)\s+(?:(?i:the)\s+)?(?P<n2>" + b_ + r")" + _NOM_SOL)))
            if p:
                self.pat.append((sim, c['rang'], p))

    def casa(self, titol):
        """{ticker: posició} de les criptos que surten a un títol (amb les regles dels homònims)."""
        t = str(titol or '')[:300]          # revisió 2 V1.3: un titular patològic no pot alentir el vigilant
        tot_majus = majuscules(t)
        tots = {}
        for sim, _, p in self.pat:
            for motiu, rx in p:
                for m in rx.finditer(t):
                    sp, mo = m.span(), motiu
                    if motiu == 'nom+atac':
                        sp = m.span('n') if m.group('n') is not None else m.span('n2')
                        mo = 'nom'
                    if mo == 'ticker':
                        if sim in TICKER_EXCLOU and TICKER_EXCLOU[sim].search(t):
                            continue
                        marca = t[sp[0]:sp[0] + 1] == '$' or (sp[0] > 0 and t[sp[0] - 1] == '(' and t[sp[1]:sp[1] + 1] == ')')
                        if tot_majus and not marca and sim not in MAJUS_SEMPRE:
                            continue
                    tots.setdefault(sim, []).append((mo, sp))
        noms = [(k, sp) for k, ll in tots.items() for mo, sp in ll if mo == 'nom']

        def dins(k, a, b):
            return any(k2 != k and a2 <= a and b <= b2 and (b2 - a2) > (b - a) for k2, (a2, b2) in noms)

        out = {}
        for k, ll in tots.items():
            bons = [(mo, sp) for mo, sp in ll if not dins(k, *sp)]
            if not bons:
                continue
            out[k] = min(sp[0] for _, sp in bons)
        return out

    def de_grup(self, titols):
        """Tickers protagonistes d'un grup, pel nombre de títols que els esmenten i després per ordre d'aparició (com a molt MAX_AFECTA)."""
        compte, primer = {}, {}
        for i, t in enumerate(titols or []):
            for k, pos in self.casa(t).items():
                compte[k] = compte.get(k, 0) + 1
                primer.setdefault(k, (i, pos))
        return sorted(compte, key=lambda k: (-compte[k], primer[k]))[:MAX_AFECTA]


_AF = None


def afecta(titols):
    """Llista de tickers o [] si alguna cosa falla (el fitxer no hi és, un format estrany...). Mai aixeca cap error."""
    global _AF
    try:
        if _AF is None:
            _AF = Afecta(FITXER)
        return _AF.de_grup(titols)
    except Exception as e:  # noqa: BLE001
        print(f'[afecta] no disponible ({type(e).__name__}); l\'avís surt sense la línia')
        return []
