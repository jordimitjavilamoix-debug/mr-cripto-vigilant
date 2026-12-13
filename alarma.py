# -*- coding: utf-8 -*-
"""ALARMA VERMELLA del vigilant (V1.6, 13.12.2026). En Jordi: «COM PODEM SABER EN TEMPS REAL UNA NOTICIA GRAN, FORTA, URGENT, PERILLOSA» · «Sí, fes-la».

Només CATÀSTROFES que poden ensorrar el bitcoin o deixar els diners atrapats. Amb UNA sola font ja avisa («SENSE CONFIRMAR»); quan ho publica un altre
mitjà independent, segon avís («CONFIRMADA»); si un mitjà ho desmenteix, avís de desmentiment. Sempre amb so, també de nit.
Va a part de les notícies normals (3 fonts): té la seva memòria (estat['alarma']) i no en canvia cap regla. Python pur: només paraules, cap IA.
"""
import re

EDAT_MAX_MIN = 120       # una notícia de més de 2 hores no fa saltar l'alarma
VIDA_H = 48              # la mateixa catàstrofe no torna a avisar mentre se'n continuï parlant (48 h des de l'última notícia)
MAX_GRUPS = 60

_EXCH = r"(?:binance|coinbase|kraken|okx|bybit|bitfinex|crypto\.com|bitstamp|gemini|upbit|bithumb|robinhood|bitvavo|bit2me|kucoin|bitget|gate\.io|htx)"
_ESTABLE = r"(?:tether|usdt|usdc|circle)"
_BTC = r"(?:bitcoin|btc|ecdsa|secp256k1|sha-?256|satoshi|crypto(?:graphy|currenc(?:y|ies))?|private keys?|wallets?)"
_TRENCA = r"(?:breaks|broke|broken|breaking into|cracks|cracked|hacks|hacked|hack|steals?|stole|stolen|drains?|drained|compromis(?:es|ed)|defeats|defeated|derives?|derived)"
_ATURA = r"(?:halts?|halted|suspends?|suspended|pauses?|paused|stops?|stopped|freezes?|froze|frozen|blocks?|blocked|disables?|disabled)"

