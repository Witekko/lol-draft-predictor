# Ile wart jest draft w profesjonalnym League of Legends?

Przed każdą grą drużyny na zmianę banują i wybierają postacie. Komentatorzy potrafią mówić o tym przez kwadrans, a kibice są pewni, że „ten draft wygrał mecz”. Sprawdziłem na 30 tysiącach gier zawodowych, ile draft naprawdę dodaje do przewidywania zwycięzcy, gdy znamy już siłę obu drużyn.

## W skrócie

- **Ogólnie draft dodaje mało.** Wynik zależy głównie od tego, kto gra. Draft podnosi trafność modelu o ok. 1 punkt procentowy: z 66,1% do 67,2% na teście z jesieni 2026.
- **W wyrównanych meczach ligowych draft znaczy wyraźnie więcej.** Gdy drużyny mają prawie równe szanse, trafność rośnie z 52,7% do 56,5%, a poprawa jakości predykcji jest ok. 3 razy większa niż w meczach z wyraźnym faworytem.
- **Duże przesunięcia z draftu są prawdziwe.** Gdy draft przesuwa szansę o 8 punktów lub więcej, strona z lepszym draftem wygrywa 56–59% gier, choć z samej siły drużyn miała ok. 46%.
- **Na Worlds 2026 zysku z draftu nie dało się wykryć,** ale to tylko 110 gier.
- **Duety, kolejność wyborów i typ kompozycji nic nie dodały** ponad to, które postacie są akurat mocne.

## Dane

