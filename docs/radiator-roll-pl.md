# Ile dodatkowej powierzchni radiatora warto zabrać na orbitę?

**Starlitics · 14 grudnia 2026 · eksperyment obliczeniowy, przed recenzją**

Dwie płyty mają odprowadzać 175 kW ciepła na tej samej orbicie. Obie stale ustawiają się krawędzią do Słońca. Co zmieni obrót wokół kierunku do Słońca, jeśli uwzględnimy jednocześnie podczerwień Ziemi i kierunki przelotu obiektów z katalogu?

![Porównanie po wyrównaniu chłodzenia](radiator-equal-heat.png)

## Co wynika z porównania

Dla płyty o temperaturze 60°C, zdolnej odprowadzać 175 kW nawet przy maksymalnym dopływie ziemskiej podczerwieni w tym modelu, potrzeba 152,4 albo 162,6 m². W drugim wariancie płacimy 6,7% większą powierzchnią fizyczną. Średni przekrój ważony modelowanym strumieniem skatalogowanych obiektów spada ze 123,3 do 16,1 m², o 87%. Wielkości w tabelach są zaokrąglone po wykonaniu obliczeń.

| Co zakładamy o strumieniu przed rzutowaniem | Zmiana efektywnego przekroju większej płyty |
|---|---:|
| Kierunki z modelu opartego na katalogu | −87,0% |
| Połowa tak jak w modelu, połowa izotropowo | −51,2% |
| Jednakowy strumień ze wszystkich kierunków | +6,7% |

Mieszanka to test wrażliwości. Nie szacujemy udziałów obu populacji. W wariancie izotropowym średni rzut cienkiej dwustronnej płyty to połowa jej pola dla każdego ustawienia. Wtedy powiększenie powierzchni staje się wadą. Wyniku 87% nie można przypisać zmianie liczby awarii, przebić ani kolizji całego pojazdu. Nie ustaliliśmy, czy rzeczywisty satelita może wykonać oba profile orientacji.

## Skąd bierze się koszt cieplny

![Sezonowe porównanie tej samej płyty](radiator-roll.png)

Najpierw utrzymujemy **stałe 160 m²**, aby oddzielić efekt orientacji od zmiany rozmiaru. Przyjmujemy cienką, dwustronną płytę na kołowej orbicie 575 km o inklinacji 97,7°, z węzłem wstępującym o 18.00 lokalnego czasu słonecznego. To idealizacja utrzymująca geometrię względem Słońca przez rok. Liczby 160 m² i 175 kW są scenariuszem w skali publicznie omawianych projektów. 175 kW oznacza tu zadane ciepło odpadowe. Nie rekonstruujemy projektu ani telemetrii SpaceX.

Niech s wskazuje Słońce, a r lokalny zenit. Normalna pierwszej płyty to unormowany iloczyn wektorowy s × r. Krawędź tej płyty jest skierowana ku środkowi Ziemi. Druga normalna to unormowane r − (r · s)s. Z dwóch stron drugiej płyty jedna jest zwrócona możliwie blisko nadiru. Obie normalne są zawsze prostopadłe do s. Są to dwa zmieniające się w czasie ustawienia odniesienia, odległe o 90° w każdej chwili. Nie dowodzimy globalnej optymalności żadnego z nich.

| Ustawienie względem Ziemi | Średni przekrój ważony strumieniem | Średnia pochłaniana moc IR |
|---|---:|---:|
| Krawędzią | 129,5 m² | 17,5 kW |
| Powierzchnią możliwie blisko nadiru | 15,8 m² | 28,3 kW |

Koszt wynosi średnio **10,8 kW** dodatkowo pochłoniętego promieniowania ziemskiego. Nie jest to pomiar poboru mocy ani strat mocy obliczeniowej. Podane średnie wykorzystują równomierne próbki długości ekliptycznej Słońca, z pominięciem nierównomierności ruchu Ziemi. Sezonowe wartości dotyczą modelu, miesiące na osi są orientacyjne.

## Jak odtworzyć rachunek

Z katalogu korzystamy tylko dla klas D i C. Obejmują odłamki i oddzielone elementy. Wycinek obejmuje 1719 rekordów, w tym 1717 z dodatnim czasem pobytu w paśmie 550–600 km w obliczeniu odniesienia. Z perygeum i apogeum liczymy udział czasu wewnątrz pasma, z inklinacji rozkład szerokości geograficznej i kierunki prędkości. Przyjmujemy równomierne długości węzłów i argumenty perygeum. To syntetyczna populacja kierunków, bez propagacji rzeczywistych zbliżeń.

Dla pola A i normalnej n liczymy A Σ w |v · n| / Σ w |v|, gdzie v jest prędkością względną, a w uwzględnia czas pobytu oraz lokalną gęstość. Częstość ekspozycji termicznej ważymy czasem, bez mnożenia przez gęstość odłamków. Model uwzględnia promieniowanie całej widocznej tarczy Ziemi padające na obie strony. Ziemia jest jednorodnym emiterem lambertowskim o radiancji 239,5/π W/(m² sr). Pochłanialność i emisyjność w podczerwieni wynoszą 0,9.