# (clau, què és, regex, si porta protagonista: un avís per a cadascun)
CATASTROFES = [
    ('quantica', 'La computació quàntica hauria trencat la protecció del bitcoin',
     rf"(?=.*\bquantum\b)(?=.*\b{_TRENCA}\b(?! (?:\$|\d|above|below|out|through|down|past|records?)).{{0,60}}\b{_BTC}\b|.*\b{_BTC}\b.{{0,60}}\b{_TRENCA}\b(?! (?:\$|\d|above|below|out|through|down|past|records?)))", None),
    ('xarxa', 'Atac, aturada o error greu a la xarxa del bitcoin',
     r"(?<!mercado )(?<!wrapped )\b(?:bitcoin|btc)(?:'s|’s)? (?:is |was |has been |gets |got |been )?(?:hacked|compromised)\b"
     r"|(?<!mercado )\bbitcoin(?:'s|’s)? (?:network|blockchain|protocol|core|code|cryptography|encryption) (?:is |was |has been |gets |got |been )?(?:hacked|broken|compromised|halted|halts|goes down|went down|down|stops|stopped|under (?:a )?51% attack)\b"
     r"|\b(?:51% attack|double[- ]spend\w*|chain split|inflation bug)\b.{0,50}\bbitcoin\b(?! cash| sv| gold)"
     r"|(?<!mercado )\bbitcoin\b(?! cash| sv| gold).{0,50}\b(?:51% attack|double[- ]spend\w*|chain split|inflation bug)\b"
     r"|\bcritical (?:bug|flaw|vulnerability)\b.{0,40}\b(?:bitcoin core|bitcoin(?:'s|’s)? (?:network|protocol|code))\b"
     r"|\bbitcoin core (?:\w+ )?(?:bug|flaw|vulnerability) exploited\b"
     r"|\b(?:ecdsa|secp256k1|sha-?256)\b.{0,20}\b(?:broken|cracked|compromised)\b", None),
    ('satoshi', 'Es mouen bitcoins atribuïts a Satoshi Nakamoto',
     r"\bsatoshi(?: nakamoto)?(?:'s|’s)? (?:own |original |known )?(?:wallets?|address(?:es)?|coins|bitcoins?|btc|stash)\b.{0,30}\b(?:moves?|moved|moving|transfers?|transferred|sends?|sent|wakes?|awakens?|sells?|sold)\b", None),
    ('estable', 'Una moneda estable gran (USDT o USDC) en perill',
     rf"\b{_ESTABLE}\b.{{0,40}}\b(?:{_ATURA} (?:\w+ ){{0,3}}redemptions?|depeg\w*|de-peg\w*|los(?:es|t|ing) (?:its |the |dollar |\$1 )*peg|insolven\w*|bankrupt\w*|collaps\w*)\b"
     rf"|\b(?:redemptions?|peg)\b.{{0,25}}\b(?:{_ATURA}|lost)\b.{{0,25}}\b{_ESTABLE}\b", _ESTABLE),
    ('exchange', 'Un exchange gran bloqueja retirades, fa fallida o ha estat robat',
     rf"\b{_EXCH}\b.{{0,40}}\b(?:{_ATURA} (?:all |customer |user |crypto |bitcoin |btc |deposits and )*withdrawals(?! (?:of|in|on|from|for (?!all|every))\b)|files? for (?:bankruptcy|chapter 11)|insolven(?:t|cy)|(?:was |been |gets |is )?hacked|suffers? .{{0,25}}(?:hack|exploit|breach)|confirms? .{{0,25}}(?:hack|exploit|breach))\b"
     rf"|\b(?:withdrawals)\b.{{0,15}}\b{_ATURA}\b.{{0,5}}\b(?:at|by|on) {_EXCH}\b"
     rf"|\b(?:hackers?|attackers?|thieves|lazarus(?: group)?) (?:steals?|stole|drains?|drained) .{{0,50}}\b{_EXCH}\b"
     rf"|\b(?:stolen|drained|hacked|exploited)\b.{{0,30}}\b(?:from|at) (?:crypto exchange |exchange )?{_EXCH}\b"
     rf"|\b{_EXCH}\b.{{0,30}}\b(?:hacked|exploited|drained) (?:for|of)\b"
     rf"|\bsuspected {_EXCH} (?:crypto )?(?:hack|exploit|breach)\b", _EXCH),
    ('prohibicio', 'Una gran potència prohibeix o confisca el bitcoin',
     r"(?<!\w)(?:u\.s\.|us|usa|united states|america|white house|trump|european union|eu)(?!\w).{0,25}\b(?:bans|outlaws|confiscates|prohibits|criminali[sz]es)\b.{0,25}\b(?:bitcoin|btc|crypto|cryptocurrenc(?:y|ies)|self-custody)\b(?! atms?| mining| ads?| adverti\w*| kiosks?| donations?| contributions?| accounts?| gifts?| payments? to| from )", None),
]
# No són fets: possibilitats, opinions, terminis, defenses, proves de laboratori, història o seguiment d'un cas ja conegut.
NO_ES_FET = (r"\?|\b(?:could|might|would|may(?! \d)|if|unless|until|predicts?|prediction|forecasts?|bets?|odds|polymarket|threat\w*|risks?|why|how|what|when|whether|can|can't|cannot|"
             r"in \d+ (?:years|months)|by 20\d\d|years? (?:away|ago|later|after|since)|decades?|anniversary|last year|in 20[12]\d|"
             r"resistan\w*|post-quantum|quantum-(?:proof|safe|resistant|secure|ready)|proofing|prepar\w*|(?<!bankruptcy )protect\w*|silk road|circle(?:['’]s)? (?:stock|shares)|prevent\w*|avoid\w*|defen[cds]\w*|roadmap|propos\w*|plans?|"
             r"(?:[1-9]|[1-9]\d)-?bit|simulat\w*|testnet|theor\w*|research\w* (?:say|suggest)s?|analysts?|experts?|rumou?rs?|opinion|ceo says|column|podcast|movie|novel|game|"
             r"hackers? (?:mov\w+|convert\w*|us(?:e|es|ed|ing)|transfer\w*|cash\w*|still|return\w*|swap\w*|behind|begins?|starts?|now|sends?|sent|get|got)|hackers?['’]s?|launder\w*|recover\w*|refund\w*|reimburs\w*|bounty|lawsuit|sues?|court|trial|sentenced|pleads?|arrest\w*|investigat\w*|aftermath|explained|recap|timeline|history|"
             r"lattice|benchmark|resources|needed to|cost of|estimat\w*|milestone|data (?:breach|leak)|personal (?:data|information)|gemini ai|seized|seizes|doj|fbi|tops|"
             r"resum\w*|restor\w*|reopens?|lifts?|regains?|repegs?|maintenance|upgrade|hard fork|network upgrade|scam\w*|phishing|fake app)\b")
