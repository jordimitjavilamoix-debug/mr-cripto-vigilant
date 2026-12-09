# -*- coding: utf-8 -*-
"""Proves del vigilant en temps real (V1.0, 6.12.2026). Sense xarxa: dades inventades; no s'envia res.
Ús: python3 -m unittest -v test_vigilant_temps_real
"""
import copy
import json
import os
import shutil
import sys
import unittest
from datetime import datetime, timezone

import vigilant_temps_real as V

ARA = datetime(2026, 12, 6, 22, 0, tzinfo=timezone.utc).timestamp()


def espelmes(preu_ara, preu_1h, preu_3h, preu_24h, ara=ARA):
    """Espelmes de 5 min de les últimes 25 h: preu fix per trams, amb els preus demanats a fa 24 h, 3 h, 1 h i ara."""
    out = []
    for k in range(0, 300):
        t = ara - k * 300
        edat = k * 5
        p = preu_ara if edat < 60 else preu_1h if edat < 180 else preu_3h if edat < 1440 else preu_24h
        out.append((int(t), p))
    return out


def per_exch(**canvis):
    """{exchange: {'preu', '1h', '3h', '24h'}} amb els mateixos canvis per a tots, si no es diu el contrari."""
    base = {'preu': 50000.0, '1h': 0.0, '3h': 0.0, '24h': 0.0}
    base.update(canvis)
    return {e: dict(base) for e in ('Coinbase', 'Kraken', 'Bitstamp', 'Binance')}


def mou(p, est):
    av, est = V.avalua_moviment(p, est)
    for a in av:
        est[a['clau']] = a['grao']      # com main() quan Telegram l'ha rebut
    return av, est


def noti(est, ll, ara=None):
    av, est = V.processa_noticies(est, ll, ara or ARA)
    for g in av:
        g['avisat'] = True              # com main() quan Telegram l'ha rebut
    return av, est


class Moviment(unittest.TestCase):
    def test_canvis_per_finestra(self):
        d = V.canvis_exchange(espelmes(103.0, 100.0, 100.0, 100.0), ARA)
        self.assertAlmostEqual(d['1h'], 3.0, places=6)
        self.assertAlmostEqual(d['24h'], 3.0, places=6)
        d = V.canvis_exchange(espelmes(110.0, 110.0, 105.0, 100.0), ARA)
        self.assertAlmostEqual(d['1h'], 0.0, places=6)
        self.assertAlmostEqual(d['3h'], (110 / 105 - 1) * 100, places=6)
        self.assertAlmostEqual(d['24h'], 10.0, places=6)

    def test_dada_vella_no_compta(self):
        self.assertIsNone(V.canvis_exchange(espelmes(103.0, 100.0, 100.0, 100.0, ara=ARA - 3600), ARA))

    def test_forat_a_la_serie(self):
        e = [x for x in espelmes(103.0, 100.0, 100.0, 100.0) if not (ARA - 1440 * 60 - 3600 <= x[0] <= ARA - 1440 * 60 + 3600)]
        d = V.canvis_exchange(e, ARA)
        self.assertIsNotNone(d['1h'])
        self.assertIsNone(d['24h'])        # no hi ha espelma a ±15 min de fa 24 h

    def test_llindars_d_en_jordi(self):
        self.assertEqual(V.LLINDAR, {'1h': 3.0, '3h': 5.0, '24h': 8.0})

    def test_avisa_un_cop_i_graons(self):
        av, est = mou(per_exch(**{'1h': 3.4}), {})
        self.assertEqual([(a['finestra'], a['direccio'], a['grao']) for a in av], [('1h', 'amunt', 1)])
        av, est = mou(per_exch(**{'1h': 4.0}), est)
        self.assertEqual(av, [])           # el mateix moviment: no es repeteix
        av, est = mou(per_exch(**{'1h': 6.2}), est)
        self.assertEqual([a['grao'] for a in av], [2])     # el doble del llindar: torna a avisar
        av, est = mou(per_exch(**{'1h': 2.5}), est)
        self.assertEqual(av, [])           # per sobre del 60 % del llindar: encara no es rearma
        av, est = mou(per_exch(**{'1h': 1.0}), est)
        av, est = mou(per_exch(**{'1h': 3.1}), est)
        self.assertEqual([a['grao'] for a in av], [1])     # s'ha calmat i torna: avís nou

    def test_avall_i_finestres(self):
        av, _ = V.avalua_moviment(per_exch(**{'3h': -5.5, '24h': -8.2}), {})
        self.assertEqual(sorted((a['finestra'], a['direccio']) for a in av), [('24h', 'avall'), ('3h', 'avall')])
        av, _ = V.avalua_moviment(per_exch(**{'3h': -4.9, '24h': -7.9}), {})
        self.assertEqual(av, [])

    def test_un_sol_exchange_boig_no_avisa(self):
        p = per_exch()
        p['Kraken']['1h'] = 12.0
        av, _ = V.avalua_moviment(p, {})
        self.assertEqual(av, [])

    def test_menys_de_2_exchanges_no_disponible(self):
        p = {'Coinbase': {'preu': 1.0, '1h': 9.0, '3h': 9.0, '24h': 9.0}, 'Kraken': None, 'Bitstamp': None, 'Binance': None}
        av, est = V.avalua_moviment(p, {'1h_amunt': 1})
        self.assertEqual(av, [])
        self.assertEqual(est, {'1h_amunt': 1})   # la memòria no es toca

    def test_dos_de_quatre_amb_mediana(self):
        p = per_exch(**{'1h': 3.5})
        p['Kraken']['1h'] = 0.0
        p['Binance']['1h'] = 0.0
        av, _ = V.avalua_moviment(p, {})
        self.assertEqual(av, [])           # mediana 1,75 %: no

    def test_text(self):
        p = per_exch(**{'3h': -5.46})
        av, _ = V.avalua_moviment(p, {})
        t = V.text_moviment(av[0], p)
        self.assertIn('BITCOIN -5,5 % en 3 hores', t)
        self.assertIn('50.000 $', t)