- **Źródło:** [Oracle's Elixir](https://oracleselixir.com/), pliki z meczami zawodowymi.
- **Zakres:** 30 066 gier od stycznia 2024 do 15 listopada 2026, ok. 50 lig rocznie: od LCK i LPL po ligi regionalne i akademie, plus MSI, EWC i Worlds.
- **Podział w czasie:**
  - nauka modelu: do marca 2026,
  - wybór modelu (validation): kwiecień – połowa września 2026, 6 398 gier,
  - test: 17 września – 15 listopada 2026, 1 104 gry, w tym Worlds 2026.

Test otworzyłem **jeden raz**, po zapisaniu planu oceny. Po otwarciu niczego w modelu nie zmieniałem.

## Model w skrócie

Regresja logistyczna na czterech liczbach. Każdą liczymy wyłącznie z gier rozegranych **przed** danym meczem:

1. **Rating drużyny:** Elo pięciu graczy plus siła ich ligi (piramida: LCK, LCK CL, …), bo drużyny z różnych lig spotykają się rzadko.
2. **Doświadczenie:** ile gier zawodowych mają gracze.
3. **Siła postaci:** jak często drużyny z daną postacią wygrywają **więcej, niż przewidywał ich rating**. Postać wybierana tylko przez silne drużyny nie dostaje premii za ich siłę. Stare patche tracą wagę, a rzadkie postacie są ściągane do zera.
4. **Kontry:** to samo dla par postaci przeciwników.

Każdą predykcję da się rozłożyć na części: strona mapy, siła drużyn, siła postaci, kontry. Dzięki temu widać wprost, ile dał draft.

## Wyniki

### 1. Ogólnie: draft to mały dodatek

Test, 17.09 – 15.11.2026, 1 104 gry:

| model | log-loss | trafność |
|---|---|---|
| zawsze ta sama szansa dla strony Blue | 0,692 | 52,5% |
| siła drużyn | 0,598 | 66,1% |
| siła drużyn + draft | **0,594** | **67,2%** |

Draft daje ok. 4–6% całej poprawy, jaką model osiąga ponad zgadywanie. Na teście zysk w log-loss to −0,0036, z przedziałem od −0,0097 do +0,0025. Kierunek jest ten sam co w okresie wyboru modelu (−0,0060, przedział cały poniżej zera).

### 2. Gdzie draft znaczy najwięcej: wyrównane mecze w jednej lidze

Turnieje międzynarodowe są rzadkie. Większość gier to zwykłe mecze ligowe, często między drużynami o podobnej sile. Podzieliłem gry ligowe (bez pucharów i turniejów międzynarodowych) według tego, ile faworyt miał **z samej siły drużyn**. Tę liczbę znamy przed draftem.

Okres wyboru modelu, kwiecień – wrzesień 2026, 5 828 gier ligowych:

| faworyt z siły drużyn | gier | trafność bez draftu | trafność z draftem | zmiana log-loss (minus = draft pomaga) |
|---|---|---|---|---|
| 50–55% (prawie równe drużyny) | 965 | 52,7% | **56,5%** | **−0,010** (od −0,018 do −0,003) |
| 55–60% | 897 | 55,4% | 55,6% | −0,005 |
| 60–70% | 1 541 | 63,9% | 64,1% | −0,007 |
| ponad 70% | 2 425 | 78,8% | 78,8% | −0,003 |

- **W prawie równych meczach** draft podnosi trafność o ok. 4 punkty, a log-loss poprawia się ok. 3 razy bardziej niż w meczach z wyraźnym faworytem.
- **Przy faworycie 70%+** draft prawie nigdy nie zmienia, kto jest faworytem. Poprawia tylko pewność predykcji.
- **Ligi główne** (LCK, LPL, LEC, LCS), mecze z faworytem do 60%: trafność z draftem rośnie z 51,3% do 57,3% (468 gier). Na takiej próbie przedział dla log-loss obejmuje jeszcze zero.
- **Test:** w meczach 50–55% trafność rośnie z 50,5% do 55,7%. To tylko 97 gier, więc ten wynik sam w sobie nic nie potwierdza, ale kierunek jest ten sam.

Ok. 1/6 meczów ligowych to mecze prawie równych drużyn, a 1/3 to mecze z faworytem do 60%.

### 3. Duże przesunięcia z draftu się sprawdzają

Dla każdej gry patrzę na stronę, którą draft faworyzuje: jej szansa bez draftu, z draftem i to, jak często naprawdę wygrała.

| draft przesunął szansę o | gier (validation / test) | szansa bez draftu | szansa z draftem | naprawdę wygrała |
|---|---|---|---|---|
| 8+ punktów | 624 / 87 | 46,5% / 45,2% | 56,7% / 55,2% | **59,1% / 56,3%** |
| 5–8 punktów | 1 165 / 200 | 49,6% / 48,4% | 55,9% / 54,8% | 54,1% / 53,5% |

Draft przesuwa szansę o 5+ punktów w ok. 1 grze na 4, a o 8+ w ok. 1 grze na 10. W tych grach drużyna słabsza „na papierze” z lepszym draftem wygrywa częściej, niż przegrywa, mniej więcej tak, jak przewidywał model.

### 4. Worlds 2026: bez wykrywalnego zysku

110 gier: trafność 60,0% bez draftu i 63,6% z draftem, ale log-loss praktycznie bez zmian (0,6334 → 0,6338). Na 110 grach nie da się ani potwierdzić, ani wykluczyć efektu draftu. Turnieje międzynarodowe są do tego najtrudniejsze dla ratingu, bo drużyny z różnych regionów grają ze sobą rzadko.

### 5. Co nie zadziałało

Każdy z tych pomysłów sprawdziłem tą samą metodą, na dwóch okresach przed testem:

| pomysł | wynik |
|---|---|
| duety (bot + support, jungle + mid, top + jungle) | nic ponad pojedyncze postacie |
| całe piątki | 92% piątek w 2026 to piątki, których wcześniej nie było |
| blind pick vs counter pick | średnio tylko ±0,3–0,5 pkt, jako cecha nic nie daje |
| first pick | efekt zmienia znak między okresami, pogarsza predykcje |
| kompozycja (tank, engage, typ obrażeń) | różnice poniżej 1 punktu, nic nie daje |

Ciekawostka: niektóre postacie wyraźnie tracą, gdy są wybierane „w ciemno”, przed przeciwnikiem na tej samej linii. K'Sante jako blind pick wygrywał ok. 5–6 punktów rzadziej, niż wynikało z siły drużyn. Takich postaci jest jednak za mało, żeby poprawić model jako całość.

**Wniosek:** w danych zawodowych draft to głównie to, **które postacie są akurat mocne**, plus trochę kontr.

### 6. Postacie, które wygrywały ponad stan (15.11.2026)

Siła postaci = o ile punktów procentowych częściej drużyny z nią wygrywały, niż przewidywał ich rating. Nowsze patche ważą więcej. Uwzględnione są postacie z co najmniej 300 grami.

| najmocniejsze | siła | najsłabsze | siła |
|---|---|---|---|
| Cassiopeia | +3,7 | Azir | −4,1 |
| Qiyana | +3,5 | Mel | −3,8 |
| Ashe | +3,0 | Pantheon | −3,0 |

### 7. Całe serie przed meczem

Kursy bukmacherów przed meczem dotyczą całej serii i są ustalane przed draftem. Żeby mieć z nimi wspólną miarę, zamieniłem szansę na jedną mapę (z siły drużyn) na szansę wygrania serii. Na przykład 60% na mapę to 64,8% na Bo3 i 68,3% na Bo5.

Sama siła drużyn trafia zwycięzcę serii Bo3 w 73,4% (1 656 serii, validation) i 79,3% (213 serii, test). Porównanie z kursami czeka na dane: nie ma darmowego, gotowego zbioru kursów na LoL.

## Ograniczenia

- **Siła postaci to średnia ze wszystkich drużyn zawodowych.** Model nie wie, czy konkretny gracz dobrze gra daną postacią, ani jak drużyna rozgrywa kompozycję.
- **Rating słabo zna mecze między ligami,** zwłaszcza między akademiami. Największe pomyłki modelu to mecze akademii, a nie błędy draftu.
- **Wynik dla wyrównanych meczów pochodzi z okresu wyboru modelu.** Test potwierdza kierunek, ale jest za mały, żeby potwierdzić wielkość efektu. Podział według siły drużyn był jeden i ustalony z góry, a model się nie zmienił.
- **Dane kończą się 15.11.2026.**

## Co dalej

- **Test na żywo w sezonie 2027:** predykcje zapisywane przed meczami, z datą w repozytorium.
- **Porównanie z kursami** na poziomie całych serii, jeśli uda się legalnie zdobyć historię kursów.

## Projekt

- Kod i notatniki: [github.com/Witekko/lol-draft-predictor](https://github.com/Witekko/lol-draft-predictor)
- Dashboard (ranking drużyn, predykcje meczów z rozbiciem, symulator draftu): *link po wdrożeniu*
- Narzędzia: Python, DuckDB, dbt, pandas, scikit-learn, Streamlit, pytest

*Dane meczowe: Oracle's Elixir. Ikony postaci: Riot Data Dragon. LoL Draft Predictor isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc. Projekt nie jest narzędziem do zakładów.*
