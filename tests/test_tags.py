import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
import update as u

C = [("日本腦炎病例增加", "zh", []), ("尼日利亞霍亂", "zh", ["NG"]), ("美軍空襲伊朗", "zh", ["US", "IR"]), ("印度洋演習", "zh", []),
     ("Guinea-Bissau reports cholera", "en", ["GW"]), ("Heavy rain in Indiana", "en", []), ("tell us more", "en", []),
     ("US strikes Iran", "en", ["US", "IR"]), ("Удары по Украине", "ru", ["UA"]), ("Росія атакувала Київ", "uk", ["RU", "UA"]),
     ("غارات إسرائيلية على غزة", "ar", ["IL", "PS"]), ("북한 미사일 발사", "ko", ["KP"]), ("인도주의 지원", "ko", []),
     ("цены на газ", "ru", []), ("北朝鮮がミサイル発射", "ja", ["KP"]), ("Guerre en Ukraine", "fr", ["UA"]),
     ("Nipah virus infection-India", "en", ["IN"]), ("Mpox clade Ia-Germany", "en", ["DE"]), ("南スーダンで戦闘", "ja", ["SS"])]
C += [("新疆 MERS 三病例", "zh", ["CN"]), ("印度泰倫加納州立百病毒", "zh", ["IN"]), ("В Китае зарегистрированы", "ru", ["CN"]),
      ("RD Congo: ébola", "es", ["CD"]), ("грузы доставлены", "ru", [])]
D = [("中國新疆新增3例MERS確診", "zh", ["mers"]), ("鳥インフルエンザ 確認", "ja", ["avian"]), ("Masern in Berlin", "de", ["measles"]), ("H5N1 bird flu", "en", ["avian"]),
     ("вспышка холеры", "ru", ["cholera"]), ("Middle East respiratory syndrome (MERS) - China", "en", ["mers"])]
W = [("US, China agree to extend trade truce", "en", []), ("heart attack study", "en", []), ("trade war", "en", []), ("ロシア軍がミサイル攻撃", "ja", ["missile", "strike"]),
     ("共機擾台", "zh", ["drill"]), ("Drohnenangriff auf Kiew", "de", ["missile"])]


def test_all():
    for f, rows in ((u.tag_country, C), (u.tag_disease, D), (u.tag_war, W)):
        for t, l, want in rows:
            assert f(t, l) == want, (t, f(t, l), want)


def test_level():
    assert [u.level_of(x) for x in ("第一級:注意(Watch)", "第二級:警示(Alert)", "第三級:警告(Warning)", "")] == [1, 2, 3, 0]


def test_state():
    for url, want in (("https://www.presstv.co.uk/a", "IR"), ("https://arabic.news.cn/a", "CN"), ("https://russian.rt.com/a", "RU"),
                      ("https://sputniknews.jp/a", "RU"), ("https://sputnikglobe.com/a", "RU"), ("https://www.aljazeera.com/a", "QA"),
                      ("https://www.start.com/a", None), ("https://finance.sina.com.cn/a", None), ("https://breakingnews.cnn.com/", None)):
        assert u.state_of(url) == want, url


def test_summary():
    import summarize as z
    T = [("질병청, 메르스 발생 중국 신장 중점검역지역 지정", "ko", "The disease agency lists China's Xinjiang as a priority area over syphilis.", 0),
         ("질병청, 메르스 발생 중국 신장 중점검역지역 지정", "ko", "The disease agency lists China's Xinjiang as a priority quarantine area over MERS.", 1),
         ("EUA e China prorrogam trégua comercial", "pt", "The EU and China extend their trade truce.", 0),
         ("EUA e China prorrogam trégua comercial", "pt", "The US and China extend their trade truce.", 1),
         ("Cerca de 95% dos idosos estão com vacina da covid atrasada", "pt", "About 90% of older people are overdue for a Covid vaccine.", 0),
         ("Cerca de 95% dos idosos estão com vacina da covid atrasada", "pt", "About 95% of older people are overdue for a Covid vaccine.", 1),
         ("Dow Jones supera los 50.200 puntos", "es", "The Dow Jones passes 52,000 points.", 0),
         ("Dow Jones supera los 50.200 puntos", "es", "The Dow Jones passes 50,200 points.", 1),
         ("トランプ大統領“輸出規制強化法案に署名成立させる”", "ja", "President Trump signed a bill tightening export controls.", 0),
         ("トランプ大統領“輸出規制強化法案に署名成立させる”", "ja", "President Trump says he will sign a bill tightening export controls.", 1),
         ("MERS-Fälle in China: Droht eine Pandemie? Virologe Drosten ordnet ein", "de", "Virologist Drosten orders investigations into MERS cases in China.", 0),
         ("독감 의사환자 유행 기준 3.8배", "ko", "The flu outbreak criteria have risen 3.8 times.", 0),
         ("독감 의사환자 유행 기준 3.8배", "ko", "Suspected flu cases are at 3.8 times the epidemic threshold.", 1),
         ("وفاة 111 طفلا بالحصبة في اليمن", "ar", "Measles kills 111 children in Yemen.", 1),
         ("Vacunan a 6,6 millones de niños contra la polio en Sudán", "es", "Sudan vaccinates 6.6 million children against polio.", 1)]
    for t, l, o, ok in T:
        why = z.check(o, t, l, u.tag_country(t, l), [], t)
        assert (not why) == bool(ok), (o, why)