def item(gid, titol, hores=0.5):
    return (gid, titol, 'https://exemple.cat/' + gid, datetime.fromtimestamp(ARA - hores * 3600, timezone.utc))


class Noticies(unittest.TestCase):
    def test_classifica(self):
        self.assertEqual(V.classifica('Spot Bitcoin ETFs see record $1.2B outflows')[0], 'etf')
        self.assertEqual(V.classifica('Crypto exchange Bybit hacked, $1.4B in ETH stolen')[0], 'robatori')
        self.assertEqual(V.classifica('SEC sues Binance over unregistered securities')[0], 'regulador')
        self.assertEqual(V.classifica('Fed cuts interest rates by 50 basis points, bitcoin jumps')[0], 'macro')
        self.assertEqual(V.classifica('Strategy buys 10,000 BTC for $950 million')[0], 'gran_tenidor')
        self.assertEqual(V.classifica('USDe loses peg as stablecoin market shakes')[0], 'estable')
        self.assertIsNone(V.classifica('Bitcoin price prediction: BTC could hit $200K'))
        self.assertIsNone(V.classifica('Solana announces partnership with Visa'))
        self.assertIsNone(V.classifica('Apple unveils new iPhone'))
        self.assertIsNone(V.classifica('Inflation worries weigh on bitcoin'))   # «inflation» sola, massa genèrica
        self.assertIsNone(V.classifica('SEC charges investment adviser with cherry-picking', oficial=True))   # no toca cripto
        self.assertIsNotNone(V.classifica('SEC approves rule for crypto asset custody', oficial=True))

    def test_primera_execucio_apren(self):
        ll = {'Cointelegraph': [item('a', 'SEC sues Binance over securities')], 'Decrypt': [item('b', 'SEC sues Binance in court')],
              'The Block': [item('c', 'SEC sues Binance, CZ')]}
        av, est = V.processa_noticies({}, ll, ARA)
        self.assertEqual(av, [])
        self.assertEqual(est['grups'], [])

    def _estat_inicial(self):
        noms = ['Cointelegraph', 'Decrypt', 'The Block', 'Bitcoinist', 'NewsBTC', 'SEC', 'CryptoSlate']
        _, est = V.processa_noticies({}, {n: [item('vella-' + n, 'old', hores=1)] for n in noms}, ARA)
        return est

    def test_tres_fonts_avisa_un_cop(self):
        est = self._estat_inicial()
        av, est = noti(est, {'Cointelegraph': [item('a', 'SEC sues Binance over unregistered securities')],
                                            'Decrypt': [item('b', 'SEC sues Binance and CZ in federal court')]}, ARA)
        self.assertEqual(av, [])           # 2 fonts: encara no
        av, est = noti(est, {'The Block': [item('c', 'Binance sued by SEC over securities violations')]}, ARA)
        self.assertEqual(len(av), 1)
        self.assertEqual(len(av[0]['fonts']), 3)
        av, est = noti(est, {'CryptoSlate': [item('d', 'SEC sues Binance: what it means')]}, ARA)
        self.assertEqual(av, [])           # ja avisada

    def test_mateix_grup_compta_un(self):
        est = self._estat_inicial()
        av, est = noti(est, {'Bitcoinist': [item('a', 'Spot Bitcoin ETFs record $1B outflows from BlackRock IBIT')],
                                            'NewsBTC': [item('b', 'Bitcoin ETFs see $1B outflows, BlackRock IBIT leads')],
                                            'Decrypt': [item('c', 'BlackRock IBIT leads $1B bitcoin ETF outflows')]}, ARA)
        self.assertEqual(av, [])           # Bitcoinist i NewsBTC són del mateix grup: 2 fonts independents

    def test_noticia_vella_no_avisa(self):
        est = self._estat_inicial()
        ll = {n: [item(n, 'SEC sues Binance over unregistered securities', hores=8)] for n in ('Cointelegraph', 'Decrypt', 'The Block')}
        av, _ = V.processa_noticies(est, ll, ARA)
        self.assertEqual(av, [])

    def test_noticies_diferents_no_s_agrupen(self):
        est = self._estat_inicial()
        ll = {'Cointelegraph': [item('a', 'SEC sues Binance over unregistered securities')],
              'Decrypt': [item('b', 'Bybit hacked for $1.4 billion in crypto')],
              'The Block': [item('c', 'Spot bitcoin ETF outflows hit record')]}
        av, est = noti(est, ll, ARA)
        self.assertEqual(av, [])
        self.assertEqual(len(est['grups']), 3)

    def test_regulador_oficial(self):
        est = self._estat_inicial()
        av, est = noti(est, {'SEC': [item('s1', 'SEC Approves Generic Listing Standards for Crypto ETPs')]}, ARA)
        self.assertEqual(len(av), 1)       # font primària i toca el mercat: avisa sola
        av, est = noti(est, {'SEC': [item('s2', 'SEC Charges Eight Entities in Fake Crypto Trading Platform Scheme')]}, ARA)
        self.assertEqual(av, [])           # frau rutinari: espera 3 fonts

    def test_memoria_oblida(self):
        est = self._estat_inicial()
        _, est = V.processa_noticies(est, {'Decrypt': [item('x', 'Bybit hacked for $1.4 billion in crypto')]}, ARA)
        _, est = V.processa_noticies(est, {}, ARA + 4 * 86400)
        self.assertEqual(est['grups'], [])
        self.assertEqual(est['vistes']['Decrypt'], {})

    def test_llegeix_rss_i_tme(self):
        rss = b'<?xml version="1.0"?><rss><channel><item><title>Bitcoin ETF &amp; more</title><link>https://x/1</link><guid>g1</guid><pubDate>Sun, 06 Dec 2026 21:30:00 +0000</pubDate></item></channel></rss>'
        r = V.llegeix_rss(rss)
        self.assertEqual(r[0][:3], ('g1', 'Bitcoin ETF & more', 'https://x/1'))
        self.assertEqual(r[0][3].isoformat(), '2026-12-06T21:30:00+00:00')
        tme = '<div class="tgme_widget_message" data-post="WatcherGuru/123"><div class="tgme_widget_message_text js-message_text">JUST IN: Bitcoin ETFs see $1B outflows</div><a><time datetime="2026-12-06T21:00:00+00:00"></time></a></div>'
        t = V.llegeix_tme(tme)
        self.assertEqual(t[0][0], 'WatcherGuru/123')
        self.assertIn('Bitcoin ETFs', t[0][1])

    def test_text_noticia(self):
        g = {'etiqueta': '📈 ETF del bitcoin', 'oficial': False,
             'fonts': {'a': ['Decrypt', 'ETF <outflows>', 'https://x/1'], 'b': ['The Block', 'ETF outflows', ''], 'c': ['Cryptonews', 'ETF', 'https://x/3']}}
        t = V.text_noticia(g)
        self.assertIn('&lt;outflows&gt;', t)
        self.assertIn('3 fonts independents', t)


