"""V1.4: CoinDesk pel canal oficial de Telegram, amb el RSS de suplent. Sense xarxa."""
import unittest
import vigilant_temps_real as V

H = ('<div data-post="CoinDeskGlobal/1"><div class="tgme_widget_message_text js">%s</div><time datetime="2026-12-13T17:56:54+00:00"></time></div>')


class T(unittest.TestCase):
    def setUp(self):
        self.v = V.requests.get
        self.cr = []

    def tearDown(self):
        V.requests.get = self.v

    def posa(self, resp):
        def get(u, **k):
            self.cr.append(u)
            c, t = resp['t.me' if 't.me' in u else 'rss']
            return type('R', (), {'status_code': c, 'text': t, 'content': t.encode()})()
        V.requests.get = get

    def f(self):
        return V._baixa_font(*[x for x in V.FONTS if x[0] == 'CoinDesk'][0][:3])

    def test_nomes_el_titular(self):
        self.posa({'t.me': (200, H % '<b>SEC sues Binance</b><br/><br/>It could take years.')})
        self.assertEqual(self.f()[0][1], 'SEC sues Binance')
        self.assertEqual(len(self.cr), 1)
        self.assertEqual(V.llegeix_tme(H % 'A<br/>B')[0][1], 'A B')           # Watcher.Guru, com sempre

    def test_suplent(self):
        rss = '<rss><channel><item><title>X</title><link>l</link><pubDate>Sun, 13 Dec 2026 17:56:09 +0000</pubDate></item></channel></rss>'
        for c, t in ((429, ''), (200, '<html></html>')):
            self.cr = []
            self.posa({'t.me': (c, t), 'rss': (200, rss)})
            self.assertEqual((self.f()[0][1], len(self.cr)), ('X', 2))
        self.posa({'t.me': (500, ''), 'rss': (429, '')})
        self.assertIsNone(self.f())

    def test_una_sola_font(self):
        self.assertEqual([x[3] for x in V.FONTS].count('coindesk'), 1)
        self.assertEqual((len(V.FONTS), V.MIN_FONTS), (13, 3))


if __name__ == '__main__':
    unittest.main()