Dla zadanej temperatury T w kelwinach wymagana powierzchnia to 175 000 / (2 ε σ T⁴ − q), gdzie q oznacza pochłonięte W/m². W głównym teście przyjmujemy maksymalne q dla każdego sposobu ustawienia. Dla średniej wartości q koszt powierzchni wynosi 6,3%. Dla maksimum q przy 40°C i 80°C wynosi odpowiednio 9,0% i 5,1%. Nie modelujemy albedo, cieni konstrukcji, grubości płyt, sprawności transportu ciepła, bezwładności cieplnej, układu rur, oporu atmosferycznego ani ograniczeń orientacji całego pojazdu.

**Kontrole numeryczne**

- Metoda pasów szerokości geograficznej przy 360 pasach daje 15,8 i 129,5 m². Przy 720 pasach daje 16,1 i 128,4 m². Dodatkowa całka po 256 względnych długościach węzłów, z wagą odwrotnie proporcjonalną do sinusa kąta między płaszczyznami, daje 16,1 i 128,3 m². Obie metody mają te same dane wejściowe i założenie o losowych węzłach. Skończony krok ogranicza osobliwość prawie współpłaszczyznowych orbit.
- Dla stałych 160 m² w pasmach o szerokości 50, 20, 5 i 1 km spadek przekroju wynosi 87,8–87,9%. Przesunięcie węzła o godzinę w jedną lub drugą stronę daje 85,9%. Dla samych obiektów D zmiana wynosi 87,8%.
- Drugie całkowanie tarczy Ziemi, bez analitycznej średniej po azymucie, różni się o mniej niż 0,001 kW w 11 punktach kontrolnych. Tak mały błąd numeryczny nie określa dokładności modelu fizycznego.

W katalogu głównym, w środowisku z NumPy, pandas i Matplotlib, wystarczą poniższe polecenia.

```sh
python scripts/22_radiator_roll.py
python scripts/23_radiator_figure.py
```

[Wyniki i parametry](../results/radiator_roll.json) zawierają obie metody, warianty, przebiegi sezonowe i próbki co 5° obrotu. W pliku oba warianty występują w kolejności 0° (powierzchnią ku Ziemi), 90° (krawędzią ku Ziemi). [Wycinek GCAT](../data/reference/gcat-radiator-20261210.csv) umożliwia obliczenia bez pobierania zmiennego katalogu. Opcja `--extract` wymaga pełnej zgodnej migawki w `data/external/gcat-currentcat.tsv` i weryfikuje skrót SHA-256.

## Co warto opublikować i co trzeba jeszcze sprawdzić

Znane są osobno wpływ orientacji na trafienia oraz wpływ widoku Ziemi na chłodzenie. Propozycją do sprawdzenia jest **ilościowe zestawienie obu efektów przy identycznym wymaganiu cieplnym i stałym warunku krawędzi do Słońca**. Pierwszeństwo pozostaje nieustalone.

1. Zastąpić katalog kierunkowymi strumieniami NASA ORDEM i ESA MASTER dla rozmiarów 1–3 mm, 3–10 mm i 1–10 cm. Oddzielić meteoroidy. Powtórzyć całkę dla prędkości, kąta i lokalnej fazy orbity. Opublikować rozbieżności.
2. Dodać ziemskie albedo i rzeczywiste ograniczenia obrotu. Sprawdzić, czy przewaga pozostaje przy tej samej wydajności chłodzenia, limitach temperatury i masie całego układu.
3. Zastosować model przebicia dla materiału, osłon i rozmieszczenia kanałów. Dopiero wtedy można badać utratę chłodzenia po trafieniu. Jeśli korzystne ustawienie okaże się niewykonalne lub nie zmniejszy spodziewanej liczby przebić, opublikować również ten wynik.

## Źródła i prawa do danych

- [J. McDowell, General Catalog of Artificial Space Objects](https://www.planet4589.org/space/gcat/index.html), [opis kolumn](https://planet4589.org/space/gcat/web/cat/curcols.html), currentcat z 10 grudnia 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Wycinek zawiera cztery kolumny po filtracji, bez nazw i identyfikatorów. Opracowanie i wykresy Starlitics.
- [ESA, MOTECUSOMA](https://climate.esa.int/de/Cross-ECV-Projekte/motecusoma/about_motecusoma/) podaje globalny strumień promieniowania długofalowego. [NIST, stała Stefana–Boltzmanna](https://physics.nist.gov/cgi-bin/cuu/Value?sigma).
- [NASA, Investigation of Orbital Debris Impacts on Shuttle Radiator Panels](https://ntrs.nasa.gov/citations/20090017679). [C. Lewicki, Heat rejection in vacuum](https://watts-to-space.chrislewicki.com/index.html) omawia rozmiary i orientację radiatorów w projektach obliczeń orbitalnych. [ICEF, rozdział o chłodzeniu](https://icef.go.jp/wp-content/themes/icef_new/pdf/roadmap/2026/ICEF%20SBDC%20Roadmap%20Ch1.3%20Cooling%20Nov%202026.pdf) omawia też wpływ manewrów na chłodzenie.
