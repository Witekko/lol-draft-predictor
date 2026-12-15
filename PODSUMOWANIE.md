# Kiedy draft decyduje o meczu? 30 tysięcy gier zawodowego League of Legends

Przed każdą grą drużyny na zmianę banują i wybierają postacie. Kibice są pewni, że „ten draft wygrał mecz”, a komentatorzy potrafią o tym mówić przez kwadrans. Sprawdziłem na 30 tysiącach gier zawodowych, ile draft naprawdę dodaje do przewidywania zwycięzcy, gdy znamy już siłę obu drużyn. Najciekawsza odpowiedź dotyczy meczów, które przed draftem wyglądają na 50/50.

## W skrócie

- **W meczach 50/50 draft decyduje o faworycie.** Gdy drużyny są prawie równe, draft w co trzecim meczu wskazuje innego faworyta niż sama siła drużyn. Strona z lepszym draftem wygrywa wtedy ok. 56%: **55,8%, 55,8% i 56,1%** w trzech niezależnych okresach.
- **Draft w play-offach nie znaczy więcej.** Po prostu jest tam więcej wyrównanych meczów, więc draft częściej odwraca faworyta.
- **Duże przesunięcia z draftu są prawdziwe.** Gdy draft przesuwa szansę o 8 punktów lub więcej, strona z lepszym draftem wygrywa 56–59% gier, choć z samej siły drużyn miała ok. 46%.
- **Ogólnie draft dodaje mało.** Wynik zależy głównie od tego, kto gra. Draft podnosi trafność o ok. 1 punkt: z 66,1% do 67,2% na teście z jesieni 2026.
- **Coroczny reset nie psuje modelu.** Po sezonie ok. połowa drużyn wymienia 3 lub więcej graczy, a trafność w styczniu się nie zmienia, bo siłę drużyny liczymy z jej graczy.
- **Duety, kolejność wyborów i typ kompozycji nic nie dodały** ponad to, które postacie są akurat mocne.

## Dane

