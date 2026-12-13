# -*- coding: utf-8 -*-
"""VIGILANT EN TEMPS REAL del bitcoin (idea 406, passos 1 a 3) · V1.0 · 6.12.2026 · bot MR. BITCOIN de Telegram.

En Jordi (6.12.2026): «SI HI HA NOTICIES IMPORTANTS QUE AFECTEN AL BITCOIN, COM HO PODEM SABER EN TEMPS REAL» · «Sí, comença»
· «I POSA AVIS PER TELEGRAM SI BITCOIN ES MOU ELS LLINDARS QUE TU DEIES (AMUNT O AVALL) EN ELS TEMPS QUE HAS INDICAT».

Corre cada 5 minuts a GitHub (cron-job.org l'engega), sense el PC ni Claude. Python pur, cap IA, cap clau de cap font (només el bot de Telegram).

A) MOVIMENT FORT DEL BITCOIN: espelmes de 5 minuts de 4 exchanges independents (Coinbase, Kraken, Bitstamp, Binance; 1 crida cada un).
   Canvi en 1 hora, en 3 hores i en 24 hores (ara contra fa 60 min, 3 h i 24 h). Avís si la MEDIANA dels exchanges que responen passa
   ±3 % en 1 h, ±5 % en 3 h o ±8 % en 24 h, i com a mínim 2 exchanges el passen tots sols (cap dada falsa d'un sol exchange). Amb menys de 2: res.
   Un sol avís per moviment: torna a avisar només si el moviment arriba al graó següent (1 h: 3, 6, 9 %...; 3 h: 5, 10...; 24 h: 8, 16...)
   o si s'ha calmat (per sota del 60 % del llindar) i torna a passar-lo.
B) NOTÍCIES IMPORTANTS: RSS de 10 mitjans + la SEC i la CFTC + canal públic de Telegram (t.me/s). Es classifiquen per regles (paraules), mai per IA,
   en els tipus que el consell d'IA (5 de 5) va donar per útils: ETF, reguladors i lleis, robatoris, exchanges (retirades, fallides, retirades
   bloquejades), compres o vendes grans de BTC (empreses i governs), macro (Fed, tipus, IPC), stablecoins que perden la paritat.
   Soroll que es llença: acords comercials, prediccions de preu, anàlisis («could», «here's why»...).
   La mateixa notícia de mitjans diferents s'agrupa (mateix tipus i mateixos protagonistes o títol semblant). AVÍS quan l'han publicada
   ≥ 3 fonts independents (els mitjans del mateix grup compten com 1). La SEC i la CFTC són la font primària: una sola ja avisa.
   La primera execució (o una font nova) només aprèn el que ja hi ha: cap avís de notícies velles. Notícies de més de 6 h: no avisen.
Silenci de 23 a 7 (hora de Madrid): s'envia igualment, però sense so.
Memòria: estat_vigilant.json (a la branca vigilant-estat del repositori). Interruptor: variable del repositori VIGILANT_ACTIU = 0.

Ús: python3 vigilant_temps_real.py [--simula] [--estat CARPETA] [--nomes preu|noticies]
"""
import argparse
import email.utils
import html
import json
import os
import re
import statistics
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from afecta import afecta as _afecta         # V1.3 (idea 505)
except Exception:                                # el mòdul no hi és o falla: l'avís surt sense la línia
    def _afecta(titols):
        return []
try:
    import alarma                                # V1.6
except Exception as _e:                          # si falla, el vigilant continua com la V1.5 i ho diu
    alarma = None
    print(f'[alarma] AVÍS: el mòdul no es pot carregar ({type(_e).__name__})')

try:
    import truststore
    truststore.inject_into_ssl()  # al PC (Windows), l'antivirus intercepta l'HTTPS: magatzem del sistema; mai es relaxa la verificació
except Exception:
    pass

VERSIO = 'vigilant_temps_real V1.6 · 13.12.2026'
# V1.6 (13.12.2026, en Jordi: «Sí, fes-la»): ALARMA VERMELLA (alarma.py): catàstrofes amb UNA sola font («SENSE CONFIRMAR») i segon avís quan es
#   confirma o es desmenteix, sempre amb so. Caiguda ràpida: -2 % en 5 minuts (espelmes d'1 minut; 12 cops l'any del 2024 al 2026). Amb --bucle N, N
#   voltes ràpides d'un minut dins la mateixa execució: només el preu i els canals ràpids; la resta, un cop cada 5 minuts, com fins ara.
# V1.5 (13.12.2026): crypto.news en lloc de Blockworks (el seu RSS és mort: l'última notícia té 340 dies). RSS, amb el seu canal oficial de
#   Telegram de suplent. Amb l'historial del 6 al 10.12: 4 dels 6 avisos també els publicava, i n'hauria completat 1 (GameStop ven 3.858 BTC). Llindars iguals.
# V1.3 (10.12.2026, idea 505, carril 7b; en Jordi, 10.12 09:20: «Qualsevol»): cada avís de notícia porta la línia «Afecta: BTC, ETH…» amb les criptos
#   que hi surten, d'entre les conegudes del rànquing PÚBLIC de CoinGecko (criptos_conegudes.json; cap cartera ni llista de ningú), amb les regles
#   d'homònims del repartidor de MR. CRIPTO (afecta.py). Si falla, l'avís surt igual sense la línia. 0 crides de més.
# V1.2 (10.12.2026, idea 504, carril 7b, protocol 4b54391e): ALTRES CRIPTOS. Els títols que fins ara es llençaven NOMÉS perquè no parlen del
#   bitcoin ni del mercat sencer, però són d'atac, d'exchange (retirades, fallides) o de reguladors, es guarden a part (noticies.alt_grups),
#   agrupats amb les mateixes regles. MAI avisen ni es barregen amb els grups del bitcoin; quan s'obliden (72 h) van a l'historial amb
#   «abast: altres». 0 crides de més; avisos, llindars i silenci iguals. Cap llista de criptos de ningú: només les paraules dels títols.
# V1.1 (9.12.2026, idea 406 pas 1, protocol 26e87de9): HISTORIAL D'ESDEVENIMENTS. Cada grup de notícies que s'oblida (72 h) es desa
#   abans, amb l'estat final, a historial/esdeveniments_<AAAA-MM>.jsonl (una línia per grup, només s'hi afegeix) a la branca vigilant-estat.
#   0 crides de més. Ho llegirà l'estudi d'esdeveniments del pas 8 (robatoris, reguladors, exchanges…) quan hi hagi ≥ 3 mesos de dades.
MADRID = ZoneInfo('Europe/Madrid')
UA = {'User-Agent': 'Mozilla/5.0 (MR-CRIPTO vigilant; lectura publica)'}
FITXER_ESTAT = 'estat_vigilant.json'
CARPETA_HISTORIAL = 'historial'
TIPUS_ALT = ('robatori', 'exchange', 'regulador')   # V1.2: els tipus que es guarden de les altres criptos
MAX_ALT_GRUPS = 300      # V1.2: com a molt 300 grups d'altres criptos a l'estat; els més vells passen abans a l'historial (no es perd res)
MAX_PER_VOLTA = 6        # com a molt 6 missatges cada 5 minuts; la resta, a la volta següent (mai una allau)