class Revisio1(unittest.TestCase):
    """Els 7 errors de la revisió independent del 6.12.2026."""

    def test_1_dos_exchanges_un_boig_no_infla_el_grao(self):
        p = {'Coinbase': {'preu': 1, '1h': 30.0, '3h': 0, '24h': 0}, 'Kraken': {'preu': 1, '1h': 3.1, '3h': 0, '24h': 0}, 'Bitstamp': None, 'Binance': None}
        av, est = mou(p, {})
        self.assertEqual([a['grao'] for a in av], [1])
        self.assertAlmostEqual(av[0]['canvi'], 3.1)
        p = per_exch(**{'1h': 6.5})
        p['Kraken']['1h'] = 3.2
        p['Binance']['1h'] = 3.3
        av, _ = mou(p, {})
        self.assertEqual([a['grao'] for a in av], [1])     # mediana 4,9 · el graó 2 només el passen 2 de 4... sí, 2: Coinbase i Bitstamp
        p['Bitstamp']['1h'] = 3.0
        av, _ = mou(p, {})
        self.assertEqual([a['grao'] for a in av], [1])

    def test_2_sense_data_no_avisa_i_no_torna(self):
        est = Noticies()._estat_inicial()
        sense = ('s1', 'SEC Approves Generic Listing Standards for Crypto ETPs', 'https://x', None)
        av, est = noti(est, {'SEC': [sense]})
        self.assertEqual(av, [])
        av, est = noti(est, {'SEC': [sense]}, ARA + 4 * 86400)
        self.assertEqual(av, [])
        self.assertIn('s1', est['vistes']['SEC'])          # es refresca: no s'oblida mentre sigui al canal

    def test_3_si_telegram_falla_es_torna_a_provar(self):
        av, est = V.avalua_moviment(per_exch(**{'1h': 3.4}), {})   # cap marca: Telegram ha fallat
        av2, _ = V.avalua_moviment(per_exch(**{'1h': 3.4}), est)
        self.assertEqual(len(av2), 1)
        est_n = Noticies()._estat_inicial()
        ll = {n: [item(n, 'SEC sues Binance over unregistered securities')] for n in ('Cointelegraph', 'Decrypt', 'The Block')}
        av, est_n = V.processa_noticies(est_n, ll, ARA)
        self.assertEqual(len(av), 1)
        av, est_n = V.processa_noticies(est_n, {}, ARA + 300)
        self.assertEqual(len(av), 1)                         # no s'havia marcat: torna

    def test_4_un_grup_no_s_empassa_historia_diferent(self):
        est = Noticies()._estat_inicial()
        _, est = noti(est, {'Cointelegraph': [item('a', 'SEC sues Binance over unregistered securities')]})
        _, est = noti(est, {'Decrypt': [item('b', 'SEC sues Binance and Kraken in federal court')]})
        _, est = noti(est, {'The Block': [item('c', 'Coinbase wins dismissal as judge rejects SEC lawsuit against Coinbase')]})
        self.assertEqual(len(est['grups']), 2)

    def test_5_font_buida_al_principi_apren(self):
        _, est = V.processa_noticies({}, {'Cointelegraph': []}, ARA)     # Cointelegraph va tornar [] a la primera
        ll = {'Cointelegraph': [item('a', 'SEC sues Binance over unregistered securities')]}
        av, est = noti(est, ll)
        self.assertEqual(est['grups'], [])                   # aprèn, no compta

    def test_7_tme_missatge_sense_text(self):
        tme = ('<div class="tgme_widget_message" data-post="W/1"><a class="photo"></a><time datetime="2026-12-06T20:00:00+00:00"></time></div>'
               '<div class="tgme_widget_message" data-post="W/2"><div class="tgme_widget_message_text js-message_text">Bitcoin ETFs outflows</div>'
               '<time datetime="2026-12-06T21:00:00+00:00"></time></div>')
        t = V.llegeix_tme(tme)
        self.assertEqual([x[0] for x in t], ['W/2'])
        self.assertEqual(t[0][3].isoformat(), '2026-12-06T21:00:00+00:00')

    def test_estat_antic_sense_claus(self):
        est = {'vistes': {'Decrypt': {}}, 'grups': [{'tipus': 'etf', 'etiqueta': 'x', 'prot': [], 'par': ['etf'], 'ts': ARA, 'fonts': {'decrypt': ['Decrypt', 't', '']}}]}
        av, est = V.processa_noticies(est, {}, ARA)
        self.assertFalse(est['grups'][0]['avisat'])


