# Zkušební partie Portable Deck

Odehráno přes akce `SessionController` v Pythonu 3.11. Předání tahu
probíhalo přes vývojové CLI (`end`, `ready`) se zapnutým potvrzením.
Během předání byl příkaz `show` odmítnut a tah se posunul až po potvrzení.
Pohledy hráčů byly kontrolovány přes `build_player_session_view`, veřejná
historie přes `history` a `game_log`. Místa u stolu i volby hráčů
obsluhoval jeden testovací skript. Grafické rozhraní se ručně nehrálo.
Pevné seedy slouží k reprodukci a aplikace provedla vlastní počáteční
zamíchání. Označení P1, P2 a P3 odpovídají výchozím hráčům.

## Poker — Texas Hold’em, tři hráči

**Nastavení.** `decks/demodeck.json` (52 karet), seed 0, dvě karty do ruky,
soukromé ruce, žetonové účty, minimální sázka 1, částečná výplata, potvrzování
výplaty vypnuté. Zapnuto položení karet z balíčku lícem dolů, veřejné vyložení
jedné i více karet z balíčku a odhalení vlastní ruky. Pro test sázek byl P1
na buttonu, P2 platil small blind 1 a P3 big blind 2. Výchozí rozdávání
aplikace začíná u P1 a obchází hráče po jedné kartě. Pozice buttonu pořadí
rozdávání neřídí.

**Běžné rozdání.** Při startu měl každý dvě neveřejné karty, v dobíracím
balíčku zbylo 46 karet a log neobsahoval žádnou z rozdaných karet.
Z počátečních 100 žetonů na hráče vložili P2 a P3 blindy. P1 dorovnal za 2,
P2 za 1 a P3 zahrál check. Poté proběhl flop, turn a river s checky.
Před každou ulicí byla vrchní karta odložena lícem dolů a její identita
zůstala skrytá v pohledu soupeře i v logu. Veřejný stůl ukázal postupně
Q♣, 3♥, Q♦, 2♥, J♣. Při showdownu měl P1 4♣ 4♦, P2 A♥ A♣ a P3 8♦ 9♥.
Vyhrál P2 s esy a dámami. Výplata 6 žetonů vyprázdnila bank a účty
skončily na **98 / 104 / 98**.

**První krok vyžadující ruční postup.** Po čerstvém rozdání aplikace sama
nevybere blindy ani nerozjede sázkovou fázi. Pro reprodukci založte partii
s nastavením výše a po rozdání sledujte bank a aktuálního hráče. Od
herního režimu Hold’em by se očekávalo zaúčtování blindů a první akce
hráče za big blindem. V testu se blindy vložily ve správném pořadí
a checky se simulovaly předáním tahu. Hráči hlídali uzavření sázek před
každou ulicí a odhalili ruce až po poslední ulici. Odložení vrchní
karty nemíchalo zbytek balíčku.

### Samostatné rozdání — all-in a dílčí bank (F40)

**Nastavení a reprodukce od čerstvé partie.** Stejný balíček, seed i
nastavení, jen počáteční účty 40. Dokupte P1 a P3 po 60. Po blindech
1 a 2 vložte v pořadí P1 → P2 → P3 dalších 100, 39 a 98. Celkové
vklady jsou 100 / 40 / 100, zůstatky 0 / 0 / 0 a společný bank 240.
Další sázka 1 byla odmítnuta a bank se nezměnil. Dohrajte stůl se třemi
skrytými odloženými kartami a odhalte ruce až při showdownu.

**První chybějící krok F40.** Po třetím all-inu aplikace eviduje jediný
bank 240. Očekávané účtování je hlavní bank 120 (3 × 40, oprávněni
P1, P2 i P3) a vedlejší bank 120 (2 × 60, oprávněni P1 a P3).
Aplikace způsobilost k výplatě jednotlivých banků nepočítá.