- **Źródło:** [Oracle's Elixir](https://oracleselixir.com/), pliki z meczami zawodowymi.
- **Zakres:** 30 066 gier od stycznia 2024 do 15 listopada 2026, ok. 50 lig rocznie: od LCK i LPL po ligi regionalne i akademie, plus MSI, EWC i Worlds.
- **Trzy okresy, każdy przewidywany przez model, który go nie widział:**

| okres | daty | gier | model uczony na grach |
|---|---|---|---|
| kontrolny | lipiec 2025 – marzec 2026 | 6 148 | od kwietnia 2024 do czerwca 2025 |
| validation (wybór modelu) | kwiecień – połowa września 2026 | 6 398 | od kwietnia 2024 do marca 2026 |
| test | 17 września – 15 listopada 2026, w tym Worlds | 1 104 | od kwietnia 2024 do połowy września 2026 |

Test otworzyłem **jeden raz**, po zapisaniu planu oceny. Po otwarciu niczego w modelu nie zmieniałem.

## Model w skrócie

Regresja logistyczna na czterech liczbach. Każdą liczymy wyłącznie z gier rozegranych **przed** danym meczem:

1. **Rating drużyny:** Elo pięciu graczy plus siła ich ligi (piramida: LCK, LCK CL, …), bo drużyny z różnych lig spotykają się rzadko.
2. **Doświadczenie:** ile gier zawodowych mają gracze.
3. **Siła postaci:** jak często drużyny z daną postacią wygrywają **więcej, niż przewidywał ich rating**. Postać wybierana tylko przez silne drużyny nie dostaje premii za ich siłę. Stare patche tracą wagę, a rzadkie postacie są ściągane do zera.
4. **Kontry:** to samo dla par postaci przeciwników.

Każdą predykcję da się rozłożyć na części: strona mapy, siła drużyn, siła postaci, kontry. Dzięki temu widać wprost, ile dał draft.

## Wyniki

### 1. Mecze 50/50: tu draft decyduje

Siłę drużyn znamy przed draftem. Mecz nazywam **50/50**, gdy faworyt ma z samej siły drużyn najwyżej 55%. To ok. 1 na 6 meczów ligowych. Liczę tylko mecze ligowe, bez pucharów i turniejów międzynarodowych, bo to one stanowią większość sezonu.

Patrzę na mecze, w których draft **odwrócił faworyta**: siła drużyn wskazywała jedną stronę, a model z draftem drugą. Jak często wygrała strona wskazana przez draft?

| okres | meczów 50/50 | draft odwrócił faworyta | strona draftu wygrała | przedział 95% | trafność bez → z draftem |
|---|---|---|---|---|---|
| kontrolny (07.2025 – 03.2026) | 838 | 32% | **55,8%** | 50,2–61,3% | 51,4% → 55,1% |
| validation (04 – 09.2026) | 965 | 32% | **55,8%** | 50,2–61,7% | 52,7% → 56,5% |
| test (09 – 11.2026) | 97 | 42% | **56,1%** | 40,0–71,7% | 50,5% → 55,7% |
| kontrolny + test (bez validation) | 935 | 33% | **55,9%** | 50,5–61,3% | |
| trzy okresy razem | 1 900 | 32% | **55,8%** | 52,1–59,9% | |

- Trzy okresy dają prawie identyczny wynik. Przedział liczę bootstrapem po całych seriach.
- Podział na mecze 50/50 wymyśliłem po obejrzeniu validation. Dlatego osobno pokazuję wynik **bez validation**: 55,9%, przedział od 50,5% do 61,3%, czyli wciąż powyżej 50%.
- Model przewidywał dla tych meczów średnio 53–54%. Strona draftu wygrywała ok. 56%, więc model nie przesadza z pewnością.
- **Czy to nie zasługa regresji?** W regresji draft dodaje się do siły drużyn zawsze tak samo, więc odwraca faworyta głównie w meczach 50/50. Powtórzyłem ten sam przepis z modelami drzewiastymi: 8 ustawień LightGBM, które same mogą się nauczyć, że draft działa inaczej w wyrównanych meczach. Kierunek jest ten sam: draft odwraca faworyta w ok. 1/3 meczów 50/50, a jego strona wygrywa **53,5–55,6%** (trzy okresy razem). Drzewa dają trochę słabszy wynik, tak jak wcześniej wypadły gorzej przy wyborze modelu.
- Przy faworycie 60% lub więcej draft zmienił faworyta tylko w 14 grach na prawie 7 900. W meczach jednostronnych draft poprawia pewność predykcji, ale nie zmienia faworyta.
- Draft poprawia log-loss mniej więcej tak samo przy każdej sile faworyta. Na validation zysk w meczach 50/50 wyglądał na ok. 3 razy większy, ale w okresie kontrolnym to się nie powtórzyło, więc tego nie twierdzę.

### 2. Play-offy: draft nie znaczy więcej, wyrównanych meczów jest więcej

Hipoteza: w play-offach drużyny przygotowują drafty staranniej, więc draft znaczy więcej. Mecze ligowe z trzech okresów:

| | gier | faworyt średnio | mecze 50/50 | draft odwraca faworyta | strona draftu wtedy wygrywa | zysk log-loss |
|---|---|---|---|---|---|---|
| sezon zasadniczy | 8 668 | 68,9% | 14,6% | 6,1% gier | 54,7% | −0,0055 |
| play-offy | 2 949 | 64,7% | 21,6% | 8,9% gier | 55,3% | −0,0063 |

Gdy draft odwraca faworyta, jego strona wygrywa tak samo często w play-offach i w sezonie zasadniczym. W play-offach grają jednak drużyny o podobnej sile, więc meczów 50/50 jest tam półtora raza więcej. **O tym, ile znaczy draft, decyduje to, jak blisko są drużyny, a nie etap rozgrywek.**

### 3. Duże przesunięcia z draftu się sprawdzają

Dla każdej gry patrzę na stronę, którą draft faworyzuje: jej szansa bez draftu, z draftem i to, jak często naprawdę wygrała.

| draft przesunął szansę o | okres | gier (% wszystkich) | szansa bez draftu | szansa z draftem | naprawdę wygrała |
|---|---|---|---|---|---|
| 8+ punktów | kontrolny | 345 (5,6%) | 46,9% | 56,6% | **58,3%** |
| | validation | 624 (9,8%) | 46,5% | 56,7% | **59,1%** |
| | test | 87 (7,9%) | 45,2% | 55,2% | **56,3%** |
| 5–8 punktów | kontrolny | 986 (16,0%) | 49,9% | 56,1% | 57,3% |
| | validation | 1 165 (18,2%) | 49,6% | 55,9% | 54,1% |
| | test | 200 (18,1%) | 48,4% | 54,8% | 53,5% |

Draft przesuwa szansę o 5+ punktów w ok. 1 grze na 4, a o 8+ w ok. 1 grze na 10. W tych grach drużyna słabsza „na papierze”, ale z lepszym draftem, wygrywa częściej, niż przegrywa, mniej więcej tak, jak przewidywał model.

### 4. Ogólnie: draft to mały dodatek

Test, 17.09 – 15.11.2026, 1 104 gry:

| model | log-loss | trafność |
|---|---|---|
| zawsze ta sama szansa dla strony Blue | 0,692 | 52,5% |
| siła drużyn | 0,598 | 66,1% |
| siła drużyn + draft | **0,594** | **67,2%** |

Zysk z draftu w log-loss (minus = draft pomaga):

| okres | zysk | przedział 95% |
|---|---|---|
| kontrolny | −0,0054 | od −0,0075 do −0,0031 |
| validation | −0,0060 | od −0,0084 do −0,0035 |
| test | −0,0036 | od −0,0097 do +0,0025 |

Draft daje ok. 4–6% całej poprawy, jaką model osiąga ponad zgadywanie. Efekt jest mały, ale powtarza się w każdym okresie.

### 5. Worlds 2026: za mało gier, żeby coś powiedzieć

110 gier: trafność 60,0% bez draftu i 63,6% z draftem, ale log-loss praktycznie bez zmian (0,6334 → 0,6338). Na 110 grach nie da się ani potwierdzić, ani wykluczyć efektu draftu.

### 6. Co nie zadziałało

Każdy z tych pomysłów sprawdziłem tą samą metodą, na dwóch okresach przed testem:

| pomysł | wynik |
|---|---|
| duety (bot + support, jungle + mid, top + jungle) | nic ponad pojedyncze postacie |
| całe piątki | 92% piątek w 2026 to piątki, których wcześniej nie było |
| blind pick vs counter pick | średnio tylko ±0,3–0,5 pkt, jako cecha nic nie daje |
| first pick | efekt zmienia znak między okresami, pogarsza predykcje |
| kompozycja (tank, engage, typ obrażeń) | różnice poniżej 1 punktu, nic nie daje |

**Wniosek:** w danych zawodowych draft to głównie to, **które postacie są akurat mocne**, plus trochę kontr.

### 7. Postacie, które wygrywały ponad stan (15.11.2026)

Siła postaci = o ile punktów procentowych częściej drużyny z nią wygrywały, niż przewidywał ich rating. Nowsze patche ważą więcej. Uwzględnione są postacie z co najmniej 300 grami.

| najmocniejsze | siła | najsłabsze | siła |
|---|---|---|---|
| Cassiopeia | +3,7 | Azir | −4,1 |
| Qiyana | +3,5 | Mel | −3,8 |
| Ashe | +3,0 | Pantheon | −3,0 |

## Słabe strony i odpowiedzi

| zarzut | co sprawdziłem | wynik |
|---|---|---|
| test jest za mały | ile gier potrzeba; mecze 50/50 z trzech okresów | efekt 0,005 wymaga ok. 3 400 gier, 0,0036 ok. 6 500; wynik dla meczów 50/50 trzyma się bez validation |
| siła postaci miesza ligi | siła postaci osobno w topowych ligach i w reszcie | zgodność 0,93 po uwzględnieniu szumu; Azir w topie nawet gorszy |
| play-offy to inne mecze | draft w play-offach i w sezonie zasadniczym | działa tak samo; w play-offach jest tylko więcej meczów 50/50 |
| wynik to zasługa regresji | ten sam przepis z 8 ustawieniami LightGBM | kierunek ten sam (53,5–55,6%), siła trochę mniejsza niż w regresji (55,8%) |
| coroczny reset | zmiany składów; start sezonów 2025 i 2026 z wagami z końca roku | trafność w styczniu bez zmian; draft pomaga od pierwszego miesiąca |
| gracz i postać (mastery) | komfort gracza na postaci | nic ponad ogólne doświadczenie gracza |
| brak kursów | — | nie wiadomo, czy model bije rynek |

**Test jest za mały.** Na teście przedział dla zysku z draftu obejmuje zero. Przy 1 104 grach błąd standardowy to ok. 0,0031. Żeby z 80% szansą wykryć efekt 0,005 (jak w okresie kontrolnym i validation), potrzeba ok. 3 400 gier. Dla efektu 0,0036 (jak na teście) potrzeba ok. 6 500, czyli ok. pół roku sezonu. Testu nie da się powiększyć, więc odpowiedzią jest test na żywo w 2027, z liczbą gier ustaloną z góry. Główny wynik o meczach 50/50 opiera się na trzech okresach, a nie na samym teście.

**Siła postaci miesza ok. 50 lig.** Zarzut: postacie trudne w grze, jak Azir, mogą być zaniżane przez słabsze ligi. Siła postaci to wynik ponad rating, a rating zna siłę ligi. Sprawdziłem to też wprost, porównując siłę postaci w topowych ligach (LCK, LPL, LEC, LCS, LTA, LCP, CBLOL, turnieje międzynarodowe) i w reszcie:
- zgodność między grupami to 0,54,
- ale nawet dwie losowe połowy tej samej grupy zgadzają się tylko na ok. 0,56–0,61,
- po uwzględnieniu tego szumu zgodność wynosi 0,93.

Prawie cała różnica to szum. Azir: −4,9 ± 3,0 pkt w topie i −3,5 ± 2,1 pkt w reszcie, więc w topie wypada nawet trochę gorzej. Osobne modele dla lig miałyby za to za mało danych: w 2025 LCK rozegrała 555 gier, a LEC 308, na 173 postacie.

**Coroczny reset i zmiany składów.** Między sezonami drużyna z najwyższej ligi wymienia średnio 2,3–2,6 z 5 graczy, a ok. połowa wymienia 3 lub więcej. Rating liczę jednak dla graczy, nie dla drużyn, więc nowy skład od pierwszej gry ma siłę z historii swoich graczy, także tych z innych lig. Sprawdziłem to tak, jak będzie wyglądał test na żywo, czyli z wagami modelu z końca roku:
- siła drużyn trafia w styczniu 66,2% (2025) i 65,6% (2026), prawie tyle samo co średnio w sezonie (66–67%),
- draft w styczniu–lutym podnosi trafność o 1,4 punktu w obu latach,
- wagi modelu prawie się nie zmieniają: waga ratingu 0,86 / 0,87 / 0,85 dla modeli z końca 2024, końca 2025 i listopada 2026.

Najmniej pewne są drużyny z wieloma debiutantami, bo model poznaje ich siłę dopiero z kolejnych gier.

**Gracz i postać.** Model nie wie, czy postać wybiera specjalista. Liczbę gier gracza na danej postaci sprawdziłem już wcześniej. Gdy model znał ogólne doświadczenie gracza, nic nie dodawała. Mam jednak tylko gry zawodowe, bez gier rankingowych (soloQ). Postacie w soloQ są grane inaczej niż na scenie, ale niektóre matchupy przenoszą się między poziomami. Dlatego soloQ to kandydat na tło dla kontr, a nie dla siły postaci.

**Brak kursów.** Nie twierdzę, że model bije bukmacherów, i tak zostaje. Kursy przed meczem są zresztą ustalane przed draftem, więc mogłyby ocenić tylko część modelu opartą na sile drużyn. Liczba do porównania jest gotowa: sama siła drużyn trafia zwycięzcę serii Bo3 w 73,4% (1 656 serii, validation) i 79,3% (213 serii, test). Darmowego zbioru kursów na LoL nie znalazłem.

**Mecze między ligami.** Rating najsłabiej zna mecze między ligami, zwłaszcza między akademiami. Największe pomyłki modelu to właśnie takie mecze, a nie błędy draftu.

## Co dalej

- **Test na żywo 2027.** Kod i wagi modelu zamrożone przed pierwszym meczem sezonu, plan zapisany z góry. Koniec po 6 500 grach albo 31 sierpnia 2027, zależnie od tego, co nastąpi wcześniej. Główne liczby: zysk z draftu w log-loss i wynik strony draftu w odwróconych meczach 50/50.
- **Ranking przed sezonem:** siła nowych składów z historii graczy, zanim zagrają pierwszy mecz.
- **SoloQ jako tło dla kontr:** rzadkie pary postaci ściągane do wyniku z wysokiego soloQ zamiast do zera.

## Projekt

- Kod i notatniki: [github.com/Witekko/lol-draft-predictor](https://github.com/Witekko/lol-draft-predictor). Liczby z tego tekstu pochodzą z notatników 06 (test), 08 (dashboard, mecze 50/50) i 09 (słabe strony).
- Dashboard (ranking drużyn, predykcje meczów z rozbiciem, symulator draftu): *link po wdrożeniu*
- Narzędzia: Python, DuckDB, dbt, pandas, scikit-learn, Streamlit, pytest

*Dane meczowe: Oracle's Elixir. Ikony postaci: Riot Data Dragon. LoL Draft Predictor isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc. Projekt nie jest narzędziem do zakładów.*