class Silenci(unittest.TestCase):
    def test_silenci_nit(self):
        self.assertTrue(V.en_silenci(datetime(2026, 12, 6, 22, 30, tzinfo=timezone.utc)))    # 23:30 a Madrid
        self.assertFalse(V.en_silenci(datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)))


class Historial(unittest.TestCase):
    """V1.1 (idea 406 pas 1, protocol 26e87de9): els grups que s'obliden van a l'historial. Fitxers de prova al costat d'aquest fitxer (mai a C:)."""
    CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_prova_historial')

    def setUp(self):
        shutil.rmtree(self.CARPETA, ignore_errors=True)

    def tearDown(self):
        shutil.rmtree(self.CARPETA, ignore_errors=True)

    def _amb_grup(self):
        est = Noticies._estat_inicial(self)
        _, est = V.processa_noticies(est, {'Decrypt': [item('x', 'Bybit hacked for $1.4 billion in crypto')]}, ARA)
        self.assertEqual(len(est['grups']), 1)
        return est

    def test_caducat_amb_l_estat_final(self):
        est = self._amb_grup()
        ara1 = ARA + 3600                     # una 2a font s'hi afegeix dins de la finestra del grup (FINESTRA_GRUP_H)
        nou = ('y', 'Bybit hacked for $1.4 billion in crypto', 'https://exemple.cat/y', datetime.fromtimestamp(ara1 - 600, timezone.utc))
        _, est = V.processa_noticies(est, {'Cointelegraph': [nou]}, ara1)
        self.assertEqual(len(est['grups']), 1)
        cad = []
        _, est2 = V.processa_noticies(est, {}, ARA + V.OBLIDA_H * 3600, caducats=cad)
        self.assertEqual(len(cad), 1)
        self.assertEqual(len(cad[0]['membres']), 2)                  # surt amb l'estat final: els 2 membres i les 2 fonts
        self.assertEqual(len(cad[0]['fonts']), 2)
        self.assertEqual(est2['grups'], [])

    def test_grup_jove_no_surt(self):
        cad = []
        V.processa_noticies(self._amb_grup(), {}, ARA + 3600, caducats=cad)
        self.assertEqual(cad, [])

    def test_sense_parametre_igual_que_la_v1_0(self):
        est = self._amb_grup()
        ll = {'Cointelegraph': [item('z', 'SEC sues Binance over unregistered securities')]}
        for t in (ARA + 3600, ARA + V.OBLIDA_H * 3600 + 60):
            a1, e1 = V.processa_noticies(copy.deepcopy(est), copy.deepcopy(ll), t)
            a2, e2 = V.processa_noticies(copy.deepcopy(est), copy.deepcopy(ll), t, caducats=[])
            self.assertEqual((a1, e1), (a2, e2))

    def test_fitxa_i_fitxers_per_mes_i_s_hi_afegeix(self):
        g1 = {'tipus': 'robatori', 'etiqueta': '🚨 Robatori o atac', 'ts': datetime(2026, 11, 30, 23, 0, tzinfo=timezone.utc).timestamp(),
              'fonts': {'decrypt': ['Decrypt', 'Bybit hacked', 'https://d/1'], 'theblock': ['The Block', 'Bybit exploit', 'https://b/1']},
              'avisat': False, 'oficial': False, 'membres': [{'prot': ['bybit'], 'par': [], 'ts': 0}, {'prot': ['bybit', 'lazarus'], 'par': [], 'ts': 0}]}
        g2 = dict(g1, ts=datetime(2026, 12, 1, 1, 0, tzinfo=timezone.utc).timestamp(), avisat=True)
        self.assertEqual(V.desa_historial(self.CARPETA, [g1, g2]), 2)
        self.assertEqual(V.desa_historial(self.CARPETA, [g2]), 1)            # s'hi afegeix, no es reescriu
        h = os.path.join(self.CARPETA, V.CARPETA_HISTORIAL)
        self.assertEqual(sorted(os.listdir(h)), ['esdeveniments_2026-11.jsonl', 'esdeveniments_2026-12.jsonl'])
        with open(os.path.join(h, 'esdeveniments_2026-12.jsonl'), encoding='utf-8') as fh:
            linies = [json.loads(x) for x in fh]
        self.assertEqual(len(linies), 2)
        f = linies[0]
        self.assertEqual((f['data'], f['tipus'], f['n_fonts'], f['fonts'], f['avisat'], f['protagonistes']),
                         ('2026-12-01T01:00:00+00:00', 'robatori', 2, ['Decrypt', 'The Block'], True, ['bybit', 'lazarus']))
        self.assertEqual(f['enllacos'], ['https://d/1', 'https://b/1'])
        self.assertEqual(V.desa_historial(self.CARPETA, []), 0)

    def test_un_error_d_escriptura_no_fa_caure_res(self):
        os.makedirs(self.CARPETA)
        with open(os.path.join(self.CARPETA, V.CARPETA_HISTORIAL), 'w') as fh:   # un fitxer on hauria d'anar la carpeta
            fh.write('x')
        g = {'tipus': 'etf', 'etiqueta': 'x', 'ts': ARA, 'fonts': {}, 'membres': []}
        self.assertEqual(V.desa_historial(self.CARPETA, [g]), 0)

    def _main(self, *args):
        est = self._amb_grup()
        os.makedirs(self.CARPETA, exist_ok=True)
        V.desa_estat(self.CARPETA, {'noticies': est})
        vell = (V.baixa_noticies, V.baixa_moviment, sys.argv, V.datetime)
        ara_ts = ARA + V.OBLIDA_H * 3600 + 60

        class _Data(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.fromtimestamp(ara_ts, tz or timezone.utc)
        try:
            V.baixa_noticies = lambda *a, **k: {}
            V.baixa_moviment = lambda *a, **k: {}
            V.datetime = _Data
            sys.argv = ['vigilant_temps_real.py', '--estat', self.CARPETA] + list(args)
            V.main()
        finally:
            V.baixa_noticies, V.baixa_moviment, sys.argv, V.datetime = vell
        return V.llegeix_estat(self.CARPETA)

    def test_main_desa_l_historial_i_oblida_el_grup(self):
        est = self._main()
        self.assertEqual(est['noticies']['grups'], [])
        h = os.path.join(self.CARPETA, V.CARPETA_HISTORIAL)
        self.assertEqual(len(os.listdir(h)), 1)

    def test_simula_no_escriu_historial(self):
        self._main('--simula')
        self.assertFalse(os.path.exists(os.path.join(self.CARPETA, V.CARPETA_HISTORIAL)))


if __name__ == '__main__':
    unittest.main()
