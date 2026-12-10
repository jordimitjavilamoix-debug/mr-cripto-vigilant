# -*- coding: utf-8 -*-
"""Proves sense xarxa de afecta.py (idea 505): «Afecta: TICKER» amb les regles dels homònims. Cap fitxer escrit."""
import json
import os
import unittest

import afecta as A

AF = A.Afecta()


def s(t):
    return A.afecta([t])


class Afecta(unittest.TestCase):
    def test_basics(self):
        self.assertEqual(s('Strategy buys 10,000 BTC for $950 million'), ['BTC'])
        self.assertEqual(s('SEC sues Ripple over XRP sales'), ['XRP'])
        self.assertEqual(s('Solana ETF approved, SOL jumps'), ['SOL'])
        self.assertEqual(s('Apple unveils new iPhone'), [])

    def test_homonims_noms(self):
        self.assertEqual(s('Bitcoin Cash miners vote on upgrade'), ['BCH'])             # Bitcoin dins Bitcoin Cash
        self.assertEqual(s('Ethereum Classic (ETC) hit by 51% attack'), ['ETC'])        # ni ETH pel nom
        self.assertEqual(s('Bitcoin consolidates near $47K'), ['BTC'])                   # «near» no és NEAR
        self.assertIn('NEAR', s('Near Protocol hit by exploit'))
        self.assertEqual(s('Fed holds rates as quant funds rebalance'), [])              # «quant» no és QNT
        self.assertEqual(s('Falcon Heavy launch delayed'), [])
        self.assertEqual(s('Yield curve inverts again'), [])
        self.assertIn('CRV', s('Curve exploit drains $200M'))
        self.assertIn('AAVE', s('Exploit in Aave drains $30M'))

    def test_homonims_tickers(self):
        self.assertEqual(s('SPX hits record as Nasdaq rallies'), [])                     # l'índex S&P 500
        self.assertEqual(s('The sole buyer of gold'), [])
        self.assertEqual(s('SENT TO MET CHIP LIT BAT TAG'), [])                           # titular en majúscules
        self.assertEqual(s('DOGE department cuts 500 jobs'), [])
        self.assertEqual(s('DOGE jumps 10% as memecoins rally'), ['DOGE'])
        self.assertEqual(s('BREAKING: $SOL ETF APPROVED BY SEC'), ['SOL'])

    def test_revisio_7b(self):
        self.assertEqual(s('BREAKING: BTC HITS NEW ATH'), ['BTC'])                      # M4: les grans, també en majúscules
        self.assertIn('DOGE', s('DOGE leads memecoin rally'))                            # M3
        for t in ('Attack on Sky News website', 'Data breach at retailer', 'Hack of Safe-deposit boxes in London', 'Hackers hack on Sky News again'):
            self.assertEqual([x for x in s(t) if x in ('SKY', 'SAFE', 'DATA')], [], t)   # M1

    def test_no_criptos_tokenitzades(self):
        self.assertEqual(s('Nvidia Shares Plunge as Secret China Deal Surfaces'), [])
        self.assertEqual(s('Tesla stock slides after SpaceX merger talks collapse'), [])
        d = json.load(open(A.FITXER, encoding='utf-8'))
        self.assertFalse([c['s'] for c in d['criptos'] if 'xStock' in json.dumps(c) or 'bStocks' in json.dumps(c)])

    def test_revisio_v1_3(self):
        # MITJÀ 1: sigles entre parèntesis que no són la cripto
        for t in ('OpenSea sells non-fungible tokens (NFT) at a loss', 'ZK proofs explained', 'S&P 500 (SPX) closes higher',
                  'Oil giant BP (BP) posts profit', 'S&P 500 ($SPX) closes higher'):
            self.assertEqual(s(t), [], t)
        # MITJÀ 2: TRUMP només amb el $
        self.assertEqual(s('TRUMP TARIFFS HIT MARKETS'), [])
        self.assertEqual(s('Trump signs crypto order'), [])
        self.assertEqual(s('$TRUMP memecoin unlock looms'), ['TRUMP'])
        # MITJÀ 3: noms massa corrents fora
        for t in ('Stable coin issuers face new rules', 'Cash Money Records signs artist', 'Sun Exchange raises funds', 'Near Finance launches'):
            self.assertEqual(s(t), [], t)
        # MENOR: àlies públics i noms amb paraula de projecte
        self.assertEqual(s('SEC drops Ripple case'), ['XRP'])
        self.assertEqual(s('Polygon upgrade goes live'), ['POL'])
        self.assertEqual(s('Hyperliquid volume hits record'), ['HYPE'])
        for nom, tk in (('Avalanche', 'AVAX'), ('Stellar', 'XLM'), ('Sui', 'SUI')):
            self.assertIn(tk, s(nom + ' network outage halts blocks'), nom)
        # MENOR: cap fons tokenitzat al fitxer
        d = json.load(open(A.FITXER, encoding='utf-8'))
        self.assertFalse({'BUIDL', 'JAAA', 'SAFO', 'NOPAL'} & {c['s'] for c in d['criptos']})

    def test_revisio_2_v1_3(self):
        for t in ('Augmented reality (AR) glasses sell out', 'Mexico (MX) raises rates', 'Chevron (CVX) beats estimates',
                  'Spain (ESP) bond yields fall', 'Cash App (CASH) adds feature', 'BTW, markets are quiet'):
            self.assertEqual(s(t), [], t)
        self.assertEqual(s('Ether falls below $3,000'), ['ETH'])
        self.assertEqual(s('Binance Coin hits record'), ['BNB'])
        import time
        t0 = time.time()
        self.assertEqual(s('Bitcoin ' + 'x' * 240000), ['BTC'])                          # titular patològic, ràpid
        self.assertLess(time.time() - t0, 2)

    def test_grup_i_maxim(self):
        self.assertEqual(A.afecta(['SEC sues Binance; BNB drops', 'Binance sued by SEC, BNB slides', 'SEC vs Binance: ETH unaffected']), ['BNB', 'ETH'])
        self.assertLessEqual(len(A.afecta(['BTC ETH SOL XRP ADA DOT LTC news roundup today'])), A.MAX_AFECTA)

    def test_mai_falla(self):
        vell, A._AF, A.FITXER = A.FITXER, None, os.path.join(os.path.dirname(A.FITXER), 'no_existeix.json')
        try:
            self.assertEqual(A.afecta(['Bitcoin jumps']), [])
        finally:
            A.FITXER, A._AF = vell, None
        self.assertEqual(A.afecta(None), [])
        self.assertEqual(A.afecta([None, '']), [])

    def test_cap_llista_privada(self):
        d = json.load(open(A.FITXER, encoding='utf-8'))
        self.assertIn('PÚBLIC', d['que_es'])
        self.assertLessEqual(max(c['rang'] for c in d['criptos']), 300)          # només el rànquing públic de capitalització
        txt = open(A.FITXER, encoding='utf-8').read().lower()
        for paraula in ('jordi', 'cartera', 'paper money', 'calaix'):
            self.assertNotIn(paraula, txt.replace('cap cartera', ''))


if __name__ == '__main__':
    unittest.main()