# ------------------------------------------------------------------ A) moviment fort del bitcoin
LLINDAR = {'1h': 3.0, '3h': 5.0, '24h': 8.0}   # % · en Jordi, 6.12.2026: «ENLLOC DE 24H FES 3 HORES.... (PEL 5 PER CENT)  SI SON 24H POSA 8 PER CENT»
FINESTRA_MIN = {'1h': 60, '3h': 180, '24h': 1440}
REARMA = 0.6                               # es torna a armar per sota del 60 % del llindar
MIN_EXCH = 2                               # mínim d'exchanges que responen i que passen el llindar tots sols
MARGE_FORAT_MIN = 15                       # si no hi ha espelma a ±15 min del moment buscat, aquell exchange no compta en aquella finestra


def _cb(js):  # Coinbase: [time, low, high, open, close, volume], de més nou a més vell
    return [(int(r[0]), float(r[4])) for r in js]


def _kr(js):  # Kraken: result.XXBTZUSD = [time, open, high, low, close, vwap, volume, count]
    res = js.get('result') or {}
    k = [x for x in res if x != 'last']
    return [(int(r[0]), float(r[4])) for r in res[k[0]]] if k else []


def _bs(js):  # Bitstamp: data.ohlc = [{timestamp, close...}]
    return [(int(r['timestamp']), float(r['close'])) for r in (js.get('data') or {}).get('ohlc') or []]