**Ruční vyúčtování a výsledek.** Ze zaznamenaných vkladů byly vypočteny
oba banky. P2 vyhrál hlavní bank. P1 se dvěma páry porazil P3 s jedním
párem ve vedlejším banku. Akce `take_partial_pot` vyplatila P2 120
a ponechala 120, akce `take_pot` vyplatila zbytek P1. Konečné účty
**120 / 120 / 0**, bank 0, součet 240. Ruční výpočet pracoval jen
s veřejnými vklady a pořadím sázek, karty se porovnaly až po riveru.
Výplaty nezměnily karty ani jejich pořadí.

## Sushi Go! — základní hra, tři hráči (F12–F13)

**Nastavení.** Dočasný balíček 108 karet podle [pravidel Gamewright](https://www.gamewright.com/product/Sushi-Go),
seed 12, 9 karet na osobu ve třech kolech, vždy vlevo P1 → P2 → P3 → P1.
Zapnuto speciální rozdávání všem, vykládání lícem dolů, otáčení a braní
karet ze stolu a ruční úklid stolu. Limity stolu a tahu vypnuté.
Chopsticks se v tomto průchodu neaktivovaly. Pořadí typů v testovacím
balíčku bylo Tempura ×14, Sashimi ×14, Dumpling ×14, Maki 1 ×6,
Maki 2 ×12, Maki 3 ×8, Egg ×5, Salmon ×10, Squid ×5, Pudding ×10,
Wasabi ×6, Chopsticks ×4. V každém tahu byl zvolen index
`(index hráče + počet karet v ruce + index kola) % počet karet v ruce`
s indexy od nuly.

**První zastavení, F12.** V čerstvé partii vyložte po jedné kartě lícem
dolů za P1, P2 a P3, mezi hráči potvrďte předání. Všechny volby jsou
skryté i před ostatními hráči a jejich identita se neobjeví ve veřejné
události. Otočte první kartu. Je veřejná, zatímco druhá a třetí
zůstávají zakryté. Očekávaný výsledek je společné odhalení všech tří
zamčených voleb v jediném kroku. Ruční otočení po jedné kartě
zachovalo okamžik rozhodnutí, protože všichni měli vybráno dřív, než
se ukázala první karta. Doslovnou současnost zobrazení nezachovalo.

**F13 a ověřený ruční postup.** Po prvním odhalení má každý osm karet.
Očekávaný výsledek je předání všech tří zbývajících rukou vlevo bez
zpřístupnění příchozích karet před odevzdáním těch vlastních. Aplikace
nemá společnou rotaci rukou. Po odhalení hráči své zbytky vyložili do
tří oddělených skupin lícem dolů v pořadí z ruky. Až když byly všechny
ruce prázdné, P1 převzal skupinu od P3, P2 od P1 a P3 od P2.
Před převzetím byly všechny skupiny skryté a veřejné události jejich
identity neobsahovaly. Po předání šlo každou ruku porovnat s původní
skupinou včetně pořadí. Před další volbou muselo skončit celé předání.
Hráči sami hlídali příslušnost skupin a fáze. Balíček během draftu
zůstal ve stejném pořadí a další kolo dostalo následujících 27 karet
bez přimíchání karet z předchozího kola.

**Výsledek.** Dokončena tři kola, celkem 27 výběrů na hráče a 24
fází předávání vlevo (72 jednotlivých rukou). Po kolech byl stůl uklizen a pudinky se
započítaly až na konci. Body P1 / P2 / P3 za kola byly **7 / 14 / 9**,
**14 / 9 / 15** a **19 / 15 / 11**. Počty pudinků **3 / 2 / 4**
přidaly **0 / −6 / +6**. Konečný stav **40 / 32 / 41**, vyhrál P3.
V balíčku zbylo 27 karet.

## CABO — standardní varianta, dva hráči (F01–F03)

**Nastavení.** Použit zástupný standardní balíček `decks/demodeck.json`,
seed 0, prázdné ruce, osm počátečních karet rovnou lícem dolů na
stole ve dvou řadách po čtyřech. Horní řada patří P1 a spodní P2.
Zapnuto umisťování, přesun jednotlivých karet na stole, volba Swap
pro obsazenou pozici, braní ze stolu, otáčení a hra lícem dolů.
Přesun sekvencí byl vypnutý. Scénář izoloval efekty Peek, Spy a Swap
podle [pravidel vydavatele](https://www.cabogame.com/how-to-play).
Efekty se zkoušely přímo, bez dobírání spouštěcích karet a bodování partie.

**První zastavení, soukromé nahlédnutí (F02).** V čerstvé partii vyberte za
P1 první zakrytou kartu horní řady. Očekávané nahlédnutí ukáže kartu
jen P1 a ponechá ji zakrytou ve slotu, bez identity v logu.
Běžné otočení ji ukázalo také P2 a zapsalo identitu do logu. Tento
běh byl ukončen a další kroky proběhly v nové partii.

**Slepé prohození od čerstvé partie (F03).** Vyberte první kartu z každé
řady a zkuste tu horní přesunout přímo na obsazený spodní slot.
Přesun byl odmítnut. Volba Swap vyžaduje kartu z vlastní ruky,
zatímco očekávaná akce vymění dvě zakryté karty na stole bez
odhalení. Ruční postup přesunul horní kartu do volného pátého
slotu horní řady, spodní do uvolněného horního slotu a odloženou
zpět do uvolněného spodního slotu. Obě identity zůstaly skryté v
každém kroku, pozice se prohodily a dobírací balíček se nezměnil.
Po předání tahu viděl P2 všech osm karet zakrytých. Veřejný log
obsahoval tři přesuny a začátek tahu P2 bez identit. Výměna
vyžadovala tři akce v jednom tahu. Stejně prošla výměna druhých
slotů obou řad přes volné místo nad horním slotem, tentokrát
s následnou kontrolou pohledu P1.

**Soukromá oklika a kontrola po předání.** P2 vzal zakrytou kartu
z prvního slotu soupeřovy řady do vlastní prázdné ruky, prohlédl ji
a vrátil lícem dolů na stejnou pozici. P1 ji během toho ve svém
pohledu neviděl. Totéž bylo ověřeno za P1 s vlastní zakrytou
kartou. Oba hráči dokončili vrácení před předáním tahu. Identita
se do veřejného logu nezapsala ani při braní, ani při vrácení.
Porovnání obsahu podle pozic i pořadí dobíracího balíčku souhlasilo
se stavem před nahlédnutím. Oklika dočasně uvolní slot a spotřebuje
běžnou akci zahrání, proto závisí na příslušných oprávněních a
dostupném limitu zahrání.

**Viditelnost a oprávnění (F01).** V čerstvé partii se stejným
nastavením vidí oba hráči osm rubů. Povolení braní a přesunu
současně umožňuje aktuálnímu hráči manipulovat v obou řadách.
Očekávaná pravidla by mohla zvlášť povolit Peek na vlastní kartě,
Spy na soupeřově a Swap bez prozrazení hodnot kteréhokoli slotu.
Příslušnost řad a okamžik použití schopnosti během testu hlídali
hráči, protože volby společného stolu tato oprávnění po slotech
nevynucují.

### Opakování scénáře po opravě F02

Se stejným balíčkem, seedem 0 a dvěma řadami po čtyřech zakrytých
kartách P1 příkazem `peek-table 1` nahlédl do své první karty.
Po potvrzeném předání tahu P2 stejným příkazem nahlédl do téže karty
ze soupeřovy řady. Během předávání náhled nebyl dostupný. Oba pohledy
na stůl stále ukazovaly osm rubů na původních pozicích. Identitu
obsahovala pouze soukromá odpověď, veřejný log ji neobsahoval a
pořadí dobíracího balíčku se nezměnilo.

Nahlédnutí neuložilo kontrolní bod ani krok undo. Uložení a načtení
zachovalo rozložení, zakrytí i oprávnění k náhledu. Undo po načtení
vrátilo předání tahu. Náhled funguje i při vypnutém braní, přesouvání
a otáčení karet. U společného stolu hráči nadále hlídají příslušnost
řad a okamžik použití schopnosti.

V GUI se akce povoluje v **Special actions** volbou **Allow private peek
at a face-down table card**. V CLI ji zapne `--peek-table-card`.
Příkaz `peek-table CARD` používá pořadové číslo karty od jedné.

## Projektové kontroly

`python -m unittest discover -s tests` — 1 041 testů, všechny prošly.
