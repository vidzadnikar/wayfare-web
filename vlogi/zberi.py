"""Zbere vloge, zmontirane v Wayfare Studiu, za zavihek Vlogi na spletni strani.

    python3 zberi.py            # vse: spletni video, zanke, naslovnice, vlogi.json
    python3 zberi.py --video    # samo spletni različici videa in zanke (dolgo)
    python3 zberi.py --slike    # samo naslovnice in vlogi.json (hitro)
    python3 zberi.py --samo <oznaka>   # video in zanka le za ta vlog, slike in vlogi.json za vse
    python3 zberi.py --splet    # le manjkajoči spletni različici plačljivih vlogov (za R2), brez vlogi.json

Izhod v ../stran/media/vlogi/: <oznaka>-1080.mp4 in <oznaka>-720.mp4 (spletni
različici, x264 kot pri heroju), <oznaka>-zanka.mp4 (6 s nemega predogleda za
kazalec nad kartico) in <oznaka>.jpg (naslovnica). Opis vseh vlogov je v
../stran/vlogi.json (s koordinatami krajev iz KRAJI za globus); iz njega zgradi.py
sestavi stran vlogi/ in zemljevid na domači strani.

Izvor je končni izvoz vsakega vloga v ~/Video. Poglavja in naslovnice pridejo
iz paketa za objavo (_izris/objava), kjer obstaja; sicer naslovnico vzamemo
iz filma ob navedenem času. Vlog z oznako youtube dobi isto naslovnico kot na
YouTubu (velika sličica videa), razen če je naslovna pot do lastne slike. Vrstni red v seznamu je vrstni red na strani:
najnovejši prvi.

Vlogi so na strani plačljivi (film iz zasebnega R2, nalaganje zaledje/videi.py),
zato spletni različici nastaneta za vsak vlog, tudi z oznako youtube. Le vlog z
brezplacen=True in oznako youtube igra z YouTuba in spletnih različic ne rabi.
Vlog z brezplacen=True brez oznake youtube (prost film) igra iz R2 za vsakogar,
tudi za goste (promo, recap vseh potovanj).
"""

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

TU = Path(__file__).resolve().parent
FF = Path("~/Claude/claude/Wayfare/vendor/ffmpeg/bin/ffmpeg").expanduser()
FP = FF.with_name("ffprobe")
VIDEO = Path("~/Video").expanduser()
CILJ = TU.parent / "stran" / "media" / "vlogi"
JSON = TU.parent / "stran" / "vlogi.json"

# oznaka, izvor (pod ~/Video), projekt (mapa s katalogom in paketom za objavo),
# naslov in kraj v obeh jezikih, dan snemanja (od, do), naslovnica: številka
# slike iz paketa za objavo (1–6), čas v filmu (sekunde) za vloge brez paketa
# ali pot do lastne slike (ta velja tudi pred sličico z YouTuba).
# zanka (po želji): trije časi v sekundah za predogled ob kazalcu, kadar
# privzeti (po deležih filma) padejo na prazne kadre.
# youtube (po želji): oznaka videa na YouTubu, kamor gre izvorni izvoz iz ~/Video
# (lahko kot Neobjavljen). Oznaka, ki je že v vlogi.json, se ohrani.
# objavljen=True (po želji): vlog je na strani brez YouTuba, film igra le iz R2.
# vse=True (po želji): film zajame vsa potovanja (recap); na strani je izpostavljen,
# a ni v nobeni skupini krajev, ne na globusu in ne šteje kot potovanje.
# poglavja (po želji): [[sekunde, ime], …] za film brez paketa za objavo.
# opis (po želji): prvi stavek na strani ogleda namesto kraja, en in sl.
# glasba (po želji): pripis skladbe pod licenco CC BY na strani ogleda.
# Music of the hybrid Milano days (beat montages + lo-fi beds), all CC BY 3.0 from
# free-stock-music.com; the full list is in opis-glasba.txt of each beat project.
MILANO_GLASBA = [dict(naslov=n, avtor=a, avtor_url=u, vir="free-stock-music.com",
                      vir_url="https://www.free-stock-music.com", licenca="CC BY 3.0",
                      licenca_url="https://creativecommons.org/licenses/by/3.0/deed.en_US")
                 for n, a, u in (("Dark Trap | DARKNESS", "Alex-Productions", "https://onsound.eu/"),
                                 ("Morning Espresso", "Alex-Productions", "https://onsound.eu/"),
                                 ("Take Care", "Rexlambo", "https://soundcloud.com/rexlambo"),
                                 ("Bicycles", "Scandinavianz", "https://soundcloud.com/scandinavianz"),
                                 ("City Life", "Artificial.Music", "https://soundcloud.com/artificial-music"),
                                 ("Breakfast in Paris", "Alex-Productions", "https://onsound.eu/"))]

# Music of Vienna day 1, both CC BY 3.0 from free-stock-music.com (opis-glasba.txt in the project).
DUNAJ_GLASBA = [dict(naslov=n, avtor="Alex-Productions", avtor_url="https://onsound.eu/", vir="free-stock-music.com",
                     vir_url="https://www.free-stock-music.com", licenca="CC BY 3.0",
                     licenca_url="https://creativecommons.org/licenses/by/3.0/deed.en_US")
                for n in ("Christmas Is Coming", "Christmas Snow")]

