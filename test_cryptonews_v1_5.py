"""V1.5: crypto.news en lloc de Blockworks, amb el seu canal de Telegram de suplent. Sense xarxa."""
import unittest
from datetime import datetime, timezone
import vigilant_temps_real as V

ARA = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc).timestamp()


def it(gid, titol, hores=1):
    return (gid, titol, 'https://x/' + gid, datetime.fromtimestamp(ARA - hores * 3600, timezone.utc))


class T(unittest.TestCase):
    def test_fonts(self):
        noms = [f[0] for f in V.FONTS]
        self.assertNotIn('Blockworks', noms)
        self.assertEqual((len(noms), len(set(noms)), V.MIN_FONTS), (13, 13, 3))
        self.assertEqual([f[3] for f in V.FONTS].count('cryptodotnews'), 1)      # grup propi, diferent de Cryptonews
        self.assertTrue(all(n in noms for n in V.SUPLENTS))

    def test_suplent(self):
        rss = '<rss><channel><item><title>X</title><link>l</link><pubDate>Sun, 13 Dec 2026 17:56:09 +0000</pubDate></item></channel></rss>'
        tme = '<div data-post="cryptodotnews/1"><div class="tgme_widget_message_text">GameStop sells bitcoin<br/>resum</div><time datetime="2026-12-13T17:56:54+00:00"></time></div>'
        vell = V.requests.get
        try:
            for codi, titol, crides in ((200, 'X', 1), (403, 'GameStop sells bitcoin', 2)):
                cr = []

                def get(u, **k):
                    cr.append(u)
                    c, t = (200, tme) if 't.me' in u else (codi, rss)
                    return type('R', (), {'status_code': c, 'text': t, 'content': t.encode()})()
                V.requests.get = get
                f = [x for x in V.FONTS if x[0] == 'crypto.news'][0]
                self.assertEqual((V._baixa_font(*f[:3])[0][1], len(cr)), (titol, crides))
        finally:
            V.requests.get = vell

    def test_primera_vegada_calla_i_despres_completa(self):
        """Titulars reals del 8-9.12: amb Bitcoin Magazine i Decrypt no hi havia avís; amb crypto.news, sí. El primer cop només aprèn."""
        bm = it('a', 'GameStop (GME) Sells 3,858 Bitcoin, Exits Treasury Strategy at 20% Below Cost', 3)
        de = it('b', 'GameStop Sells $329M in Bitcoin, Exiting the Treasury It Built for $500M', 2)
        cn = it('c', 'GameStop exits Bitcoin treasury after $328.7M sell-off', 1)
        base = {'vistes': {'Bitcoin Magazine': {'x': ARA}, 'Decrypt': {'x': ARA}, 'Blockworks': {'x': ARA}}, 'grups': []}
        av, _ = V.processa_noticies(base, {'Bitcoin Magazine': [bm], 'Decrypt': [de], 'crypto.news': [cn]}, ARA)
        self.assertEqual(av, [])
        base['vistes']['crypto.news'] = {'x': ARA}
        av, _ = V.processa_noticies(base, {'Bitcoin Magazine': [bm], 'Decrypt': [de], 'crypto.news': [cn]}, ARA)
        self.assertEqual([len(g['fonts']) for g in av], [3])


if __name__ == '__main__':
    unittest.main()