DESMENT = (r"\b(?:den(?:y|ies|ied)|hoax|debunk\w*|false (?:reports?|claims?|alarm|rumou?rs?)|fake (?:news|reports?|claims?)|not (?:been |being )?(?:hacked|broken|halted|true)|"
           r"no evidence|untrue|unfounded)\b")


def detecta(titol):
    """(clau del grup, què és) o None."""
    t = ' '.join((titol or '')[:300].lower().split())
    if re.search(NO_ES_FET, t) or re.search(DESMENT, t):
        return None
    for clau, que, rx, prot in CATASTROFES:
        if re.search(rx, t):
            m = re.search(rf"\b{prot}\b", t) if prot else None
            # robatori i retirades del mateix exchange són dues alarmes: una pausa no ha de tapar un robatori posterior
            mena = ('robatori' if re.search(r'hack|stole|steal|drain|exploit|breach', t) else 'fallida' if re.search(r'insolv|bankrupt|chapter 11', t) else 'retirades') if clau == 'exchange' else ''
            return (f'{clau}:{m.group(0)}' + (f':{mena}' if mena else '') if m else clau), que
    return None


def _desmenteix(titol, g):
    t = (titol or '').lower()
    if '?' in t or re.search(r'launder|accus', t) or not re.search(DESMENT, t):
        return False
    tema = g['clau'].split(':')[1] if ':' in g['clau'] else {'quantica': 'quantum', 'satoshi': 'satoshi'}.get(g['clau'], 'bitcoin')
    paraules = {'quantica': 'quantum|break|hack', 'xarxa': 'hack|halt|bug|attack|broken|split', 'satoshi': 'mov|wallet|transfer', 'estable': 'peg|redempt|insolv|bankrupt',
                'exchange': 'withdraw|hack|insolv|bankrupt|breach', 'prohibicio': 'ban|outlaw|confiscat'}[g['clau'].split(':')[0]]
    return tema in t and bool(re.search(paraules, t))


def processa(estat, entrades, ara_ts):
    """entrades = [(grup_font, nom, id, títol, enllaç, ts)]. Torna (avisos, estat nou). Avís = (fase, grup); fases: 'sola', 'confirmada', 'desmentida'.
    La fase NO es marca aquí: ho fa qui envia, quan Telegram l'ha rebut (marca)."""
    grups = [dict(g, fonts=dict(g['fonts']), fases=list(g.get('fases', []))) for g in (estat or {}).get('grups', [])]
    grups = [g for g in grups if ara_ts - g['ts'] < VIDA_H * 3600]
    for gf, nom, gid, titol, enll, ts in sorted(entrades, key=lambda x: x[5]):
        if not (-600 <= ara_ts - ts <= EDAT_MAX_MIN * 60):
            continue
        d = detecta(titol)
        if d:
            g = next((g for g in grups if g['clau'] == d[0]), None)
            if g is None:
                g = {'clau': d[0], 'que': d[1], 'ts0': ts, 'ts': ts, 'fonts': {}, 'fases': []}
                grups.append(g)
            g['ts'] = max(g['ts'], ts)
            g['fonts'].setdefault(gf, [nom, titol[:300], enll])
            continue
        for g in grups:
            if g['fases'] and 'desmentida' not in g['fases'] and ts > g['ts0'] and _desmenteix(titol, g):
                g['desment'] = [nom, titol[:300], enll]
    avisos = []
    for g in grups:
        if len(g['fonts']) >= 2 and 'confirmada' not in g['fases']:
            avisos.append(('confirmada', g))
        elif not g['fases']:
            avisos.append(('sola', g))
        if g.get('desment') and 'desmentida' not in g['fases']:
            avisos.append(('desmentida', g))
    return avisos, {'grups': sorted(grups, key=lambda g: g['ts'])[-MAX_GRUPS:]}


def marca(fase, g):
    if fase not in g['fases']:
        g['fases'].append(fase)