# Music of Vienna day 2, both CC BY 4.0 from free-stock-music.com (LICENCA-IN-PRIPIS.md in ~/Video/_glasba).
DUNAJ_2_GLASBA = [
    dict(naslov="Merry Christmas and Happy New Year", avtor="FSM Team", avtor_url="https://www.free-stock-music.com",
         vir="free-stock-music.com", vir_url="https://www.free-stock-music.com", licenca="CC BY 4.0",
         licenca_url="https://creativecommons.org/licenses/by/4.0/"),
    dict(naslov="Frankincense And Myrrh", avtor="Scott Buckley", avtor_url="https://soundcloud.com/scottbuckley",
         vir="free-stock-music.com", vir_url="https://www.free-stock-music.com", licenca="CC BY 4.0",
         licenca_url="https://creativecommons.org/licenses/by/4.0/"),
]

# Music of Vienna day 3: Deck the Halls B (incompetech.com, CC BY 4.0) and Christmas Mood
# (free-stock-music.com, CC BY 3.0); LICENCA-IN-PRIPIS.md in ~/Video/_glasba.
DUNAJ_3_GLASBA = [
    dict(naslov="Deck the Halls B", avtor="Kevin MacLeod", avtor_url="https://incompetech.com",
         vir="incompetech.com", vir_url="https://incompetech.com", licenca="CC BY 4.0",
         licenca_url="https://creativecommons.org/licenses/by/4.0/"),
    dict(naslov="Christmas Mood", avtor="Alex-Productions", avtor_url="https://onsound.eu/",
         vir="free-stock-music.com", vir_url="https://www.free-stock-music.com", licenca="CC BY 3.0",
         licenca_url="https://creativecommons.org/licenses/by/3.0/deed.en_US"),
]

# Music of Graz day 1: Deck the Halls B (incompetech.com, CC BY 4.0) and five tracks from
# free-stock-music.com (CC BY 3.0); LICENCA-IN-PRIPIS.md in ~/Video/_glasba.
GRADEC_GLASBA = [
    dict(naslov="Deck the Halls B", avtor="Kevin MacLeod", avtor_url="https://incompetech.com",
         vir="incompetech.com", vir_url="https://incompetech.com", licenca="CC BY 4.0",
         licenca_url="https://creativecommons.org/licenses/by/4.0/"),
] + [dict(naslov=n, avtor=a, avtor_url=u, vir="free-stock-music.com",
          vir_url="https://www.free-stock-music.com", licenca="CC BY 3.0",
          licenca_url="https://creativecommons.org/licenses/by/3.0/deed.en_US")
     for n, a, u in (("Cozy Town", "Qlowdy", "https://soundcloud.com/qlowdymusic"),
                     ("Christmas Is Coming", "Alex-Productions", "https://onsound.eu/"),
                     ("Christmas Mood", "Alex-Productions", "https://onsound.eu/"),
                     ("Christmas Snow", "Alex-Productions", "https://onsound.eu/"),
                     ("Snowfall", "Punch Deck", "https://soundcloud.com/punch-deck"))]

# Music of Graz day 2: two tracks from incompetech.com and four from free-stock-music.com;
# LICENCA-IN-PRIPIS.md in ~/Video/_glasba.
GRADEC_2_GLASBA = [
    dict(naslov=n, avtor="Kevin MacLeod", avtor_url="https://incompetech.com",
         vir="incompetech.com", vir_url="https://incompetech.com", licenca="CC BY 4.0",
         licenca_url="https://creativecommons.org/licenses/by/4.0/")
    for n in ("We Wish You a Merry Christmas", "Nouvelle Noel")
] + [dict(naslov=n, avtor=a, avtor_url=u, vir="free-stock-music.com",
          vir_url="https://www.free-stock-music.com", licenca=f"CC BY {r}",
          licenca_url=("https://creativecommons.org/licenses/by/4.0/" if r == "4.0" else
                       "https://creativecommons.org/licenses/by/3.0/deed.en_US"))
     for n, a, u, r in (
         ("March of The Elves", "Shane Ivers", "https://www.silvermansound.com", "4.0"),
         ("Merry Christmas and Happy New Year", "FSM Team", "https://www.free-stock-music.com", "4.0"),
         ("First Snow", "Scott Buckley", "https://soundcloud.com/scottbuckley", "4.0"),
         ("Yuletide", "The Piano Says", "https://soundcloud.com/thepianosays", "3.0"))]

# Music of Graz day 3: seven tracks from free-stock-music.com; LICENCA-IN-PRIPIS.md in
# ~/Video/_glasba.
GRADEC_3_GLASBA = [
    dict(naslov=n, avtor=a, avtor_url=u, vir="free-stock-music.com",
         vir_url="https://www.free-stock-music.com", licenca=f"CC BY {r}",
         licenca_url=("https://creativecommons.org/licenses/by/4.0/" if r == "4.0" else
                      "https://creativecommons.org/licenses/by/3.0/deed.en_US"))
    for n, a, u, r in (
        ("March of The Elves", "Shane Ivers", "https://www.silvermansound.com", "4.0"),
        ("Cozy Town", "Qlowdy", "https://soundcloud.com/qlowdymusic", "3.0"),
        ("Christmas Is Coming", "Alex-Productions", "https://onsound.eu/", "3.0"),
        ("Christmas Snow", "Alex-Productions", "https://onsound.eu/", "3.0"),
        ("Snowfall", "Punch Deck", "https://soundcloud.com/punch-deck", "3.0"),
        ("First Snow", "Scott Buckley", "https://soundcloud.com/scottbuckley", "4.0"),
        ("Wanderlust", "Scott Buckley", "https://soundcloud.com/scottbuckley", "4.0"))]