def _bn(js):  # Binance: [openTime ms, open, high, low, close, ...]
    return [(int(r[0]) // 1000, float(r[4])) for r in js]


EXCHANGES = [
    ('Coinbase', 'https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=300', _cb),
    ('Kraken', 'https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=5', _kr),
    ('Bitstamp', 'https://www.bitstamp.net/api/v2/ohlc/btcusd/?step=300&limit=300', _bs),
    ('Binance', 'https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=5m&limit=300', _bn),
]


def canvis_exchange(espelmes, ara_ts):
    """De les espelmes [(inici, tancament)] d'un exchange treu {'preu', '1h', '24h'} (canvi en %). None si les dades són velles o falten."""
    s = sorted({t: c for t, c in espelmes if c and c > 0}.items())
    if not s:
        return None
    t_ult, p_ult = s[-1]
    if ara_ts - t_ult > 20 * 60:           # l'última espelma té més de 20 minuts: dada vella, no compta
        return None
    out = {'preu': p_ult}
    for f, mins in FINESTRA_MIN.items():
        obj = t_ult - mins * 60
        prop = min(s, key=lambda x: abs(x[0] - obj))
        out[f] = (p_ult / prop[1] - 1) * 100 if abs(prop[0] - obj) <= MARGE_FORAT_MIN * 60 else None
    return out


def avalua_moviment(per_exch, estat_mov):
    """per_exch = {exchange: {'preu','1h','24h'}}. Torna (avisos, estat_nou). Cada avís: dict amb finestra, canvi, graó, exchanges."""
    estat = dict(estat_mov or {})
    avisos = []
    for f, ll in LLINDAR.items():
        vals = {e: d[f] for e, d in per_exch.items() if d and d.get(f) is not None}
        if len(vals) < MIN_EXCH:
            continue                       # «no disponible»: no s'avisa ni es toca la memòria d'aquesta finestra
        # Amb 3 o més exchanges, la mediana; amb 2, el més prudent (el més a prop de zero): un exchange boig no infla el graó.
        med = statistics.median(vals.values()) if len(vals) >= 3 else min(vals.values(), key=abs)
        for dir_, signe in (('amunt', 1), ('avall', -1)):
            k = f'{f}_{dir_}'
            grao_prev = int(estat.get(k, 0))
            v = med * signe
            if v < ll * REARMA:
                estat[k] = 0                # calmat: es torna a armar
                continue
            grao = int(v // ll)              # 1 = passa el llindar, 2 = el doble...
            # el graó ha de quedar confirmat per MIN_EXCH exchanges tots sols; si no, el més alt que sí ho està
            while grao >= 1 and sum(1 for x in vals.values() if x * signe >= grao * ll) < MIN_EXCH:
                grao -= 1
            passen = [e for e, x in vals.items() if x * signe >= ll]
            if grao >= 1 and grao > grao_prev:
                # la memòria (estat[k] = grao) la desa main() NOMÉS si Telegram l'ha rebut: un avís que falla es torna a provar
                avisos.append({'finestra': f, 'direccio': dir_, 'canvi': med, 'grao': grao, 'llindar': ll, 'clau': k,
                               'exchanges': sorted(vals), 'passen': sorted(passen), 'valors': vals})
    return avisos, estat


# V1.6: caiguda ràpida, amb espelmes d'1 minut dels mateixos 4 exchanges
CAIGUDA_PCT, CAIGUDA_MIN = 2.0, 5
CAIGUDA_REPOS_MIN = 180        # no es repeteix fins al cap de 3 hores, si no arriba al graó següent (-4 %, -6 %...)
EXCHANGES_1M = [
    ('Coinbase', 'https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=60', _cb),
    ('Kraken', 'https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=1', _kr),
    ('Bitstamp', 'https://www.bitstamp.net/api/v2/ohlc/btcusd/?step=60&limit=30', _bs),
    ('Binance', 'https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1m&limit=30', _bn),
]


def caiguda_exchange(espelmes, ara_ts):
    """(canvi en % en 5 minuts, preu) d'un exchange, o None si la dada és vella o en falta."""
    s = sorted({t: c for t, c in espelmes if c and c > 0}.items())
    if not s or ara_ts - s[-1][0] > 4 * 60:
        return None
    t_ult, p = s[-1]
    ant = min(s, key=lambda x: abs(x[0] - (t_ult - CAIGUDA_MIN * 60)))
    if abs(ant[0] - (t_ult - CAIGUDA_MIN * 60)) > 60:
        return None
    return (p / ant[1] - 1) * 100, p


def avalua_caiguda(per_exch, estat_c, ara_ts):
    """Torna l'avís (dict) o None. Com els altres moviments: mediana (o el més prudent si només en responen 2) i 2 exchanges que el passen sols."""
    vals = {e: d[0] for e, d in per_exch.items() if d}
    if len(vals) < MIN_EXCH:
        return None
    med = statistics.median(vals.values()) if len(vals) >= 3 else max(vals.values())
    grao = int(-med // CAIGUDA_PCT) if med < 0 else 0
    while grao >= 1 and sum(1 for x in vals.values() if x <= -grao * CAIGUDA_PCT) < MIN_EXCH:
        grao -= 1
    ant = estat_c or {}
    prev = int(ant.get('grao', 0)) if ara_ts - ant.get('ts', 0) < CAIGUDA_REPOS_MIN * 60 else 0
    if grao < 1 or grao <= prev:
        return None
    return {'canvi': med, 'grao': grao, 'valors': vals, 'preu': statistics.median(d[1] for d in per_exch.values() if d), 'ts': ara_ts}


def _baixa_caiguda(nom, url, parser, ara_ts):
    try:
        r = requests.get(url, headers=UA, timeout=TEMPS_CRIDA)
        return caiguda_exchange(parser(r.json()), ara_ts) if r.status_code == 200 else None
    except Exception as e:
        print(f'[caiguda] {nom}: {type(e).__name__}')
        return None


def baixa_caiguda(ara_ts):
    return en_paral_lel({n: (lambda n=n, u=u, p=p: _baixa_caiguda(n, u, p, ara_ts)) for n, u, p in EXCHANGES_1M})


def text_caiguda(a):
    return '\n'.join([f"🚨🔴 <b>BITCOIN {a['canvi']:+.1f} % en {CAIGUDA_MIN} minuts</b>".replace('.', ','),
                      f"Preu ara: {fmt_usd(a['preu'])} (mediana de {len(a['valors'])} exchanges)",
                      'Per exchange: ' + ' · '.join(f"{e} {v:+.1f} %".replace('.', ',') for e, v in sorted(a['valors'].items())),
                      '<i>Caiguda ràpida. Encara no se sap el motiu: mira si arriba una alarma de notícies. De les 35 caigudes així del 2024 al 2026, en '
                      'més de la meitat el preu era més alt una hora després. Només informa.</i>'])


TEMPS_CRIDA = (5, 12)   # connectar, llegir (segons): totes les crides van en paral·lel i la feina sencera no passa del minut


def en_paral_lel(feines):
    """feines = {nom: funció sense arguments}. Totes alhora; torna {nom: resultat}."""
    with ThreadPoolExecutor(max_workers=8) as ex:
        fut = {nom: ex.submit(fn) for nom, fn in feines.items()}
        return {nom: f.result() for nom, f in fut.items()}


def _baixa_exchange(nom, url, parser, ara_ts):
    try:
        r = requests.get(url, headers=UA, timeout=TEMPS_CRIDA)
        if r.status_code != 200:
            print(f'[preu] {nom}: HTTP {r.status_code}')
            return None
        return canvis_exchange(parser(r.json()), ara_ts)
    except Exception as e:
        print(f'[preu] {nom}: {type(e).__name__}')
        return None


def baixa_moviment(ara_ts):
    return en_paral_lel({nom: (lambda n=nom, u=url, p=parser: _baixa_exchange(n, u, p, ara_ts)) for nom, url, parser in EXCHANGES})


def text_moviment(a, per_exch):
    fletxa = '🟢⬆️' if a['direccio'] == 'amunt' else '🔴⬇️'
    temps = {'1h': 'en 1 hora', '3h': 'en 3 hores', '24h': 'en 24 hores'}[a['finestra']]
    preus = [d['preu'] for d in per_exch.values() if d]
    preu = statistics.median(preus) if preus else None
    l = [f"{fletxa} <b>BITCOIN {a['canvi']:+.1f} % {temps}</b>".replace('.', ','),
         f"Preu ara: {fmt_usd(preu)} (mediana de {len(preus)} exchanges)" if preu else 'Preu ara: no disponible',
         f"Llindar: ±{a['llindar']:.0f} % {temps}" + (f" (graó {a['grao']}: el moviment ja és {a['grao']} vegades el llindar)" if a['grao'] > 1 else ''),
         'Per exchange: ' + ' · '.join(f"{e} {v:+.1f} %".replace('.', ',') for e, v in sorted(a['valors'].items())),
         '<i>Només informa. Mira també si hi ha notícies; cap ordre de compra ni venda.</i>']
    return '\n'.join(l)


def fmt_usd(x):
    return f"{x:,.0f} $".replace(',', '.') if x else 'no disponible'


# ------------------------------------------------------------------ B) notícies importants
# (nom, url, tipus, grup d'independència). Els mitjans del mateix propietari comparteixen grup i compten com UNA font.
FONTS = [
    ('CoinDesk', 'https://t.me/s/CoinDeskGlobal', 'tme1', 'coindesk'),     # V1.4: el canal oficial; el RSS directe no arribava mai a GitHub (ara, suplent)
    ('Cointelegraph', 'https://cointelegraph.com/rss', 'rss', 'cointelegraph'),
    ('The Block', 'https://www.theblock.co/rss.xml', 'rss', 'theblock'),
    ('Decrypt', 'https://decrypt.co/feed', 'rss', 'decrypt'),
    ('CryptoSlate', 'https://cryptoslate.com/feed/', 'rss', 'cryptoslate'),
    ('Bitcoinist', 'https://bitcoinist.com/feed/', 'rss', 'newsbtc'),
    ('NewsBTC', 'https://www.newsbtc.com/feed/', 'rss', 'newsbtc'),
    ('Cryptonews', 'https://cryptonews.com/news/feed/', 'rss', 'cryptonews'),
    ('crypto.news', 'https://crypto.news/feed/', 'rss', 'cryptodotnews'),     # V1.5: en lloc de Blockworks (RSS mort)
    ('Bitcoin Magazine', 'https://bitcoinmagazine.com/feed', 'rss', 'btcmagazine'),
    ('SEC', 'https://www.sec.gov/news/pressreleases.rss', 'oficial', 'sec'),
    ('CFTC', 'https://www.cftc.gov/RSS/RSSGP/rssgp.xml', 'oficial', 'cftc'),
    ('Watcher.Guru (Telegram)', 'https://t.me/s/WatcherGuru', 'tme', 'watcherguru'),
]
SUPLENTS = {'CoinDesk': ('https://www.coindesk.com/arc/outboundfeeds/rss/', 'rss'),
            'crypto.news': ('https://t.me/s/cryptodotnews', 'tme1')}     # V1.4: només es crida si la titular no respon o ve buida
MIN_FONTS = 3
# V1.6: canals públics de Telegram que es miren cada minut, només per a l'alarma vermella (provats el 13.12.2026). Mateix grup = mateixa font.
FONTS_RAPIDES = [
    ('Watcher.Guru', 'https://t.me/s/WatcherGuru', 'tme', 'watcherguru'),
    ('CoinDesk', 'https://t.me/s/CoinDeskGlobal', 'tme1', 'coindesk'),
    ('Cointelegraph', 'https://t.me/s/cointelegraph', 'tme1', 'cointelegraph'),
    ('crypto.news', 'https://t.me/s/cryptodotnews', 'tme1', 'cryptodotnews'),
    ('Decrypt', 'https://t.me/s/decryptnews', 'tme1', 'decrypt'),
    ('Bitcoin Magazine', 'https://t.me/s/bitcoinmagazinetelegram', 'tme1', 'btcmagazine'),
    ('Wu Blockchain', 'https://t.me/s/wublockchainenglish', 'tme1', 'wublockchain'),
    ('FinancialJuice', 'https://t.me/s/financialjuice', 'tme1', 'financialjuice'),
]
EDAT_MAX_H = 6           # una notícia de més de 6 hores no avisa
FINESTRA_GRUP_H = 12     # dues notícies només s'agrupen si són a menys de 12 hores
OBLIDA_H = 72            # la memòria de notícies i grups dura 3 dies

# Tipus (ordre = prioritat). Paraules en anglès (els mitjans són en anglès); \b per no agafar trossos de paraules.
TIPUS = [
    ('robatori', '🚨 Robatori o atac', r"\b(hack(?:ed|er|ers)?|exploit(?:ed)?|stolen|drain(?:ed)?|breach|heist)\b"),
    ('exchange', '🏦 Exchange en problemes', r"\b(halts? withdrawals|suspends? withdrawals|pauses? withdrawals|insolven\w*|bankrupt\w*|chapter 11|delist\w*|shut(?:s|ting)? down|collaps\w*)\b"),
    ('etf', '📈 ETF del bitcoin', r"\b(etf|etfs|etp|spot bitcoin fund)\b"),
    ('regulador', '⚖️ Reguladors i lleis', r"\b(sec|cftc|regulat\w*|lawsuit|sues?|sued|charges?|indict\w*|ban(?:s|ned)?|bill|senate|congress|executive order|strategic bitcoin reserve|bitcoin reserve|treasury department|treasury secretary|bessent|tax|mica|court|judge)\b"),
    ('gran_tenidor', '🐋 Compra o venda gran de BTC', r"\b(buys?|bought|acquires?|acquired|sells?|sold|transfers?|moved?|moves)\b.{0,60}\b(btc|bitcoin)\b|\b(btc|bitcoin)\b.{0,40}\b(purchase|sale|sell-off|selloff|dump)\b|\bmt\.? ?gox\b"),
    ('macro', '🏛️ Macro (Fed, tipus, inflació)', r"\b(fed|fomc|federal reserve|powell|rate cut|rate hike|interest rates?|cpi|inflation|jobs report|nonfarm|tariffs?|recession)\b"),
    ('estable', '💵 Stablecoin', r"\b(depeg\w*|de-peg\w*|loses? (?:its )?peg)\b"),
]
# Ha de parlar del bitcoin o del mercat cripto sencer (els oficials i els de macro, també el mercat).
TEMA_BTC = r"\b(bitcoin|btc|crypto|cryptocurrenc\w*|digital assets?|stablecoins?|blockchain|exchange|binance|coinbase|kraken|okx|bybit|bitfinex|tether|usdt|usdc|circle|ibit|microstrategy|saylor|mt\.? ?gox|ethereum|ether)\b"
SOROLL = r"\b(partner\w*|collaborat\w*|price prediction|predicts?|could|might|here'?s why|analyst says|analysts say|what to expect|technical analysis|sponsored|press release|top \d+|best crypto|presale|meme ?coin to buy|how to|explained|opinion|podcast|webinar|weekly recap|daily recap|price analysis)\b"
# Protagonistes per agrupar la mateixa notícia de mitjans diferents.
PROTAGONISTES = ['sec', 'cftc', 'fed', 'powell', 'treasury', 'congress', 'senate', 'trump', 'blackrock', 'fidelity', 'grayscale', 'ark',
                 'strategy', 'microstrategy', 'saylor', 'tesla', 'metaplanet', 'binance', 'coinbase', 'kraken', 'okx', 'bybit', 'bitfinex',
                 'tether', 'usdt', 'usdc', 'circle', 'mt. gox', 'mt gox', 'el salvador', 'china', 'japan', 'uk', 'eu', 'germany', 'ibit',
                 'robinhood', 'cme', 'gensler', 'atkins', 'hyperliquid', 'ethereum', 'solana', 'xrp', 'ripple']
PARAULES_BUIDES = set('the a an of to in on for and or by with from at as is are be was were will has have its it this that after over into amid new us u.s. says said report reports bitcoin btc crypto'.split())


def neteja(s):
    s = html.unescape(re.sub(r'<[^>]+>', ' ', s or ''))
    return re.sub(r'\s+', ' ', s).strip()


def data_rss(txt):
    try:
        d = email.utils.parsedate_to_datetime(txt)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        try:
            return datetime.fromisoformat((txt or '').replace('Z', '+00:00'))
        except Exception:
            return None


def llegeix_rss(contingut):
    """[(id, títol, enllaç, data_utc)] d'un RSS o Atom."""
    out = []
    arrel = ET.fromstring(contingut)
    for it in arrel.iter():
        tag = it.tag.split('}')[-1]
        if tag not in ('item', 'entry'):
            continue
        f = {c.tag.split('}')[-1]: c for c in it}
        titol = neteja(f['title'].text if 'title' in f else '')
        enll = ''
        if 'link' in f:
            enll = (f['link'].text or f['link'].get('href') or '').strip()
        gid = (f['guid'].text if 'guid' in f else None) or (f['id'].text if 'id' in f else None) or enll or titol
        el_data = next((f[k] for k in ('pubDate', 'published', 'updated', 'date') if k in f), None)   # mai «or» amb Element: sense fills val False
        dt_ = data_rss(el_data.text if el_data is not None else '')
        if titol:
            out.append((gid.strip(), titol, enll, dt_))
    return out


def llegeix_tme(contingut, nomes_titol=False):
    """Canal públic de Telegram (t.me/s/...): [(id, text, enllaç, data_utc)]."""
    out = []
    # cada missatge per separat: un missatge sense text (només foto) no s'ha de menjar el text ni l'hora del següent
    for bloc in re.split(r'(?=data-post=")', contingut)[1:]:
        mp = re.match(r'data-post="([^"]+)"', bloc)
        mt = re.search(r'<div class="tgme_widget_message_text[^>]*>(.*?)</div>', bloc, re.S)
        md = re.search(r'<time datetime="([^"]+)"', bloc)
        if not (mp and mt and md):
            continue
        cos = re.split(r'<br\s*/?>', mt.group(1))[0] if nomes_titol else mt.group(1)     # V1.4: el titular és la primera línia; la resta és el resum
        txt = re.sub(r'^[^\w$€]+', '', neteja(cos) or neteja(mt.group(1)))[:300]
        if txt:
            out.append((mp.group(1), txt, f'https://t.me/{mp.group(1)}', data_rss(md.group(1))))
    return out


def classifica(titol, oficial=False):
    """Torna (tipus, etiqueta) o None. Cap IA: només paraules."""
    t = titol.lower()
    if re.search(SOROLL, t):
        return None
    if not oficial and not re.search(TEMA_BTC, t) and not re.search(TIPUS[5][2], t):
        return None
    if oficial and not re.search(r"\b(crypto\w*|bitcoin|digital asset\w*|stablecoin\w*|blockchain|token\w*)\b", t):
        return None                        # la SEC i la CFTC publiquen de tot: només el que toca cripto
    for k, etiqueta, rx in TIPUS:
        if re.search(rx, t):
            if k == 'macro' and not oficial and not re.search(r"\b(fed|fomc|federal reserve|powell|rate cut|rate hike|cpi)\b", t):
                continue                   # «inflation», «tariffs»... sols són massa genèrics
            return k, etiqueta
    return None


def classifica_alt(titol, oficial=False):
    """V1.2 (idea 504): (tipus, etiqueta) d'un títol que classifica() llença perquè no parla del bitcoin ni del mercat, si és d'atac,
    d'exchange o de reguladors. Mai per als oficials (la SEC i la CFTC ja tenen el seu camí) ni per al soroll. Si no, None."""
    t = titol.lower()
    if oficial or re.search(SOROLL, t) or classifica(titol, oficial) is not None:
        return None
    for k, etiqueta, rx in TIPUS:
        if k in TIPUS_ALT and re.search(rx, t):
            return k, etiqueta
    return None


OFICIAL_IMPORTANT = r"\b(bitcoin|btc|etf|etfs|etp|exchange-traded|stablecoin\w*|approv\w*|rule|rules|rulemaking|framework|custody|market structure|guidance|exemption)\b"
OFICIAL_RUTINA = r"\b(fraud\w*|scheme|scam\w*|steal|stole|fake|ponzi|charges?|charged|settle\w*|sentenc\w*|complaint|litigation release)\b"


def oficial_important(g):
    """Un regulador sol avisa només si toca el mercat (ETF, bitcoin, stablecoins, regles noves); els casos de frau rutinaris esperen 3 fonts."""
    t = ' '.join(v[1] for v in g['fonts'].values()).lower()
    return bool(re.search(OFICIAL_IMPORTANT, t)) and not re.search(OFICIAL_RUTINA, t)


def protagonistes(titol):
    t = ' ' + re.sub(r'[^a-z0-9. ]', ' ', titol.lower()) + ' '
    return {p for p in PROTAGONISTES if f' {p} ' in t}


def paraules(titol):
    return {w for w in re.findall(r'[a-z0-9$]+', titol.lower()) if w not in PARAULES_BUIDES and len(w) > 2}


def _semblants(a, b):
    """a i b: dicts amb prot, par, ts (UNA notícia cadascun). ≥ 2 protagonistes comuns, o 1 i títols semblants, o títols molt semblants."""
    if abs(a['ts'] - b['ts']) > FINESTRA_GRUP_H * 3600:
        return False
    comuns = set(a['prot']) & set(b['prot'])
    pa, pb = set(a['par']), set(b['par'])
    jac = len(pa & pb) / max(1, len(pa | pb))
    return len(comuns) >= 2 or (len(comuns) == 1 and jac >= 0.15) or jac >= 0.35


def mateixa_noticia(g, n):
    """El grup g té la notícia n si és del mateix tipus i s'assembla a ALGUNA de les seves notícies, una per una
    (mai a la suma de protagonistes de totes: un grup no es pot anar engreixant fins a empassar-se històries diferents)."""
    return g['tipus'] == n['tipus'] and any(_semblants(m, n) for m in g.get('membres') or [g])


def processa_noticies(estat_n, llegides, ara_ts, apren=True, caducats=None, alt=False):
    """llegides = {nom_font: [(id, títol, enllaç, data)] o None si ha caigut}. Torna (avisos, estat_nou).
    V1.1: si `caducats` és una llista, s'hi afegeixen els grups que s'obliden en aquesta volta (amb l'estat final) per a l'historial.
    estat_n = {'vistes': {font: {id: ts}}, 'grups': [ {tipus, prot, par, ts, fonts:{grup:[nom, títol, enllaç]}, avisat} ]}
    V1.2: amb alt=True, també 'alt_grups' (atacs, exchanges i reguladors d'altres criptos): mai avisen. Sense alt, igual que la V1.1."""
    estat = {'vistes': {k: dict(v) for k, v in ((estat_n or {}).get('vistes') or {}).items()},
             'grups': [dict(g) for g in ((estat_n or {}).get('grups') or [])]}
    if alt:
        estat['alt_grups'] = [dict(g) for g in ((estat_n or {}).get('alt_grups') or [])]
        for g in estat['alt_grups']:
            g.setdefault('fonts', {})
            g.setdefault('abast', 'altres')
            g.setdefault('membres', [{'prot': g.get('prot', []), 'par': g.get('par', []), 'ts': g.get('ts', ara_ts)}])
    noves_alt = []
    for g in estat['grups']:                   # estat d'una versió anterior o incomplet: valors per defecte, mai un KeyError
        g.setdefault('avisat', False)
        g.setdefault('oficial', False)
        g.setdefault('fonts', {})
        g.setdefault('membres', [{'prot': g.get('prot', []), 'par': g.get('par', []), 'ts': g.get('ts', ara_ts)}])
    info = {f[0]: f for f in FONTS}
    noves = []
    for nom, items in llegides.items():
        if items is None or nom not in info:
            continue
        # font nova, primera execució o font que fins ara sempre havia tornat buida: només aprèn (--diagnosi: no)
        primera = apren and not estat['vistes'].get(nom)
        vistes = estat['vistes'].setdefault(nom, {})
        for gid, titol, enll, d in items:
            ja_vista = gid in vistes
            vistes[gid] = ara_ts               # cada cop que es veu es refresca: mentre sigui al canal, no s'oblida ni torna com a nova
            if ja_vista or primera or d is None:
                continue                       # sense data no se sap si és d'ara: no avisa mai
            ts = d.timestamp()
            if ara_ts - ts > EDAT_MAX_H * 3600 or ts - ara_ts > 3600:
                continue
            c = classifica(titol, oficial=info[nom][2] == 'oficial')
            if not c and alt:
                ca = classifica_alt(titol, oficial=info[nom][2] == 'oficial')
                if ca:
                    noves_alt.append({'tipus': ca[0], 'etiqueta': ca[1], 'prot': sorted(protagonistes(titol)), 'par': sorted(paraules(titol)),
                                      'ts': ts, 'font': nom, 'grup_font': info[nom][3], 'titol': titol, 'enllac': enll})
            if c:
                noves.append({'tipus': c[0], 'etiqueta': c[1], 'prot': sorted(protagonistes(titol)), 'par': sorted(paraules(titol)),
                              'ts': ts, 'font': nom, 'grup_font': info[nom][3], 'oficial': info[nom][2] == 'oficial', 'titol': titol, 'enllac': enll})
    for n in sorted(noves, key=lambda x: x['ts']):
        g = next((g for g in estat['grups'] if mateixa_noticia(g, n)), None)
        if g is None:
            g = {'tipus': n['tipus'], 'etiqueta': n['etiqueta'], 'ts': n['ts'], 'fonts': {}, 'avisat': False, 'oficial': False, 'membres': []}
            estat['grups'].append(g)
        g['fonts'].setdefault(n['grup_font'], [n['font'], n['titol'], n['enllac']])
        g['membres'].append({'prot': n['prot'], 'par': n['par'], 'ts': n['ts']})
        g['oficial'] = g['oficial'] or n['oficial']
    for n in sorted(noves_alt, key=lambda x: x['ts']):     # V1.2: a part; mai es barregen amb els grups del bitcoin
        g = next((g for g in estat['alt_grups'] if mateixa_noticia(g, n)), None)
        if g is None:
            g = {'tipus': n['tipus'], 'etiqueta': n['etiqueta'], 'ts': n['ts'], 'fonts': {}, 'avisat': False, 'oficial': False, 'membres': [], 'abast': 'altres'}
            estat['alt_grups'].append(g)
        g['fonts'].setdefault(n['grup_font'], [n['font'], n['titol'], n['enllac']])
        g['membres'].append({'prot': n['prot'], 'par': n['par'], 'ts': n['ts']})
    # El grup NO es marca «avisat» aquí: ho fa main() quan Telegram l'ha rebut (un avís que falla es torna a provar a la volta següent).
    avisos = [g for g in estat['grups'] if not g['avisat'] and (len(g['fonts']) >= MIN_FONTS or (g['oficial'] and oficial_important(g)))]
    # oblidar el que és vell
    for nom in estat['vistes']:
        estat['vistes'][nom] = {k: t for k, t in estat['vistes'][nom].items() if ara_ts - t < OBLIDA_H * 3600}
    if caducats is not None:                   # V1.1: abans d'oblidar-los, a l'historial
        caducats.extend(g for g in estat['grups'] if ara_ts - g['ts'] >= OBLIDA_H * 3600)
    estat['grups'] = [g for g in estat['grups'] if ara_ts - g['ts'] < OBLIDA_H * 3600]
    if alt:                                    # V1.2: els d'altres criptos, igual (i com a molt MAX_ALT_GRUPS; els més vells, a l'historial)
        vells = [g for g in estat['alt_grups'] if ara_ts - g['ts'] >= OBLIDA_H * 3600]
        joves = sorted((g for g in estat['alt_grups'] if ara_ts - g['ts'] < OBLIDA_H * 3600), key=lambda g: g['ts'])
        if len(joves) > MAX_ALT_GRUPS:
            vells += joves[:len(joves) - MAX_ALT_GRUPS]
            joves = joves[len(joves) - MAX_ALT_GRUPS:]
        if caducats is not None:
            caducats.extend(vells)
        estat['alt_grups'] = joves
    return avisos, estat


def fitxa_historial(g):
    """V1.1: la línia de l'historial d'un grup de notícies (només dades públiques: títols, enllaços i noms de mitjans)."""
    fonts = list((g.get('fonts') or {}).values())
    prot = sorted({p for m in (g.get('membres') or []) for p in (m.get('prot') or [])})
    return {'data': datetime.fromtimestamp(g['ts'], timezone.utc).isoformat(timespec='seconds'), 'tipus': g.get('tipus'),
            'etiqueta': g.get('etiqueta'), 'n_fonts': len(fonts), 'fonts': [f[0] for f in fonts][:8],
            'titols': [f[1] for f in fonts][:5], 'enllacos': [f[2] for f in fonts][:5],
            'oficial': bool(g.get('oficial')), 'avisat': bool(g.get('avisat')), 'protagonistes': prot,
            **({'abast': g['abast']} if g.get('abast') else {})}   # V1.2: només els d'altres criptos porten «abast»


def desa_historial(carpeta, caducats):
    """V1.1: afegeix (mai reescriu) una línia per grup a historial/esdeveniments_<AAAA-MM>.jsonl, segons el mes del grup.
    Torna quantes línies ha escrit; si falla, ho diu i torna 0 (l'historial mai fa caure el vigilant)."""
    try:
        per_mes = {}
        for g in caducats:
            f = fitxa_historial(g)
            per_mes.setdefault(f['data'][:7], []).append(f)
        if not per_mes:
            return 0
        dir_h = os.path.join(carpeta, CARPETA_HISTORIAL)
        os.makedirs(dir_h, exist_ok=True)
        for mes, files in sorted(per_mes.items()):
            with open(os.path.join(dir_h, f'esdeveniments_{mes}.jsonl'), 'a', encoding='utf-8', newline='\n') as fh:
                for f in files:
                    fh.write(json.dumps(f, ensure_ascii=False, separators=(',', ':')) + '\n')
        return sum(len(v) for v in per_mes.values())
    except Exception as e:  # noqa: BLE001
        print(f'[historial] no s\'ha pogut desar ({type(e).__name__}: {e}); el vigilant continua')
        return 0


def _baixa_font(nom, url, tipus):
    """V1.4: si la titular no respon (o un canal ve buit) i té suplent, la suplent."""
    r = _baixa_una(nom, url, tipus)
    if not r and nom in SUPLENTS:
        print(f'[notícies] {nom}: la suplent')
        r = _baixa_una(nom, *SUPLENTS[nom]) or r
    return r


def _baixa_una(nom, url, tipus):
    capc = dict(UA)
    if tipus == 'oficial' and 'sec.gov' in url and os.environ.get('SEC_USER_AGENT'):
        capc['User-Agent'] = os.environ['SEC_USER_AGENT']    # la SEC demana un contacte declarat; sense el secret, potser respon 403
    try:
        r = requests.get(url, headers=capc, timeout=TEMPS_CRIDA)
        if r.status_code != 200:
            print(f'[notícies] {nom}: HTTP {r.status_code}')
            return None
        return llegeix_tme(r.text, tipus == 'tme1') if tipus in ('tme', 'tme1') else llegeix_rss(r.content)
    except Exception as e:
        print(f'[notícies] {nom}: {type(e).__name__}')
        return None


def baixa_noticies():
    return en_paral_lel({nom: (lambda n=nom, u=url, t=tipus: _baixa_font(n, u, t)) for nom, url, tipus, _ in FONTS})


def baixa_rapides():
    return en_paral_lel({nom: (lambda n=nom, u=url, t=tipus: _baixa_una(n, u, t)) for nom, url, tipus, _ in FONTS_RAPIDES})


def urgents_de(estat, ara_ts):
    """Canals ràpids + caiguda de 5 minuts. Si els canals fallen del tot, el preu es mira igual."""
    try:
        ll = baixa_rapides()
        print(f"[canals ràpids] responen {sum(1 for x in ll.values() if x)} de {len(FONTS_RAPIDES)}")
        ent = entrades_alarma(ll, FONTS_RAPIDES)
    except Exception as e:
        print(f'[canals ràpids] ERROR {type(e).__name__}')
        ent = []
    return missatges_urgents(estat, ent, ara_ts)


def entrades_alarma(llegides, llista):
    """{nom: [(id, títol, enllaç, data)]} → [(grup, nom, id, títol, enllaç, ts)]; sense data no compta."""
    grup = {f[0]: f[3] for f in llista}
    return [(grup[nom], nom, gid, t, e, d.timestamp()) for nom, its in llegides.items() if its and nom in grup for gid, t, e, d in its if d is not None]


def text_alarma(fase, g):
    cap = {'sola': '🚨🚨 <b>ALARMA VERMELLA · SENSE CONFIRMAR</b>', 'confirmada': '🚨🚨🚨 <b>ALARMA VERMELLA · CONFIRMADA</b>',
           'desmentida': '🟡 <b>ALARMA: un mitjà ho desmenteix</b>'}[fase]
    fonts = [g['desment']] if fase == 'desmentida' else list(g['fonts'].values())[:4]
    peu = {'sola': 'Només ho diu UN mitjà: pot ser fals o un compte piratejat. Arribarà un segon avís si un altre mitjà ho publica.',
           'confirmada': f"Ho publiquen {len(g['fonts'])} mitjans independents.",
           'desmentida': 'Llegeix-ho abans de fer res.'}[fase]
    return '\n'.join([cap, html.escape(g['que'] + (f" ({' · '.join(g['clau'].split(':')[1:]).upper()})" if ':' in g['clau'] else ''))]
                     + [f'• <a href="{html.escape(e, quote=True)}">{html.escape(t)}</a> ({html.escape(n)})' if e else f'• {html.escape(t)} ({html.escape(n)})' for n, t, e in fonts]
                     + [f'<i>{peu} Només informa.</i>'])


def missatges_urgents(estat, entrades, ara_ts):
    """[(text, funció que el marca com a enviat)] de la caiguda ràpida i de l'alarma vermella. Mai fa caure la resta del vigilant."""
    out = []
    try:
        per = baixa_caiguda(ara_ts)
        print('[caiguda 5 min] ' + (' · '.join(f'{e} {d[0]:+.2f} %' for e, d in per.items() if d) or 'no disponible'))
        c = avalua_caiguda(per, estat.get('caiguda'), ara_ts)
        if c:
            out.append((text_caiguda(c), lambda: estat.__setitem__('caiguda', {'grao': c['grao'], 'ts': ara_ts})))
    except Exception as e:
        print(f'[caiguda] ERROR {type(e).__name__}')
    try:
        if alarma:
            avisos, estat['alarma'] = alarma.processa(estat.get('alarma'), entrades, ara_ts)
            out += [(text_alarma(f, g), (lambda f=f, g=g: alarma.marca(f, g))) for f, g in avisos]
    except Exception as e:
        print(f'[alarma] ERROR {type(e).__name__}')
    return out


def envia_urgents(missatges, simula):
    for m, marca in missatges:
        print('--- URGENT ---\n' + m)
        if not simula and envia(m, False):     # sempre amb so, també de nit
            marca()


def text_noticia(g):
    fonts = list(g['fonts'].values())
    l = [f"{g['etiqueta']} · <b>notícia important</b>"]
    for nom, titol, enll in fonts[:4]:
        l.append(f"• <a href=\"{html.escape(enll, quote=True)}\">{html.escape(titol)}</a> ({html.escape(nom)})" if enll else f"• {html.escape(titol)} ({html.escape(nom)})")
    mes = len(fonts) - 4
    peu = f"Confirmada per {len(fonts)} fonts independents" + (f' (i {mes} més)' if mes > 0 else '')
    if g.get('oficial'):
        peu = 'Font oficial (regulador)' + (f' · {len(fonts)} fonts' if len(fonts) > 1 else '')
    try:
        af = _afecta([f[1] for f in fonts])     # V1.3 (idea 505): mai fa caure l'avís
    except Exception:
        af = []
    if af:
        l.append('Afecta: ' + html.escape(', '.join(af)))
    l.append(f'<i>{peu}. Títols tal com els publiquen; només informa.</i>')
    return '\n'.join(l)


# ------------------------------------------------------------------ Telegram, estat i execució
def envia(text, silenci):
    tk = os.environ.get('TELEGRAM_BOT_BITCOIN') or os.environ.get('TELEGRAM_BOT')
    cid = os.environ.get('TELEGRAM_CHAT_ID')
    if not tk or not cid:
        print('[Telegram] falta el bot o el xat: no s\'envia res')
        return False
    try:
        extra = {'disable_notification': 'true'} if silenci else {}
        api = f'https://api.telegram.org/bot{tk}/sendMessage'
        r = requests.post(api, data={'chat_id': cid, 'text': text, 'parse_mode': 'HTML', 'disable_web_page_preview': 'true', **extra}, timeout=30)
        if r.status_code != 200:
            r = requests.post(api, data={'chat_id': cid, 'text': neteja(text), 'disable_web_page_preview': 'true', **extra}, timeout=30)
        print(f'[Telegram] HTTP {r.status_code}')
        time.sleep(1.0)
        return r.status_code == 200
    except Exception as e:
        print(f'[Telegram] ERROR {type(e).__name__} (el detall es calla perquè podria portar el token)')
        return False


def llegeix_estat(carpeta):
    try:
        with open(os.path.join(carpeta, FITXER_ESTAT), encoding='utf-8') as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except FileNotFoundError:
        return {}
    except Exception as e:
        print(f'[estat] AVÍS: la memòria no es pot llegir ({type(e).__name__}); es comença de nou (les notícies només aprenen)')
        return {}


def desa_estat(carpeta, estat):
    os.makedirs(carpeta, exist_ok=True)
    tmp = os.path.join(carpeta, FITXER_ESTAT + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(estat, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, os.path.join(carpeta, FITXER_ESTAT))


def en_silenci(ara):
    h = ara.astimezone(MADRID).hour
    return h >= 23 or h < 7


def main():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument('--simula', action='store_true')
    ap.add_argument('--estat', default='estat')
    ap.add_argument('--bucle', type=int, default=0, help='V1.6: voltes ràpides d\'un minut després de la volta sencera')
    ap.add_argument('--nomes', choices=['preu', 'noticies'])
    ap.add_argument('--hores', type=float, help='amb --diagnosi: edat màxima de les notícies (per defecte 6)')
    ap.add_argument('--prova-telegram', action='store_true')   # envia també un missatge curt de «en marxa» (per comprovar el bot)
    ap.add_argument('--diagnosi', action='store_true')   # simula sense memòria i sense aprendre: mostra què avisaria de les últimes 6 h
    a = ap.parse_args()
    if os.environ.get('VIGILANT_ACTIU') == '0' and not a.simula:
        print('VIGILANT_ACTIU = 0: no es fa res')
        return 0
    inici = time.monotonic()
    ara = datetime.now(timezone.utc)
    ara_ts = ara.timestamp()
    if a.diagnosi:
        a.simula = True
        global EDAT_MAX_H
        EDAT_MAX_H = a.hores or EDAT_MAX_H
    estat = {} if a.diagnosi else llegeix_estat(a.estat)
    silenci = en_silenci(ara) or os.environ.get('TELEGRAM_SILENCI') == '1'
    print(VERSIO, ara.astimezone(MADRID).strftime('%d.%m.%Y %H:%M'), '(simulació)' if a.simula else '')
    if not a.nomes and not a.diagnosi:         # V1.6: el més urgent, el primer de tot
        envia_urgents(urgents_de(estat, ara_ts), a.simula)
    missatges = []   # (text, funció que desa a la memòria que ja s'ha avisat; només es crida si Telegram l'ha rebut)
    caducats = []    # V1.1: grups que s'obliden en aquesta volta → historial
    if a.nomes != 'noticies':
        per = baixa_moviment(ara_ts)
        ok = {e: d for e, d in per.items() if d}
        print('[preu] ' + ' · '.join(f"{e}: " + ' '.join(f"{k} {d[k]:+.2f} %" if d[k] is not None else f'{k} -' for k in FINESTRA_MIN)
                                     for e, d in ok.items()) if ok else '[preu] cap exchange: no disponible')
        avisos, estat['moviment'] = avalua_moviment(per, estat.get('moviment'))
        mov = estat['moviment']
        missatges += [(text_moviment(x, per), (lambda x=x: mov.__setitem__(x['clau'], x['grao']))) for x in avisos]
    if a.nomes != 'preu':
        llegides = baixa_noticies()
        caigudes = [n for n, v in llegides.items() if v is None]
        if alarma and not a.nomes and not a.diagnosi:       # V1.6: els RSS, també per a l'alarma
            try:
                av, estat['alarma'] = alarma.processa(estat.get('alarma'), entrades_alarma(llegides, FONTS), ara_ts)
                envia_urgents([(text_alarma(f, g), (lambda f=f, g=g: alarma.marca(f, g))) for f, g in av], a.simula)
            except Exception as e:
                print(f'[alarma] ERROR {type(e).__name__}')
        print(f"[notícies] fonts que responen: {len(llegides) - len(caigudes)} de {len(llegides)}" + (f" (caigudes: {', '.join(caigudes)})" if caigudes else ''))
        avisos, estat['noticies'] = processa_noticies(estat.get('noticies'), llegides, ara_ts, apren=not a.diagnosi, caducats=caducats, alt=True)
        missatges += [(text_noticia(g), (lambda g=g: g.__setitem__('avisat', True))) for g in avisos]
        pend = [g for g in estat['noticies']['grups'] if not g['avisat'] and not any(g is x for x in avisos)]
        print(f"[notícies] grups oberts que encara no arriben a {MIN_FONTS} fonts: {len(pend)}")
        if a.diagnosi:
            for g in pend:
                print(f"   · {g['tipus']} ({len(g['fonts'])} f.): " + ' | '.join(f"{v[0]}: {v[1][:90]}" for v in g['fonts'].values()))
    estat['darrera_execucio'] = ara.isoformat(timespec='seconds')
    if a.prova_telegram and not a.simula:
        preus = [d['preu'] for d in (per if a.nomes != 'noticies' else {}).values() if d]
        envia('✅ <b>Vigilant del bitcoin en marxa</b> (prova d\'enviament)\n'
              f"Preu ara: {fmt_usd(statistics.median(preus)) if preus else 'no disponible'}\n"
              'Cada 5 minuts: moviment de ±3 % en 1 h, ±5 % en 3 h o ±8 % en 24 h, i notícies importants amb 3 fonts.', silenci)
    for m, marca in missatges[:MAX_PER_VOLTA]:
        print('--- AVÍS ---\n' + m)
        if not a.simula and envia(m, silenci):
            marca()
    if len(missatges) > MAX_PER_VOLTA:
        print(f'{len(missatges) - MAX_PER_VOLTA} avisos esperen la volta següent (com a molt {MAX_PER_VOLTA} per volta)')
    print(f'{len(missatges)} avisos' + (' (simulació: no s\'envia res ni es desa l\'estat)' if a.simula else ''))
    if not a.simula:
        n_h = desa_historial(a.estat, caducats)          # V1.1: abans de l'estat, al mateix commit de la branca vigilant-estat
        if caducats:
            print(f'[historial] {n_h} de {len(caducats)} grups desats a {CARPETA_HISTORIAL}/')
        desa_estat(a.estat, estat)
    for i in range(1, a.bucle + 1):            # V1.6: voltes ràpides, una cada minut des de l'inici
        time.sleep(max(0, inici + 60 * i - time.monotonic()))
        t = datetime.now(timezone.utc).timestamp()
        print(f'[volta ràpida {i}]')
        envia_urgents(urgents_de(estat, t), a.simula)
        if not a.simula:
            desa_estat(a.estat, estat)
    return 0


if __name__ == '__main__':
    sys.exit(main())
