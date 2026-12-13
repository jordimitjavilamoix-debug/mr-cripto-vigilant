# -*- coding: utf-8 -*-
"""Proves de la V1.6 (alarma vermella i caiguda ràpida). Sense xarxa i sense Telegram."""
import json, os, unittest
from datetime import datetime
import alarma
import vigilant_temps_real as v

T = 1_800_000_000
SI = ["Bitcoin hacked: quantum computer breaks ECDSA, Satoshi-era coins stolen", "JUST IN: Quantum computer breaks Bitcoin encryption",
      "BREAKING: Google quantum computer cracks Bitcoin private key", "Bitcoin network halted after critical bug allows double spend",
      "Critical inflation bug found in Bitcoin Core", "Satoshi Nakamoto wallet moves 50 BTC for first time since 2010", "Tether halts redemptions",
      "Binance halts withdrawals", "Coinbase suspends all withdrawals amid solvency fears", "US bans Bitcoin self custody",
      "Coinbase hacked, hackers drain $400 million", "Hackers steal $1.5 billion from Bybit", "Circle halts all USDC redemptions", "U.S. bans Bitcoin",
      "U.S. government confiscates Bitcoin", "Bitcoin network goes down", "Bitcoin's cryptography broken by quantum attack", "Binance halts withdrawals for all users",
      "Binance pauses bitcoin withdrawals", "BREAKING: Bitcoin has been hacked", "Bybit files for Chapter 11 bankruptcy protection", "Coinbase hacked, shares plunge 20%",
      "Bitcoin Core critical vulnerability exploited, coins created from nothing", "Coinbase files for bankruptcy", "Kraken freezes withdrawals after breach",
      "JUST IN: Tether freezes $971 million $USDT linked to suspected Binance hack."]
NO = ["Quantum computer could break Bitcoin by 2030, analyst says", "Quantum computer breaks 6-bit elliptic curve key", "Satoshi-era whale moves 80,000 BTC",
      "Binance suspends withdrawals on Ethereum network for upgrade", "Bitcoin Cash hit by 51% attack", "Is Bitcoin hacked?",
      "Researchers Cut Quantum Resources Needed to Attack Bitcoin and Ethereum by Over 50%", "Google Admits Gemini AI Hacked Three Companies",
      "Mercado Bitcoin Halts Withdrawals After $40 Million Hack", "Bitcoin breaks $100,000 as quantum fears fade", "Binance to resume withdrawals", "Bitcoin goes down 5% as Fed hawkish",
      "BTC goes down again, falls below $58K", "Bitcoin halts rally at $100K", "Bitcoin halts losing streak", "Bitcoin is broken, says Peter Schiff", "Is the Binance hack a hoax?",
      "Binance suspends withdrawals of Pepe token", "Kraken halts withdrawals in Canada", "Bybit suspends withdrawals for UK users", "Binance stops withdrawals for 30 minutes",
      "OKX suspends withdrawals of Tron USDT due to network halt", "Bybit hackers move $100 million in ETH", "Bitcoin ETF inflows halted", "Trump says he will never ban Bitcoin", "US bans crypto donations to political campaigns",
      "EU bans anonymous crypto accounts from 2027", "US confiscates 10,000 BTC from Silk Road hacker", "Circle stock collapses 20% after earnings", "", None]


def e(gf, titol, ts=T, gid='1'):
    return (gf, gf, gid, titol, 'https://x/' + gid, ts)