VLOGI = [
    dict(oznaka="potovanja-recap", izvor="Potovanja recap/potovanja-recap-v4.mp4", projekt=None,
         naslov=dict(en="Every Trip So Far", sl="Vsa potovanja doslej"),
         kraj=dict(en="Europe", sl="Evropa"),
         opis=dict(en="The trips from Valencia to Milan in one film",
                   sl="Potovanja od Valencije do Milana v enem filmu"),
         datum=("2024-04-28", "2026-10-12"), naslovna=102.1, brezplacen=True, objavljen=True, vse=True,
         poglavja=[[0.0, "Valencija"], [13.7, "Barcelona"], [27.4, "Rim"], [41.1, "Budimpešta"],
                   [51.4, "Malta"], [65.1, "Rifnik"], [72.0, "Madrid"], [85.7, "Milano"]],
         glasba=dict(naslov="Fear", avtor="MAITTRE", avtor_url="https://www.youtube.com/c/maittreofficial",
                     vir="free-stock-music.com", vir_url="https://www.free-stock-music.com",
                     licenca="CC BY 3.0", licenca_url="https://creativecommons.org/licenses/by/3.0/deed.en_US")),
    # Colmar (10-13 Dec 2026, Alsace Christmas markets, home via Lake Constance and Salzburg):
    # one film for all four days, edited in Wayfare Studio, on the site from R2 only (no
    # YouTube). Cover: Vid's own. No music credit: the songs are not Creative Commons.
    dict(oznaka="colmar", izvor="Francija/_izris/Francija.mp4", projekt="Francija",
         naslov=dict(en="Colmar — 4 Days in 1 Vlog", sl="Colmar — 4 dnevi v enem vlogu"),
         kraj=dict(en="Colmar, France", sl="Colmar, Francija"),
         datum=("2026-12-10", "2026-12-13"), naslovna="~/Video/Francija/naslovnica.webp", objavljen=True,
         poglavja=[[0.0, "Uvod"], [27.2, "1. dan"], [86.2, "Bad Krozingen"], [215.7, "Božični sejem"],
                   [308.6, "2. dan"], [355.2, "Eguisheim"], [422.9, "Colmar"],
                   [559.4, "Colmar zvečer"], [609.2, "3. dan"], [758.5, "Riquewihr"],
                   [825.5, "Ribeauvillé"], [926.5, "Freiburg"], [959.5, "4. dan"],
                   [1082.9, "Bodensko jezero"], [1116.7, "Hangar-7"]]),
    # Graz day 3 (6 Dec 2026, Klagenfurt, Velden, drive home, recap of 2026): edited in Wayfare
    # Studio, on the site from R2 only (no YouTube). Cover: a frame of the film until Vid
    # sends his own.
    dict(oznaka="gradec-3", izvor="Gradec day 3/_izris/Gradec day 3.mp4", projekt="Gradec day 3",
         naslov=dict(en="Graz — Day 3", sl="Gradec — 3. dan"),
         kraj=dict(en="Graz, Austria", sl="Gradec, Avstrija"),
         datum=("2026-12-06", None), naslovna="~/Video/Gradec day 3/naslovnica.webp", objavljen=True,
         poglavja=[[0.0, "Uvod"], [11.4, "Savna"], [65.8, "Hotel"], [119.0, "Celovec"],
                   [176.2, "Velden"], [262.5, "Karavanke"], [290.4, "Ljubljana"],
                   [322.8, "Recap 2026"], [334.8, "Lara"], [410.1, "Maša"], [499.7, "Vid"],
                   [563.8, "Miha"], [581.0, "Se vidimo naslednje leto"]],
         glasba=GRADEC_3_GLASBA),
    # Graz day 2 (5 Dec 2026, morning in Graz, drive to Klagenfurt): edited in Wayfare Studio,
    # on the site from R2 only (no YouTube). Cover: a frame of the film until Vid sends his own.
    dict(oznaka="gradec-2", izvor="Gradec day 2/_izris/Gradec day 2.mp4", projekt="Gradec day 2",
         naslov=dict(en="Graz — Day 2", sl="Gradec — 2. dan"),
         kraj=dict(en="Graz, Austria", sl="Gradec, Avstrija"),
         datum=("2026-12-05", None), naslovna="~/Video/Gradec day 2/naslovnica.webp", objavljen=True,
         poglavja=[[0.0, "Uvod"], [19.7, "Hotel"], [77.4, "Gradec"], [162.4, "Schlossberg"],
                   [196.0, "Uhrturm"], [217.1, "Božični sejem"], [240.4, "Murinsel"],
                   [250.9, "Kunsthaus"], [284.7, "Pot v Celovec"], [305.5, "Celovec"],
                   [398.4, "Božični sejem v Celovcu"], [452.5, "Neuer Platz"], [591.0, "Hotel"]],
         glasba=GRADEC_2_GLASBA),
    # Graz day 1 (4 Dec 2026, Ljubljana to Graz, Christmas market): edited in Wayfare Studio,
    # on the site from R2 only (no YouTube). Cover: a frame of the film until Vid sends his own.
    dict(oznaka="gradec-1", izvor="Gradec day 1/_izris/Gradec day 1.mp4", projekt="Gradec day 1",
         naslov=dict(en="Graz — Day 1", sl="Gradec — 1. dan"),
         kraj=dict(en="Graz, Austria", sl="Gradec, Avstrija"),
         datum=("2026-12-04", None), naslovna="~/Video/Gradec day 1/naslovnica.webp", objavljen=True,
         glasba=GRADEC_GLASBA),
    # Vienna day 3 (22 Nov 2026, last day of the trip): edited in Wayfare Studio, on the site
    # from R2 only (no YouTube). Cover: thumbnail in the style of days 1 and 2 (Vid and Lara's
    # selfie, photo 045, in front of Schönbrunn), made with Qwen Image 3 Edit.
    dict(oznaka="dunaj-3", izvor="Dunaj day 3/_izris/Dunaj day 3.mp4", projekt="Dunaj day 3",
         naslov=dict(en="Vienna — Day 3", sl="Dunaj — 3. dan"),
         kraj=dict(en="Vienna, Austria", sl="Dunaj, Avstrija"),
         datum=("2026-11-22", None), naslovna="~/Video/Dunaj day 3/naslovnica.jpg", objavljen=True,
         glasba=DUNAJ_3_GLASBA),
    # Vienna day 2 (21 Nov 2026): edited in Wayfare Studio, on the site from R2 only (no YouTube).
    # Cover: thumbnail in the style of day 1 (Vid and Lara from the lift clip 002 in front of
    # the Karlskirche at night), made with Qwen Image 3 Edit.
    dict(oznaka="dunaj-2", izvor="Dunaj day 2/_izris/Dunaj day 2.mp4", projekt="Dunaj day 2",
         naslov=dict(en="Vienna — Day 2", sl="Dunaj — 2. dan"),
         kraj=dict(en="Vienna, Austria", sl="Dunaj, Avstrija"),
         datum=("2026-11-21", None), naslovna="~/Video/Dunaj day 2/naslovnica.jpg", objavljen=True,
         glasba=DUNAJ_2_GLASBA),
    # Vienna day 1 (20 Nov 2026): edited in Wayfare Studio, on the site from R2 only (no YouTube).
    # Cover: thumbnail in the style of the others (selfie in front of the Rathaus,
    # DUNAJ + DAY 1), made from photo 033 with Qwen Image 3 Edit on 21 Nov 2026.
    dict(oznaka="dunaj-1", izvor="Dunaj day 1/_izris/Dunaj day 1.mp4", projekt="Dunaj day 1",
         naslov=dict(en="Vienna — Day 1", sl="Dunaj — 1. dan"),
         kraj=dict(en="Vienna, Austria", sl="Dunaj, Avstrija"),
         datum=("2026-11-20", None), naslovna="~/Video/Dunaj day 1/naslovnica.jpg", objavljen=True,
         glasba=DUNAJ_GLASBA),
    dict(oznaka="milano-recap", izvor="Milano recap/milano-recap-v1.mp4", projekt="Milano recap",
         naslov=dict(en="Milan Recap", sl="Recap Milano"),
         kraj=dict(en="Milan, Italy", sl="Milano, Italija"),
         datum=("2026-10-09", "2026-10-12"), naslovna="~/Video/Milano recap/naslovnica.webp", objavljen=True),
    # Milano days 1–4: since 8–9 Nov 2026 the hybrid cuts (talk at the places, beat
    # montages between them). The covers are the original YouTube thumbnails, kept as
    # naslovnica.jpg in each beat project. The YouTube ids stay only so samodejno.py
    # does not add the old uploads again.
    dict(oznaka="milano-4", izvor="Milano vlog day 4.mp4", projekt="Milano day 4 beat",
         naslov=dict(en="Milan — Day 4", sl="Milano — 4. dan"),
         kraj=dict(en="Milan, Italy", sl="Milano, Italija"),
         datum=("2026-10-12", None), naslovna="~/Video/Milano day 4 beat/naslovnica.jpg",
         youtube="oV69oloS8Bk",
         poglavja=[[0.0, "Uvod"], [13.6, "Jutro"], [68.5, "Caffè Napoli"],
                   [87.5, "Basilica di Sant'Ambrogio"], [126.2, "Slovo od stanovanja"],
                   [207.1, "Piazza del Duomo"], [235.2, "Kosilo"], [289.2, "Milano Centrale"],
                   [367.0, "Proti domu"], [379.4, "Prihod domov"], [436.9, "Se vidimo naslednjič"]],
         glasba=MILANO_GLASBA),
    dict(oznaka="milano-3", izvor="Milano vlog day 3.mp4", projekt="Milano day 3 beat",
         naslov=dict(en="Milan — Day 3", sl="Milano — 3. dan"),
         kraj=dict(en="Milan, Italy", sl="Milano, Italija"),
         datum=("2026-10-11", None), naslovna="~/Video/Milano day 3 beat/naslovnica.jpg",
         youtube="WkgzNkAhiWg",
         poglavja=[[0.0, "Uvod"], [13.8, "Jutro"], [80.2, "Ofelé"], [122.1, "Piazza Gae Aulenti"],
                   [170.4, "Bosco Verticale"], [191.5, "Isola"],
                   [258.7, "Galleria Vittorio Emanuele II"], [267.7, "Aperitivo"], [333.4, "Nakupi"],
                   [367.8, "Ogled nakupov"], [474.4, "Okušanje"], [711.8, "Lahko noč"],
                   [740.2, "Pozna večerja"]],
         glasba=MILANO_GLASBA),
    dict(oznaka="milano-2", izvor="Milano vlog day 2.mp4", projekt="Milano day 2 beat",
         naslov=dict(en="Milan — Day 2", sl="Milano — 2. dan"),
         kraj=dict(en="Milan, Italy", sl="Milano, Italija"),
         datum=("2026-10-10", None), naslovna="~/Video/Milano day 2 beat/naslovnica.jpg",
         youtube="byRexCDP6DA",
         poglavja=[[0.0, "Uvod"], [12.5, "Jutro"], [78.5, "Dopoldne"], [97.7, "Santa Maria delle Grazie"],
                   [141.5, "Castello Sforzesco"], [193.0, "Arco della Pace"], [228.5, "Popoldne"],
                   [268.4, "Piazza del Duomo"], [284.9, "Spùn"], [295.9, "Test tiramisuja"],
                   [353.8, "Ogled nakupov"], [494.9, "Večer"], [520.3, "Navigli"], [593.4, "Lahko noč"]],
         glasba=MILANO_GLASBA),
    dict(oznaka="milano-1", izvor="Milano vlog day 1.mp4", projekt="Milano day 1 beat",
         naslov=dict(en="Milan — Day 1", sl="Milano — 1. dan"),
         kraj=dict(en="Milan, Italy", sl="Milano, Italija"),
         datum=("2026-10-09", None), naslovna="~/Video/Milano day 1 beat/naslovnica.jpg",
         youtube="9tV9cIBiw8w",
         poglavja=[[0.0, "Uvod"], [12.0, "Jutro"], [58.4, "Vlak do Milana"], [87.2, "Stavka v Milanu"],
                   [121.9, "Duomo di Milano"], [154.0, "Strehe Duoma"],
                   [202.5, "Galleria Vittorio Emanuele II"], [221.7, "Teatro alla Scala"],
                   [238.8, "Večer"], [261.8, "Stanovanje"], [389.4, "Lahko noč"]],
         glasba=[s for s in MILANO_GLASBA if s["naslov"] not in ("Bicycles", "City Life")]),
    dict(oznaka="madrid-recap", izvor="Madrid vlog recap.mp4", projekt="Madrid recap",
         naslov=dict(en="Madrid — Recap", sl="Madrid — povzetek"),
         kraj=dict(en="Madrid, Spain", sl="Madrid, Španija"),
         datum=("2026-09-25", "2026-09-28"), naslovna=68.3, youtube="LSp_V7revZU"),
    dict(oznaka="madrid-4", izvor="Madrid vlog day 4.mp4", projekt="Madrid day 4",
         naslov=dict(en="Madrid — Day 4", sl="Madrid — 4. dan"),
         kraj=dict(en="Madrid, Spain", sl="Madrid, Španija"),
         datum=("2026-09-28", None), naslovna=5, youtube="JprZupLajmo"),
    dict(oznaka="madrid-3", izvor="Madrid vlog day 3.mp4", projekt="Madrid day 3",
         naslov=dict(en="Madrid — Day 3", sl="Madrid — 3. dan"),
         kraj=dict(en="Madrid, Spain", sl="Madrid, Španija"),
         datum=("2026-09-27", None), naslovna=2, youtube="KEMtLTS2HV4"),
    dict(oznaka="madrid-2", izvor="Madrid vlog day 2.mp4", projekt="Madrid day 2",
         naslov=dict(en="Madrid — Day 2", sl="Madrid — 2. dan"),
         kraj=dict(en="Madrid, Spain", sl="Madrid, Španija"),
         datum=("2026-09-26", None), naslovna=1, youtube="aR8NKk3gyTc"),
    dict(oznaka="madrid-1", izvor="Madrid vlog day 1.mp4", projekt="Madrid day 1",
         naslov=dict(en="Madrid — Day 1", sl="Madrid — 1. dan"),
         kraj=dict(en="Madrid, Spain", sl="Madrid, Španija"),
         datum=("2026-09-25", None), naslovna=1, youtube="0QB2J8OFnJ4"),
    dict(oznaka="rifnik", izvor="Rifnik 3.mp4", projekt=None,
         naslov=dict(en="Rifnik", sl="Rifnik"),
         kraj=dict(en="Rifnik, Slovenia", sl="Rifnik, Slovenija"),
         datum=("2026-09-05", None), naslovna=72.7),
    dict(oznaka="malta-6", izvor="Malta 2026/Malta day 6.mov", projekt=None,
         naslov=dict(en="Malta — Day 6", sl="Malta — 6. dan"),
         kraj=dict(en="Malta", sl="Malta"),
         datum=("2026-05-01", None), naslovna=12, youtube="sXzOiCZ46kI"),
    dict(oznaka="malta-5", izvor="Malta 2026/Malta day 5.mov", projekt=None,
         naslov=dict(en="Malta — Day 5", sl="Malta — 5. dan"),
         kraj=dict(en="Malta", sl="Malta"),
         datum=("2026-04-30", None), naslovna=12, youtube="qJLW7UW2BDw"),
    dict(oznaka="malta-4", izvor="Malta 2026/Malta day 4.mov", projekt=None,
         naslov=dict(en="Malta — Day 4", sl="Malta — 4. dan"),
         kraj=dict(en="Malta", sl="Malta"),
         datum=("2026-04-29", None), naslovna=12, youtube="04gDUz560Wg"),
    dict(oznaka="malta-3", izvor="Malta 2026/Malta day 3.mov", projekt=None,
         naslov=dict(en="Malta — Day 3", sl="Malta — 3. dan"),
         kraj=dict(en="Malta", sl="Malta"),
         datum=("2026-04-28", None), naslovna=12, youtube="9kPLFmRa9qk"),
    dict(oznaka="malta-2", izvor="Malta 2026/Malta day 2.mov", projekt=None,
         naslov=dict(en="Malta — Day 2", sl="Malta — 2. dan"),
         kraj=dict(en="Malta", sl="Malta"),
         datum=("2026-04-27", None), naslovna=12, youtube="lEDYangoTDI"),
    dict(oznaka="malta-1", izvor="Malta 2026/Malta day 1.mov", projekt=None,
         naslov=dict(en="Malta — Day 1", sl="Malta — 1. dan"),
         kraj=dict(en="Malta", sl="Malta"),
         datum=("2026-04-26", None), naslovna=12, youtube="OQpgyF4b1N4"),
    dict(oznaka="budimpesta-2-3", izvor="Budimpešta day 2-3.mov", projekt=None,
         naslov=dict(en="Budapest — Days 2–3", sl="Budimpešta — 2. in 3. dan"),
         kraj=dict(en="Budapest, Hungary", sl="Budimpešta, Madžarska"),
         datum=("2025-12-27", "2025-12-28"), naslovna=12, youtube="7wf1LUpqWPM"),
    dict(oznaka="budimpesta-1", izvor="Budimpešta day 1.mov", projekt=None,
         naslov=dict(en="Budapest — Day 1", sl="Budimpešta — 1. dan"),
         kraj=dict(en="Budapest, Hungary", sl="Budimpešta, Madžarska"),
         datum=("2025-12-26", None), naslovna=12, youtube="6XAmNtaazx8"),
    # kratki film iz Wayfare Studia; brez oznake youtube ga na strani ni
    dict(oznaka="budimpesta", izvor="Budimpešta/_izris/Budimpešta.mp4", projekt="Budimpešta",
         naslov=dict(en="Budapest", sl="Budimpešta"),
         kraj=dict(en="Budapest, Hungary", sl="Budimpešta, Madžarska"),
         datum=("2025-12-26", None), naslovna=35.8),
    dict(oznaka="rim-5", izvor="Rim day 5.mov", projekt=None,
         naslov=dict(en="Rome — Day 5", sl="Rim — 5. dan"),
         kraj=dict(en="Rome, Italy", sl="Rim, Italija"),
         datum=("2025-11-01", None), naslovna=50.0, youtube="XhDLPdfycMw",
         zanka=(40.5, 100.5, 200.5)),
    dict(oznaka="rim-4", izvor="Rim day 4.mov", projekt=None,
         naslov=dict(en="Rome — Day 4", sl="Rim — 4. dan"),
         kraj=dict(en="Rome, Italy", sl="Rim, Italija"),
         datum=("2025-10-31", None), naslovna=60.0, youtube="IES2JTfFNBM",
         zanka=(60.5, 204.5, 264.5)),
    # Rome day 3 je v filmu »Day 2 (part 2)«: isti dan kot 2. dan
    dict(oznaka="rim-3", izvor="Rim day 3.mov", projekt=None,
         naslov=dict(en="Rome — Day 3", sl="Rim — 3. dan"),
         kraj=dict(en="Rome, Italy", sl="Rim, Italija"),
         datum=("2025-10-30", None), naslovna=100.0, youtube="ff6QTwta0gY",
         zanka=(10.5, 100.5, 131.0)),
    dict(oznaka="rim-2", izvor="Rim day 2.mov", projekt=None,
         naslov=dict(en="Rome — Day 2", sl="Rim — 2. dan"),
         kraj=dict(en="Rome, Italy", sl="Rim, Italija"),
         datum=("2025-10-30", None), naslovna=130.0, youtube="aPn50KNMeCk",
         zanka=(40.5, 130.5, 210.5)),
    dict(oznaka="rim-1", izvor="Rim day 1.mov", projekt=None,
         naslov=dict(en="Rome — Day 1", sl="Rim — 1. dan"),
         kraj=dict(en="Rome, Italy", sl="Rim, Italija"),
         datum=("2025-10-29", None), naslovna=122.0, youtube="F4BL7-oRi5s",
         zanka=(10.5, 93.0, 121.5)),
    # celo potovanje v enem vlogu, pokončno
    dict(oznaka="barcelona", izvor="Barcelona/_izris/Barcelona vlog.mp4", projekt="Barcelona",
         naslov=dict(en="Barcelona — The Whole Trip", sl="Barcelona — celo potovanje"),
         kraj=dict(en="Barcelona, Spain", sl="Barcelona, Španija"),
         datum=("2025-04-29", "2025-05-04"), naslovna=1, youtube="3Yq7TriqnK8",
         zanka=(133.5, 185.0, 259.5)),
]

