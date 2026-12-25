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


def test_summary_check():
    import summarize as z
    ok = [("葉門麻疹造成 111 名兒童死亡，感染人數持續上升", "وفاة 111 طفلا بالحصبة في اليمن", "ar"),
          ("巴西累計 3379 例 M痘病例，當局呼籲接種疫苗", "Brasil com 3.379 casos de Mpox", "pt"),
          ("葉門麻疹感染人數超過 1.9 萬人，疫情持續升溫", "الحصبة في اليمن 19 ألفا", "ar")]
    bad = [("葉門麻疹造成 211 名兒童死亡，感染人數持續上升", "وفاة 111 طفلا في اليمن", "ar"), ("Ebola outbreak ends in Kenya", "Ebola", "es"),
           ("道瓊指數超越5萬2千點，投資人情緒樂觀", "Dow Jones supera los 50.200 puntos", "es"),
           ("川普聲稱美國將 soon 得到新的戰機與裝備", "Трамп: США вскоре получат", "ru"),
           ("法國宣布與德國共同結束禽流感疫情", "La France retrouve son statut", "fr")]
    for o, s, l in ok:
        assert not z.check(o, s, l), (o, z.check(o, s, l))
    for o, s, l in bad:
        assert z.check(o, s, l), o


def test_summary_facts():
    import summarize as z
    T = [("질병청, 메르스 발생 중국 신장 중점검역지역 지정", "ko", "疾病管理單位將中國新疆列為梅毒疫情重點監測地區。", 0),
         ("질병청, 메르스 발생 중국 신장 중점검역지역 지정", "ko", "韓國因 MERS 疫情將中國新疆列為重點檢疫地區。", 1),
         ("EUA e China prorrogam trégua comercial", "pt", "歐盟與中國將貿易休戰期延長。", 0),
         ("EUA e China prorrogam trégua comercial", "pt", "中美延長貿易休戰。", 1),
         ("Cerca de 95% dos idosos estão com vacina da covid atrasada", "pt", "近九成長者的新冠疫苗接種延後。", 0),
         ("トランプ大統領“輸出規制強化法案に署名成立させる”", "ja", "川普總統簽署法案強化輸出管制。", 0),
         ("トランプ大統領“輸出規制強化法案に署名成立させる”", "ja", "川普總統表示將簽署法案強化輸出管制。", 1)]
    for t, l, o, ok in T:
        why = z.facts(o, t, t + (" 한국" if "韓國" in o else ""), l, [], [])
        assert (not why) == bool(ok), (o, why)
    assert z.tidy("對日制裁與軍事干預，國會通過", lambda c: "X") == "對日制裁與軍事干預，國會通過"