class Alarma(unittest.TestCase):
    def test_paraules(self):
        for t in SI:
            self.assertIsNotNone(alarma.detecta(t), t)
        for t in NO:
            self.assertIsNone(alarma.detecta(t), t)

    def test_fases(self):
        av, s = alarma.processa(None, [e('a', SI[7])], T + 30)
        self.assertEqual([f for f, _ in av], ['sola']); alarma.marca(*av[0])
        s = json.loads(json.dumps(s))                                        # passa per la memòria
        av, s = alarma.processa(s, [e('a', SI[7]), e('a', 'Binance pauses withdrawals', gid='2')], T + 90)
        self.assertEqual(av, [])                                             # el mateix mitjà no confirma ni repeteix
        av, s = alarma.processa(s, [e('b', 'Binance pauses withdrawals')], T + 150)
        self.assertEqual([f for f, _ in av], ['confirmada']); alarma.marca(*av[0])
        av, s = alarma.processa(s, [e('c', 'Binance freezes withdrawals')], T + 200)
        self.assertEqual(av, [])
        av, s = alarma.processa(s, [e('c', 'Binance denies it was hacked, withdrawals normal', T + 250)], T + 260)
        self.assertEqual([f for f, _ in av], ['desmentida']); alarma.marca(*av[0])
        self.assertEqual(alarma.processa(s, [e('c', 'Binance denies it was hacked, withdrawals normal', T + 250)], T + 320)[0], [])

    def test_no_enviat_es_repeteix(self):
        av, s = alarma.processa(None, [e('a', SI[7])], T + 30)
        self.assertEqual(len(alarma.processa(s, [e('a', SI[7])], T + 90)[0]), 1)

    def test_vella_o_futura(self):
        self.assertEqual(alarma.processa(None, [e('a', SI[7], T - 3 * 3600), e('a', SI[7], T + 3600)], T)[0], [])

    def test_dos_exchanges_dues_alarmes(self):
        self.assertEqual(len(alarma.processa(None, [e('a', 'Binance halts withdrawals'), e('a', 'Kraken halts withdrawals', gid='2')], T)[0]), 2)

    def test_pausa_no_tapa_robatori(self):
        av, s = alarma.processa(None, [e('a', 'Binance halts withdrawals')], T); alarma.marca(*av[0])
        av, s = alarma.processa(s, [e('a', 'Binance hacked for $5 billion', gid='2')], T + 60)
        self.assertEqual([f for f, _ in av], ['sola'])

    def test_pregunta_no_desmenteix(self):
        av, s = alarma.processa(None, [e('a', 'Binance hacked')], T); alarma.marca(*av[0])
        self.assertEqual(alarma.processa(s, [e('b', 'Is the Binance hack a hoax?', T + 60)], T + 90)[0], [])

    def test_text(self):
        for f in ('sola', 'confirmada', 'desmentida'):
            g = {'clau': 'exchange:binance', 'que': 'x', 'fonts': {'a': ['A', '<b>&', 'https://x/"']}, 'desment': ['B', 'fals', '']}
            t = v.text_alarma(f, g)
            self.assertNotIn('<b>&', t.split('\n', 1)[1])


class Caiguda(unittest.TestCase):
    def per(self, *x):
        return {n: (c, 100.0) if c is not None else None for n, c in zip('abcd', x)}

    def test_exchange(self):
        s = [(T - 60 * k, 100 if k >= 5 else 97) for k in range(20)]
        self.assertAlmostEqual(v.caiguda_exchange(s, T + 30)[0], -3)
        self.assertIsNone(v.caiguda_exchange(s, T + 900)); self.assertIsNone(v.caiguda_exchange([], T))

    def test_avis(self):
        self.assertIsNone(v.avalua_caiguda(self.per(-1.9, -1.9, -1.9, -1.9), None, T))
        self.assertIsNone(v.avalua_caiguda(self.per(-30, 0, 0, 0), None, T))            # un exchange boig
        self.assertIsNone(v.avalua_caiguda(self.per(-5, None, None, None), None, T))    # un de sol
        self.assertIsNone(v.avalua_caiguda(self.per(5, 5, 5, 5), None, T))
        a = v.avalua_caiguda(self.per(-2.1, -2.2, -2.3, None), None, T); self.assertEqual(a['grao'], 1); self.assertIn('-2,2 %', v.text_caiguda(a))
        m = {'grao': 1, 'ts': T}
        self.assertIsNone(v.avalua_caiguda(self.per(-3, -3, -3, -3), m, T + 600))
        self.assertEqual(v.avalua_caiguda(self.per(-4.5, -4.5, -4.5, -4.5), m, T + 600)['grao'], 2)
        self.assertIsNotNone(v.avalua_caiguda(self.per(-3, -3, -3, -3), m, T + 4 * 3600))


class Real(unittest.TestCase):
    F = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dades', 'titulars_telegram.jsonl')

    @unittest.skipUnless(os.path.exists(F), 'sense els titulars reals')
    def test_historia(self):
        L = sorted(([c, i, datetime.fromisoformat(d).timestamp(), t] for c, i, d, t in (json.loads(x) for x in __import__('pathlib').Path(self.F).read_text(encoding='utf8').splitlines())), key=lambda x: x[2])
        s, out = None, []
        for c, i, ts, t in L:
            av, s = alarma.processa(s, [(c, c, str(i), t, '', ts)], ts + 60)
            for f, g in av:
                alarma.marca(f, g); out.append((datetime.fromtimestamp(ts).strftime('%d.%m.%y %H:%M'), f, g['clau'], (g['desment'] if f == 'desmentida' else list(g['fonts'].values())[-1])[1][:100]))
        for x in out: print('  ', *x)
        self.assertTrue(any(k.startswith('exchange:binance') and f == 'confirmada' for _, f, k, _ in out))
        self.assertTrue(any(k.startswith('exchange:bybit') and f == 'sola' for _, f, k, _ in out))


if __name__ == '__main__':
    unittest.main()