# Kraji na globusu (zemljevid na domači strani): ključ je kraj v angleščini, kot v VLOGI.
# stran: kje stoji ime ob piki (levo, spodaj; privzeto desno), da se imena bližnjih krajev
# ne prekrivajo. Vlog s krajem, ki ga tu ni, na globusu ni.
KRAJI = {
    "Milan, Italy":      dict(lon=9.19,   lat=45.464, stran="levo"),
    "Madrid, Spain":     dict(lon=-3.704, lat=40.417),
    "Barcelona, Spain":  dict(lon=2.173,  lat=41.385),
    "Rifnik, Slovenia":  dict(lon=15.42,  lat=46.22,  stran="spodaj"),
    "Budapest, Hungary": dict(lon=19.04,  lat=47.498),
    "Vienna, Austria":   dict(lon=16.373, lat=48.208, stran="levo"),
    "Graz, Austria":     dict(lon=15.439, lat=47.071),
    "Colmar, France":    dict(lon=7.358,  lat=48.079),
    "Malta":             dict(lon=14.51,  lat=35.9),
    "Rome, Italy":       dict(lon=12.496, lat=41.903),
    # Valencia (April 2024) has no vlog of its own, only photos in the recap of all
    # trips. A place like this names the film it appears in (film = its oznaka), its
    # own name per language and the day of the trip; its pin shows that film.
    "Valencia, Spain":   dict(lon=-0.376, lat=39.47, ime=dict(en="Valencia", sl="Valencija"),
                              datum="2024-04-28", film="potovanja-recap"),
}

# x264 kot pri zanki heroja; vlogi so 60 sličic/s, zato je zgornja meja višja
X264 = ["-c:v", "libx264", "-preset", "fast", "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", "-map_metadata", "-1", "-map_chapters", "-1",
        "-metadata:s:v", "handler_name=", "-metadata:s:a", "handler_name=", "-fflags", "+bitexact"]
ZVOK = ["-c:a", "aac", "-b:a", "128k", "-ac", "2", "-ar", "48000"]


def probe(pot):
    out = subprocess.run([FP, "-v", "error", "-select_streams", "v:0",
                          "-show_entries", "stream=width,height,r_frame_rate:format=duration",
                          "-of", "json", str(pot)], capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    s = d["streams"][0]
    a, b = s["r_frame_rate"].split("/")
    return dict(sirina=s["width"], visina=s["height"], fps=round(int(a) / int(b)),
                trajanje=round(float(d["format"]["duration"]), 3))


def poglavja(v):
    if v.get("poglavja"):
        return [[float(t), ime] for t, ime in v["poglavja"]]
    if not v["projekt"]:
        return []
    p = VIDEO / v["projekt"] / "_izris" / "objava" / "objava.json"
    if not p.is_file():
        return []
    return [[round(float(t), 1), ime] for t, ime in json.load(open(p, encoding="utf-8"))["poglavja"]]


def posnetkov(v):
    if not v["projekt"]:
        return None
    p = VIDEO / v["projekt"] / "_vlog" / "katalog.json"
    return json.load(open(p, encoding="utf-8")).get("clip_count") if p.is_file() else None


def casi_zanke(v, info):
    """Trije dvosekundni odseki za predogled: navedeni (zanka=), ob poglavjih, kjer so, sicer po deležih."""
    if v.get("zanka"):
        return list(v["zanka"])
    pog = [t for t, _ in poglavja(v) if t > 20]
    if len(pog) >= 3:
        return [pog[0] + 1.0, pog[len(pog) // 2] + 1.0, pog[-1] + 1.0]
    d = info["trajanje"]
    return [d * 0.22, d * 0.5, d * 0.78]


def video(v, izvor, info, splet=True, zanka=True):
    """Spletni različici (1080 in 720 v eni obdelavi; brezplačen vlog z YouTuba ju ne rabi) in zanka za kazalec."""
    gop = str(info["fps"] * 2)
    if splet:
        skala = "scale=w={w}:h={h}:force_original_aspect_ratio=decrease:force_divisible_by=2"
        graf = (f"[0:v]{skala.format(w=1920, h=1080)},setsar=1,format=yuv420p,split=2[a][b];"
                f"[b]{skala.format(w=1280, h=720)}:flags=lanczos[m]")
        subprocess.run([
            FF, "-v", "error", "-stats", "-y", "-i", str(izvor), "-filter_complex", graf,
            "-map", "[a]", "-map", "0:a:0", *X264, "-crf", "24", "-maxrate", "5M", "-bufsize", "10M", "-g", gop, *ZVOK,
            str(CILJ / f"{v['oznaka']}-1080.mp4"),
            "-map", "[m]", "-map", "0:a:0", *X264, "-crf", "25", "-maxrate", "2.2M", "-bufsize", "4.4M", "-g", gop, *ZVOK,
            str(CILJ / f"{v['oznaka']}-720.mp4"),
        ], check=True)

    if not zanka:
        return
    odsek = "fps=30,scale=w=854:h=480:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1"
    vhodi, veriga = [], ""
    for i, t in enumerate(casi_zanke(v, info)):
        vhodi += ["-ss", f"{t:.2f}", "-t", "2", "-i", str(izvor)]
        veriga += f"[{i}:v]{odsek}[v{i}];"
    veriga += "[v0][v1][v2]concat=n=3:v=1:a=0,format=yuv420p[v]"
    subprocess.run([FF, "-v", "error", "-y", *vhodi, "-filter_complex", veriga, "-map", "[v]", "-an",
                    *X264, "-crf", "28", "-g", "60", str(CILJ / f"{v['oznaka']}-zanka.mp4")], check=True)


def youtube_naslovnica(oznaka):
    """Velika sličica videa na YouTubu (1280 × 720, brez metapodatkov) ali None,
    če je YouTube še ni naredil (nastane nekaj minut po nalaganju)."""
    try:
        with urllib.request.urlopen(f"https://i.ytimg.com/vi/{oznaka}/maxresdefault.jpg", timeout=20) as odg:
            return odg.read()
    except urllib.error.HTTPError:
        return None


def naslovnica(v, izvor, youtube):
    """Naslovnica brez metapodatkov, največ 1600 px: lastna slika (pot), sicer ista
    kot na YouTubu, sicer iz paketa za objavo ali iz filma ob navedenem času."""
    cilj = CILJ / f"{v['oznaka']}.jpg"
    n = v["naslovna"]
    if youtube and not isinstance(n, str):
        slika = youtube_naslovnica(youtube)
        if slika:
            cilj.write_bytes(slika)
            return
        print(f"  {v['oznaka']}: YouTube še nima velike sličice, naslovnica kot brez YouTuba")
    if isinstance(n, str):
        ukaz = [FF, "-v", "error", "-y", "-i", str(Path(n).expanduser())]
    elif isinstance(n, int):
        vir = VIDEO / v["projekt"] / "_izris" / "objava" / f"naslovna-{n}.jpg"
        ukaz = [FF, "-v", "error", "-y", "-i", str(vir)]
    else:
        ukaz = [FF, "-v", "error", "-y", "-ss", f"{n:.2f}", "-i", str(izvor), "-frames:v", "1"]
    subprocess.run([*ukaz, "-vf", "scale=w=1600:h=1600:force_original_aspect_ratio=decrease",
                    "-q:v", "3", "-map_metadata", "-1", str(cilj)], check=True)


def rabi_splet(v):
    """Spletni različici rabi vsak film iz R2; brezplačen vlog z YouTuba ju ne rabi."""
    return not (v.get("brezplacen") and v.get("youtube"))

def manjkajoci_splet(v):
    return [r for r in ("1080", "720") if not (CILJ / f"{v['oznaka']}-{r}.mp4").is_file()]


def main(argv):
    samo_video = "--video" in argv
    samo_slike = "--slike" in argv
    samo = argv[argv.index("--samo") + 1] if "--samo" in argv else None  # video le za ta vlog
    CILJ.mkdir(parents=True, exist_ok=True)
    if "--splet" in argv:
        # le spletni različici plačljivih vlogov, ki jih še ni (za R2); vlogi.json ostane
        for v in VLOGI:
            if not rabi_splet(v) or not manjkajoci_splet(v) or samo not in (None, v["oznaka"]):
                continue
            izvor = VIDEO / v["izvor"]
            if not izvor.is_file():
                raise SystemExit(f"Ni izvora: {izvor}")
            info = probe(izvor)
            print(f"{v['oznaka']}: spletni različici ({info['trajanje']:.0f} s) …", flush=True)
            video(v, izvor, info, splet=True, zanka=False)
        print("spletne različice narejene")
        return
    prej = {}  # oznake youtube iz prejšnjega vlogi.json ostanejo, če jih v VLOGI ni
    prej_zapisi = {}
    if JSON.is_file():
        prej_zapisi = {z["oznaka"]: z for z in json.load(open(JSON, encoding="utf-8"))["vlogi"]}
        prej = {o: z.get("youtube") for o, z in prej_zapisi.items()}
    zapis = []
    for v in VLOGI:
        izvor = VIDEO / v["izvor"]
        youtube = v.get("youtube") or prej.get(v["oznaka"])
        stari = prej_zapisi.get(v["oznaka"])
        if not izvor.is_file():
            # Since 18 Nov 2026 finished vlogs live on Drive, not in ~/Video. A vlog that
            # is already on the site keeps its measured data, chapters and cover; only the
            # vlog being (re)made with --samo needs its source.
            if not stari or samo == v["oznaka"] or (samo is None and not samo_slike):
                raise SystemExit(f"Ni izvora: {izvor}")
            print(f"{v['oznaka']}: izvora ni v ~/Video, ostane prejšnji zapis")
            zapis.append({**stari, **dict(
                naslov=v["naslov"], kraj=v["kraj"], datum=v["datum"][0], datum_do=v["datum"][1],
                youtube=youtube)})
            continue
        info = probe(izvor)
        print(f"{v['oznaka']}: {info['sirina']}×{info['visina']} {info['fps']} fps, {info['trajanje']:.0f} s"
              + (f", YouTube {youtube}" if youtube else ""))
        if not samo_slike and samo in (None, v["oznaka"]):
            video(v, izvor, info, splet=rabi_splet({**v, "youtube": youtube}))
        if not samo_video:
            naslovnica(v, izvor, youtube)
        zapis.append(dict(
            oznaka=v["oznaka"], naslov=v["naslov"], kraj=v["kraj"],
            datum=v["datum"][0], datum_do=v["datum"][1],
            trajanje=info["trajanje"], sirina=info["sirina"], visina=info["visina"],
            posnetkov=posnetkov(v), poglavja=poglavja(v), jezik="sl", youtube=youtube,
            **({"brezplacen": True} if v.get("brezplacen") else {}),
            **({"objavljen": True} if v.get("objavljen") else {}),
            **({"vse": True} if v.get("vse") else {}),
            **({"opis": v["opis"]} if v.get("opis") else {}),
            **({"glasba": v["glasba"]} if v.get("glasba") else {}),
        ))
    # vlogi in kraji, ki jih je dodal samodejno.py (GitHub Actions), ostanejo,
    # dokler jih ne prevzameš v VLOGI oziroma KRAJI
    staro = json.load(open(JSON, encoding="utf-8")) if JSON.is_file() else {"vlogi": [], "kraji": []}
    oznake = {v["oznaka"] for v in VLOGI}
    samodejni = [z for z in staro["vlogi"] if z.get("samodejno") and z["oznaka"] not in oznake]
    if samodejni:
        zapis = sorted(zapis + samodejni, key=lambda z: z["datum"], reverse=True)
        print("ohranjeni samodejni vlogi:", ", ".join(z["oznaka"] for z in samodejni))
    if not samo_video:
        brez = sorted({v["kraj"]["en"] for v in VLOGI if v["kraj"]["en"] not in KRAJI and not v.get("vse")})
        if brez:
            print("brez koordinat za globus (dodaj v KRAJI):", ", ".join(brez))
        kraji = [dict(kljuc=k, **v) for k, v in KRAJI.items()]
        kraji += [k for k in staro.get("kraji", []) if k["kljuc"] not in KRAJI]
        JSON.write_text(json.dumps(dict(vlogi=zapis, kraji=kraji), ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{JSON.relative_to(TU.parent)}: {len(zapis)} vlogov, "
              f"{sum(z['trajanje'] for z in zapis) / 60:.0f} min")


if __name__ == "__main__":
    main(sys.argv[1:])
