"""Multi Multi Analyzer 3.8, Python 3.10+, tylko biblioteka standardowa."""
import json
import tkinter as tk
from tkinter import ttk, messagebox
from urllib.request import Request, urlopen
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from html.parser import HTMLParser
import re
from itertools import combinations
from collections import Counter

URL = 'https://pewniaki.pl/assets/json/db/multi-multi/recent.json'
URL_ARCHIWUM = 'https://statyr.pl/multi-multi/wyniki'
STREFA = ZoneInfo('Europe/Warsaw')


def sprawdz(liczby):
    if len(liczby) != 20 or len(set(liczby)) != 20 or any(n < 1 or n > 80 for n in liczby):
        raise ValueError('Losowanie musi zawierać 20 różnych liczb od 1 do 80.')


def oblicz(liczby):
    sprawdz(liczby)
    s = sorted(liczby)
    pary = [(s[19-i], s[i]) for i in range(10)]
    a = sorted(x-y for x, y in pary)
    return s, pary, {'A-1': [x-1 for x in a], 'A': a, 'A+1': [x+1 for x in a]}


class TekstHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fragmenty = []

    def handle_data(self, data):
        self.fragmenty.append(data)


def pobierz_archiwum():
    """Odczytuje wyniki z tabeli ostatnich 10 tygodni serwisu Statyr."""
    req = Request(URL_ARCHIWUM, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/html'})
    with urlopen(req, timeout=25) as response:
        html = response.read().decode('utf-8', errors='replace')
    parser = TekstHTML()
    parser.feed(html)
    tekst = ' '.join(' '.join(parser.fragmenty).split())
    miesiace = {'stycznia': 1, 'lutego': 2, 'marca': 3, 'kwietnia': 4,
                'maja': 5, 'czerwca': 6, 'lipca': 7, 'sierpnia': 8,
                'września': 9, 'października': 10, 'listopada': 11, 'grudnia': 12}
    # Rozdziel według nagłówków dni, potem według losowania 1 i 2.
    dni = re.split(r'(?=(?:Poniedziałek|Wtorek|Środa|Czwartek|Piątek|Sobota|Niedziela)\s+\d{1,2}\s+\w+\s+20\d\d\s*[·\-]\s*tydzień)', tekst, flags=re.I)
    znalezione = []
    for dzien in dni:
        m = re.search(r'(\d{1,2})\s+([a-ząćęłńóśźż]+)\s+(20\d\d)\s*[·\-]\s*tydzień', dzien, re.I)
        if not m:
            continue
        numer_miesiaca = miesiace.get(m.group(2).lower())
        if not numer_miesiaca:
            continue
        for los in re.finditer(r'Losowanie\s+[12]\s*[·\-]\s*godz\.\s*(\d{1,2}):(\d\d)\s+Liczby\s+główne\s*:\s*((?:\d{1,2}\s+){19}\d{1,2})(?!\d)', dzien, re.I):
            liczby = [int(n) for n in los.group(3).split()]
            try:
                sprawdz(liczby)
                moment = datetime(int(m.group(3)), numer_miesiaca, int(m.group(1)), int(los.group(1)), int(los.group(2)), tzinfo=STREFA)
                znalezione.append((moment.timestamp(), moment.isoformat(), liczby))
            except ValueError:
                continue
    if len(znalezione) < 63:
        raise ValueError(f'Archiwum udostępniło tylko {len(znalezione)} rozpoznanych losowań (potrzeba minimum 63).')
    return znalezione


def pobierz_najnowsze():
    req = Request(URL, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
    with urlopen(req, timeout=20) as response:
        dane = json.load(response)
    losowania = dane.get('draws') if isinstance(dane, dict) else dane
    if not isinstance(losowania, list):
        raise ValueError('Nieznany format danych serwisu.')
    poprawne = []
    for rekord in losowania:
        if not isinstance(rekord, dict) or not isinstance(rekord.get('numbers'), list):
            continue
        try:
            liczby = [int(x) for x in rekord['numbers']]
            sprawdz(liczby)
            data = str(rekord.get('drawn_at') or rekord.get('date') or '')
            moment = datetime.fromisoformat(data.replace('Z', '+00:00'))
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=STREFA)
            poprawne.append((moment.timestamp(), moment.isoformat(), liczby))
        except (ValueError, TypeError, OverflowError):
            continue
    return poprawne


def pobierz_losowania():
    # Serwis recent.json nie jest pełnym archiwum. Łączymy oba źródła.
    rekordy, bledy = [], []
    for funkcja in (pobierz_najnowsze, pobierz_archiwum):
        try:
            rekordy.extend(funkcja())
        except Exception as exc:
            bledy.append(str(exc))
    if not rekordy:
        raise ValueError('Nie udało się pobrać wyników: ' + '; '.join(bledy))
    rekordy.sort(key=lambda x: x[0], reverse=True)
    # To samo losowanie w obu źródłach identyfikujemy po dacie i godzinie.
    # W razie rozbieżności nie używamy sprzecznych danych.
    unikalne, po_czasie, konflikty = [], {}, []
    for rekord in rekordy:
        klucz = round(rekord[0] / 60)
        if klucz in po_czasie:
            if sorted(po_czasie[klucz][2]) != sorted(rekord[2]):
                konflikty.append(rekord[1])
            continue
        po_czasie[klucz] = rekord
        unikalne.append(rekord)
    if konflikty:
        raise ValueError('Źródła podają różne liczby dla tej samej daty: ' + ', '.join(konflikty[:3]))
    return unikalne


def policz_wystapienia(ciagi, historia):
    licznik = Counter(n for _, _, losowanie in historia for n in losowanie)
    return {nazwa: [licznik.get(n, 0) for n in ciag] for nazwa, ciag in ciagi.items()}


root = tk.Tk()
root.title('Multi Multi Analyzer 3.8')
root.geometry('1200x760')
root.minsize(760, 540)
notebook = ttk.Notebook(root)
notebook.pack(fill='both', expand=True)
frame = ttk.Frame(notebook, padding=16)
notebook.add(frame, text='A−1, A, A+1')
pozostale_frame = ttk.Frame(notebook, padding=12)
notebook.add(pozostale_frame, text='Pozostałe liczby')
autor_frame = ttk.Frame(notebook, padding=24)
notebook.add(autor_frame, text='Autor')
ttk.Label(autor_frame, text='MULTI MULTI ANALYZER 3.8', font=('Segoe UI', 18, 'bold')).pack(anchor='w', pady=(0, 18))
ttk.Label(autor_frame, text='Autor: Wiktor Czaja', font=('Segoe UI', 13)).pack(anchor='w', pady=(0, 10))
ttk.Label(autor_frame, text='Tel.: +48 606 981 693', font=('Segoe UI', 11)).pack(anchor='w', pady=(0, 6))
ttk.Label(autor_frame, text='Email: wiktorc80@gmail.com', font=('Segoe UI', 11)).pack(anchor='w', pady=(0, 12))
ttk.Label(autor_frame, text='Program do analizy losowań Multi Multi.', font=('Segoe UI', 11)).pack(anchor='w')
ttk.Label(autor_frame, text='Wersja: 3.8  |  System: Windows 11', font=('Segoe UI', 11)).pack(anchor='w', pady=(10, 0))
ttk.Label(frame, text='MULTI MULTI ANALYZER 3.8', font=('Segoe UI', 17, 'bold')).pack(anchor='w')
ttk.Label(frame, text='Analiza A−1, A, A+1 i porównanie z 31 wcześniejszymi losowaniami').pack(anchor='w', pady=(4, 12))
wejscie = tk.StringVar()
ttk.Entry(frame, textvariable=wejscie, font=('Consolas', 11)).pack(fill='x', pady=(0, 10))
panel = ttk.Frame(frame)
panel.pack(fill='x')
status = tk.StringVar(value='Pobierz ostatnie losowanie lub wpisz 20 liczb.')
obszar = ttk.Frame(frame)
obszar.pack(fill='both', expand=True, pady=(12, 8))
wynik = tk.Text(obszar, font=('Consolas', 11), wrap='none', padx=10, pady=10)
wynik.pack(side='left', fill='both', expand=True)
scrolly = ttk.Scrollbar(obszar, orient='vertical', command=wynik.yview)
scrolly.pack(side='right', fill='y')
wynik.configure(yscrollcommand=scrolly.set)
scrollx = ttk.Scrollbar(frame, orient='horizontal', command=wynik.xview)
scrollx.pack(fill='x')
wynik.configure(xscrollcommand=scrollx.set, state='disabled')
ttk.Label(frame, textvariable=status, wraplength=900).pack(anchor='w', pady=(8, 0))
aktualne = {'liczby': None, 'znacznik': None, 'opis': ''}


def wyswietl(tekst, przewin_do_porownania=False):
    wynik.configure(state='normal')
    wynik.delete('1.0', 'end')
    wynik.insert('1.0', tekst)
    if przewin_do_porownania:
        pozycja = wynik.search('PORÓWNANIE:', '1.0', stopindex='end')
        if pozycja:
            wynik.see(pozycja)
            wynik.mark_set('insert', pozycja)
    else:
        wynik.yview_moveto(0)
    wynik.configure(state='disabled')


def tekst_podstawowy(liczby, opis):
    s, pary, ciagi = oblicz(liczby)
    linie = [opis, '', '20 LICZB POSORTOWANYCH:', ', '.join(map(str, s)), '', 'ODEJMOWANIE:']
    linie += [f'{x:2} - {y:2} = {x-y:2}' for x, y in pary]
    for nazwa, ciag in ciagi.items():
        linie += ['', nazwa + ':', ', '.join(map(str, ciag))]
    linie += ['', 'Zera i powtórzenia pozostają bez zmian.']
    return '\n'.join(linie), ciagi


def recznie():
    try:
        liczby = [int(x) for x in wejscie.get().replace(',', ' ').replace(';', ' ').split()]
        tekst, _ = tekst_podstawowy(liczby, 'DANE WPROWADZONE RĘCZNIE')
        aktualne.update(liczby=liczby, znacznik=None, opis='DANE WPROWADZONE RĘCZNIE')
        wyswietl(tekst)
        status.set('Obliczenia zakończone. Możesz porównać z 31 najnowszymi losowaniami.')
    except ValueError as exc:
        messagebox.showerror('Błąd danych', str(exc))


def automatycznie():
    status.set('Pobieranie ostatniego losowania...')
    root.update_idletasks()
    try:
        historia = pobierz_losowania()
        znacznik, data, liczby = historia[0]
        opis = f'LOSOWANIE: {data} | Źródło: pewniaki.pl'
        tekst, _ = tekst_podstawowy(liczby, opis)
        aktualne.update(liczby=liczby, znacznik=znacznik, opis=opis)
        wejscie.set(', '.join(map(str, liczby)))
        wyswietl(tekst)
        status.set('Pobrano losowanie. Kliknij „Porównaj 31 losowań”.')
    except Exception as exc:
        status.set('Nie udało się pobrać losowania.')
        messagebox.showerror('Błąd pobierania', str(exc))


def porownaj():
    if aktualne['liczby'] is None:
        messagebox.showinfo('Brak danych', 'Najpierw pobierz losowanie lub oblicz wpisane liczby.')
        return
    status.set('Pobieranie historii z dwóch źródeł i liczenie wystąpień...')
    root.update_idletasks()
    try:
        historia = pobierz_losowania()
        if aktualne['znacznik'] is None:
            porownywane = historia[:31]
            opis_historii = '31 najnowszych dostępnych losowań (tryb ręczny)'
        else:
            porownywane = [x for x in historia if x[0] < aktualne['znacznik']][:31]
            opis_historii = '31 losowań poprzedzających analizowane losowanie'
        if len(porownywane) != 31:
            raise ValueError(f'Serwis udostępnił tylko {len(porownywane)} z wymaganych 31 wcześniejszych losowań. Nie wyświetlam niepełnej analizy.')
        tekst, ciagi = tekst_podstawowy(aktualne['liczby'], aktualne['opis'])
        wystapienia = policz_wystapienia(ciagi, porownywane)
        linie = [tekst, '', '=' * 70, f'PORÓWNANIE: {opis_historii}',
                 f'Zakres: od {porownywane[-1][1]} do {porownywane[0][1]}',
                 'Liczba wystąpień oznacza liczbę losowań, w których padła dana liczba.']
        for nazwa, ciag in ciagi.items():
            linie += ['', nazwa + ':',
                      'Liczby:       ' + ' '.join(f'{n:3}' for n in ciag),
                      'Wystąpienia:  ' + ' '.join(f'{n:3}' for n in wystapienia[nazwa])]
        wyswietl('\n'.join(linie), przewin_do_porownania=True)
        status.set('Porównano wszystkie 31 losowań.')
    except Exception as exc:
        status.set('Porównanie nie zostało wykonane.')
        messagebox.showerror('Błąd porównania', str(exc))


def metryki(ciagi, historia):
    wynik = {}
    for nazwa, ciag in ciagi.items():
        # Powtórzenia zachowujemy w prezentacji, ale w trafieniach liczymy
        # unikalne liczby, bo jeden numer można trafić tylko raz.
        typy = set(n for n in ciag if 1 <= n <= 80)
        trafienia = [len(typy.intersection(losowanie)) for _, _, losowanie in historia]
        wynik[nazwa] = {
            'suma': sum(trafienia),
            'srednia': sum(trafienia) / len(historia),
            'rozklad': Counter(trafienia),
            'minimum': min(trafienia),
            'maksimum': max(trafienia),
            'typy': typy,
        }
    return wynik


def typowanie_gpt(ciagi, historia):
    """Ranking 31/10 losowan i jakosci calego ciagu; bez danych z przyszlosci."""
    ostatnie = historia[:10]
    c31 = Counter(n for _, _, los in historia[:31] for n in los)
    c10 = Counter(n for _, _, los in ostatnie for n in los)
    jakosc = metryki(ciagi, historia[:31])
    kandydaci = {}
    for nazwa, ciag in ciagi.items():
        sila = jakosc[nazwa]['srednia'] / 10.0
        for n in ciag:
            if not 1 <= n <= 80:
                continue
            wynik = 0.5 * c31[n] / 31 + 0.3 * c10[n] / 10 + 0.2 * sila
            if n not in kandydaci or wynik > kandydaci[n][0]:
                kandydaci[n] = (wynik, nazwa)
    wybrane = sorted(kandydaci, key=lambda n: (-kandydaci[n][0], n))[:10]
    return sorted(wybrane), kandydaci


def analizuj():
    if aktualne['liczby'] is None:
        messagebox.showinfo('Brak danych', 'Najpierw pobierz losowanie lub oblicz wpisane liczby.')
        return
    status.set('Pobieranie historii z dwóch źródeł i analiza statystyczna...')
    root.update_idletasks()
    try:
        historia = pobierz_losowania()
        if aktualne['znacznik'] is None:
            # Dla danych ręcznych nie wiemy, kiedy nastąpiło losowanie.
            # Nie można więc uznać testu historycznego za chronologiczny.
            porownywane = historia[:31]
            poczatek = 0
            tryb = 'RĘCZNY: porównanie z 31 najnowszymi losowaniami; bez testu chronologicznego.'
        else:
            porownywane = [r for r in historia if r[0] < aktualne['znacznik']][:31]
            poczatek = next((i for i, r in enumerate(historia) if r[0] == aktualne['znacznik'] and sorted(r[2]) == sorted(aktualne['liczby'])), None)
            tryb = 'AUTOMATYCZNY: wyłącznie losowania wcześniejsze niż analizowane.'
        if len(porownywane) < 31:
            raise ValueError(f'Dostępnych jest {len(porownywane)} z wymaganych 31 losowań.')
        tekst, ciagi = tekst_podstawowy(aktualne['liczby'], aktualne['opis'])
        wystapienia = policz_wystapienia(ciagi, porownywane)
        met = metryki(ciagi, porownywane)
        linie = [tekst, '', '=' * 75, 'ANALIZA I TYPOWANIE | 31 LOSOWAŃ',
                 tryb, f'Zakres: {porownywane[-1][1]} — {porownywane[0][1]}',
                 '', '1. CZĘSTOTLIWOŚĆ KAŻDEJ LICZBY']
        for nazwa, ciag in ciagi.items():
            linie += ['', nazwa + ':',
                      'Liczby:       ' + ' '.join(f'{n:3}' for n in ciag),
                      'Wystąpienia:  ' + ' '.join(f'{n:3}' for n in wystapienia[nazwa])]
        linie += ['', '2. ŚREDNIA I SUMA TRAFIEŃ (31 LOSOWAŃ)',
                  'Ciąg     Suma    Średnia    Min    Max   Unikalnych typów']
        for nazwa, m in met.items():
            linie.append(f'{nazwa:<6} {m["suma"]:>6} {m["srednia"]:>10.2f} {m["minimum"]:>6} {m["maksimum"]:>6} {len(m["typy"]):>12}')
        linie += ['', '3. STABILNOŚĆ: LICZBA LOSOWAŃ Z DANĄ LICZBĄ TRAFIEŃ',
                  'Ciąg      0     1     2     3     4     5     6     7     8     9    10']
        for nazwa, m in met.items():
            linie.append(f'{nazwa:<6} ' + ' '.join(f'{m["rozklad"].get(i, 0):>5}' for i in range(11)))
        linie += ['', '4. TEST HISTORYCZNY (BEZ PODGLĄDANIA PRZYSZŁOŚCI)']
        # Każdy testowany wynik ma być późniejszy od losowania bazowego.
        # Ranking ciągów bazuje na 31 losowaniach jeszcze wcześniejszych.
        # 31 testów wymaga co najmniej 63 chronologicznych losowań.
        testy = []
        najlepszy_test = None
        testy_rownolegle = {n: [] for n in ciagi}
        testy_gpt = []
        if poczatek is not None:
            # Testujemy 31 losowań poprzedzających aktualne losowanie.
            # Historia jest uporządkowana od najnowszego do najstarszego.
            for i in range(poczatek + 1, poczatek + 32):
                if i + 32 >= len(historia):
                    break
                cel = set(historia[i][2])
                baza = historia[i + 1][2]
                historia_treningowa = historia[i + 2:i + 33]
                if len(historia_treningowa) != 31:
                    break
                _, _, warianty = oblicz(baza)
                oceny = metryki(warianty, historia_treningowa)
                typ_gpt, _ = typowanie_gpt(warianty, historia_treningowa)
                testy_gpt.append(len(set(typ_gpt) & cel))
                # Remis rozstrzygamy stałą kolejnością A-1, A, A+1.
                zwyciezca = max(warianty, key=lambda n: oceny[n]['srednia'])
                trafione = len(set(n for n in warianty[zwyciezca] if 1 <= n <= 80) & cel)
                testy.append((zwyciezca, trafione))
                for nazwa, typowane in warianty.items():
                    poprawne = {n for n in typowane if 1 <= n <= 80}
                    testy_rownolegle[nazwa].append(len(poprawne & cel))
        if len(testy) == 31:
            wyniki = [n for _, n in testy]
            wybory = Counter(nazwa for nazwa, _ in testy)
            linie += [f'31 testów: średnio {sum(wyniki)/31:.2f} trafienia; suma {sum(wyniki)}.',
                      f'Minimum {min(wyniki)}, maksimum {max(wyniki)}.',
                      'Wybór ciągów: ' + ', '.join(f'{n}: {wybory[n]}' for n in ciagi),
                      'Trafienia w kolejnych testach (od nowszego):',
                      ', '.join(map(str, wyniki))]
            linie += ['', '5. PORÓWNANIE RÓWNOLEGŁE A-1, A, A+1 | 31 TESTÓW',
                      'W każdym teście trzy ciągi wyliczono z tego samego wcześniejszego losowania.',
                      'Każdy ciąg sprawdzono na następnym losowaniu, bez danych z przyszłości.',
                      'Ciąg     Suma   Średnia   Min   Max   Testy 5+']
            for nazwa, wartosci in testy_rownolegle.items():
                linie.append(f'{nazwa:<6} {sum(wartosci):>6} {sum(wartosci)/31:>9.2f} {min(wartosci):>5} {max(wartosci):>5} {sum(x >= 5 for x in wartosci):>9}')
            linie += ['', 'Rozkład trafień (ile testów dało 0, 1, ..., 10 trafień):',
                      'Ciąg      0     1     2     3     4     5     6     7     8     9    10']
            for nazwa, wartosci in testy_rownolegle.items():
                rozklad = Counter(wartosci)
                linie.append(f'{nazwa:<6} ' + ' '.join(f'{rozklad.get(k, 0):>5}' for k in range(11)))
            linie += ['', '6. TEST TYPOWANIA GPT | 31 TESTÓW',
                      f'Suma trafień: {sum(testy_gpt)}, średnia: {sum(testy_gpt)/31:.2f}, min: {min(testy_gpt)}, max: {max(testy_gpt)}.',
                      'W każdym teście ranking obliczono tylko z 31 wcześniejszych losowań.']
            najlepszy_test = max(testy_rownolegle, key=lambda n: sum(testy_rownolegle[n]))
            linie += ['', f'Najwyższa suma w teście równoległym: {najlepszy_test} ({sum(testy_rownolegle[najlepszy_test])} trafień).',
                      'To porównanie historyczne, nie prognoza przyszłych wyników.']
        else:
            linie += ['Test 31 prognoz wymaga 63 kolejnych losowań sprzed analizowanego',
                      'oraz automatycznie pobranego losowania bazowego.',
                      f'Dostępnych losowań w historii: {len(historia)}. Brak historii lub dane ręczne.',
                      'Nie wyliczam wyniku testu z niepełnych danych.',
                      '5. PORÓWNANIE RÓWNOLEGŁE: wymaga tych samych 63 wcześniejszych losowań.']
        gpt_liczby, gpt_oceny = typowanie_gpt(ciagi, porownywane)
        najlepszy = max(ciagi, key=lambda n: met[n]['srednia'])
        linie += ['', '=' * 75, 'PODWÓJNE TYPOWANIE | DWIE METODY', '', '1. ZWYCIĘZCA CZĘSTOTLIWOŚCI (31 LOSOWAŃ):',
                  f'{najlepszy}: ' + ', '.join(map(str, ciagi[najlepszy])),
                  f'Średnia historyczna: {met[najlepszy]["srednia"]:.2f} trafienia / losowanie.',
                  '', '2. ZWYCIĘZCA TESTU RÓWNOLEGŁEGO (31 TESTÓW):']
        if najlepszy_test is not None:
            linie += [f'{najlepszy_test}: ' + ', '.join(map(str, ciagi[najlepszy_test])),
                      f'Historyczna suma trafień: {sum(testy_rownolegle[najlepszy_test])} / 31 testów.',
                      f'Historyczna średnia: {sum(testy_rownolegle[najlepszy_test])/31:.2f} trafienia / losowanie.']
        else:
            linie += ['Brak pełnych 31 testów chronologicznych. Nie wyznaczono zwycięzcy.']
        linie += ['', '3. TYPOWANIE GPT (MIESZANKA TRZECH CIĄGÓW):',
                  ', '.join(map(str, gpt_liczby)),
                  'Liczba  Ciąg  Punkty']
        for n in gpt_liczby:
            pkt, zrodlo = gpt_oceny[n]
            linie.append(f'{n:>6}  {zrodlo:<4}  {pkt:.4f}')
        if len(gpt_liczby) < 10:
            linie.append(f'Uwaga: tylko {len(gpt_liczby)} różnych poprawnych liczb w trzech ciągach.')
        linie += ['', 'Punktacja GPT: 50% częstość w 31 losowaniach, 30% w ostatnich 10,',
                  '20% średnia trafień całego ciągu w 31 losowaniach.',
                  'To ranking statystyczny, nie prognoza ani połączenie z usługą AI.',
                  '', 'Remisy rozstrzygane kolejnością A-1, A, A+1.',
                  'UWAGA: przeszłe wystąpienia nie zwiększają szans w kolejnym losowaniu.',
                  'Powtórzenia i zero pozostają w ciągach. Trafienia liczymy jako',
                  'różne poprawne liczby od 1 do 80, bez podwójnego zaliczania.']
        wyswietl('\n'.join(linie))
        punkt = wynik.search('ANALIZA I TYPOWANIE', '1.0', stopindex='end')
        if punkt:
            wynik.see(punkt)
        status.set('Analiza zakończona. Raport wyświetlono w oknie.')
    except Exception as exc:
        status.set('Analiza nie została wykonana.')
        messagebox.showerror('Błąd analizy', str(exc))



def generuj_kombinacje():
    """Po 10 najwyżej ocenionych kombinacji 6, 7, 8, 9 i 10 liczb dla trzech metod."""
    if aktualne['liczby'] is None:
        messagebox.showinfo('Brak danych', 'Najpierw pobierz losowanie lub oblicz wpisane liczby.')
        return
    status.set('Pobieranie historii i ocenianie kombinacji...')
    root.update_idletasks()
    try:
        historia = pobierz_losowania()
        if aktualne['znacznik'] is None:
            starsze = historia[:31]
            start = None
        else:
            starsze = [r for r in historia if r[0] < aktualne['znacznik']][:31]
            start = next((i for i, r in enumerate(historia)
                          if r[0] == aktualne['znacznik'] and sorted(r[2]) == sorted(aktualne['liczby'])), None)
        if len(starsze) < 31:
            raise ValueError(f'Potrzeba 31 losowań, dostępnych: {len(starsze)}.')
        _, _, ciagi = oblicz(aktualne['liczby'])
        stat = metryki(ciagi, starsze)
        zwyciezca_cz = max(ciagi, key=lambda n: stat[n]['srednia'])
        testy = {n: [] for n in ciagi}
        if start is not None:
            for i in range(start + 1, start + 32):
                if i + 32 >= len(historia):
                    break
                cel = set(historia[i][2])
                _, _, warianty = oblicz(historia[i+1][2])
                for nazwa, wartosci in warianty.items():
                    testy[nazwa].append(len(set(x for x in wartosci if 1 <= x <= 80) & cel))
        pelny_test = all(len(x) == 31 for x in testy.values())
        zwyciezca_test = max(ciagi, key=lambda n: sum(testy[n])) if pelny_test else None
        gpt, _ = typowanie_gpt(ciagi, starsze)
        zestawy = [('1. CZĘSTOTLIWOŚĆ (' + zwyciezca_cz + ')', ciagi[zwyciezca_cz])]
        if zwyciezca_test:
            zestawy.append(('2. TEST HISTORYCZNY (' + zwyciezca_test + ')', ciagi[zwyciezca_test]))
        zestawy.append(('3. TYPOWANIE GPT', gpt))
        licznik31 = Counter(n for _, _, los in starsze for n in los)
        licznik10 = Counter(n for _, _, los in starsze[:10] for n in los)
        linie = ['KOMBINACJE 6, 7, 8, 9 I 10 LICZB | MULTI MULTI ANALYZER 3.8',
                 'Po 10 najwyżej ocenionych kombinacji z każdej dostępnej metody.',
                 'Ocena: suma (70% częstość w 31 losowaniach + 30% w 10 losowaniach).',
                 'Ocena służy tylko porządkowaniu kombinacji, nie przewiduje losowań.',
                 'Zera i powtórzenia pozostają w A-1/A/A+1; w kombinacjach',
                 'uwzględniamy wyłącznie różne liczby z zakresu 1..80.', '']
        if not pelny_test:
            linie.extend(['Brak pełnego testu 31 prognoz: pominięto metodę 2.', ''])
        for nazwa, zestaw in zestawy:
            liczby = sorted(set(n for n in zestaw if 1 <= n <= 80))
            linie.extend(['=' * 76, nazwa, 'Liczby źródłowe: ' + ', '.join(map(str, liczby))])
            for k in (6, 7, 8, 9, 10):
                linie.append(f'\nNAJLEPSZE {k}-LICZBOWE (maksymalnie 10):')
                if len(liczby) < k:
                    linie.append(f'Brak kombinacji: dostępnych jest tylko {len(liczby)} różnych poprawnych liczb.')
                    continue
                ranking = sorted(combinations(liczby, k),
                                 key=lambda t: (-sum(.7*licznik31[n]/31 + .3*licznik10[n]/10 for n in t), t))
                for poz, kombinacja in enumerate(ranking[:10], 1):
                    wynik_pkt = sum(.7*licznik31[n]/31 + .3*licznik10[n]/10 for n in kombinacja)
                    linie.append(f'{poz:>2}. ' + ', '.join(f'{n:>2}' for n in kombinacja)
                                 + f'    ocena: {wynik_pkt:.3f}')
            linie.append('')
        wyswietl('\n'.join(linie))
        status.set('Wygenerowano ranking kombinacji 6, 7, 8, 9 i 10 liczb.')
    except Exception as exc:
        status.set('Nie udało się wygenerować kombinacji.')
        messagebox.showerror('Błąd kombinacji', str(exc))


def kopiuj():
    tekst = wynik.get('1.0', 'end').strip()
    if tekst:
        root.clipboard_clear()
        root.clipboard_append(tekst)
        status.set('Skopiowano do schowka.')



# Oddzielna zakładka: dotychczasowe obliczenia A-1/A/A+1 pozostają bez zmian.
def grupy_pozostalych(liczby):
    _, _, ciagi = oblicz(liczby)
    wykluczone = set(ciagi['A-1']) | set(ciagi['A']) | set(ciagi['A+1'])
    pozostale = [n for n in range(1, 81) if n not in wykluczone]
    return {f'Grupa {i // 10 + 1}': pozostale[i:i + 10]
            for i in range(0, len(pozostale), 10)}


def wybierz_grupy():
    if aktualne['liczby'] is None:
        raise ValueError('Najpierw pobierz losowanie lub oblicz wpisane liczby w pierwszej zakładce.')
    grupy = grupy_pozostalych(aktualne['liczby'])
    wybor = wybor_grupy.get()
    if wybor != 'Wszystkie grupy':
        grupy = {wybor: grupy[wybor]}
    return grupy


def pokaz_pozostale(tresc):
    wynik_poz.configure(state='normal')
    wynik_poz.delete('1.0', 'end')
    wynik_poz.insert('1.0', tresc)
    wynik_poz.configure(state='disabled')
    wynik_poz.yview_moveto(0)


def odswiez_pozostale():
    if aktualne['liczby'] is None:
        pokaz_pozostale('Najpierw pobierz losowanie lub oblicz 20 liczb w pierwszej zakładce.')
        return
    grupy = grupy_pozostalych(aktualne['liczby'])
    wybor_grupy.configure(values=['Wszystkie grupy', *grupy])
    if wybor_grupy.get() not in ['Wszystkie grupy', *grupy]:
        wybor_grupy.set('Wszystkie grupy')
    linie = ['POZOSTAŁE LICZBY OD 1 DO 80',
             'Wykluczono liczby występujące w A−1, A oraz A+1.',
             'A−1, A i A+1 nie są modyfikowane.', '']
    for nazwa, liczby in grupy.items():
        linie.append(f'{nazwa} ({len(liczby)}): ' + ', '.join(map(str, liczby)))
    pokaz_pozostale('\n'.join(linie))


def historia_pozostalych():
    historia = pobierz_losowania()
    znacznik = aktualne['znacznik']
    starsze = (historia[:31] if znacznik is None else
              [r for r in historia if r[0] < znacznik][:31])
    if len(starsze) != 31:
        raise ValueError(f'Dostępnych jest {len(starsze)} z wymaganych 31 losowań.')
    return historia, starsze


def porownaj_pozostale():
    try:
        grupy = wybierz_grupy()
        _, historia = historia_pozostalych()
        wyst = policz_wystapienia(grupy, historia)
        met = metryki(grupy, historia)
        linie = ['PORÓWNANIE POZOSTAŁYCH GRUP Z 31 LOSOWANIAMI',
                 f'Zakres: {historia[-1][1]} — {historia[0][1]}', '']
        for nazwa, liczby in grupy.items():
            linie += [nazwa + ':', 'Liczby:      ' + ' '.join(f'{n:3}' for n in liczby),
                      'Wystąpienia: ' + ' '.join(f'{n:3}' for n in wyst[nazwa]),
                      f'Suma trafień: {met[nazwa]["suma"]}; średnia: {met[nazwa]["srednia"]:.2f}',
                      'Trafienia w 31 losowaniach (od najnowszego):',
                      ', '.join(str(len(set(liczby) & set(los))) for _, _, los in historia), '']
        pokaz_pozostale('\n'.join(linie))
    except Exception as exc:
        messagebox.showerror('Błąd porównania', str(exc))


def test_historyczny_grup(historia, znacznik):
    if znacznik is None:
        return {}
    start = next((i for i, r in enumerate(historia)
                  if r[0] == znacznik and sorted(r[2]) == sorted(aktualne['liczby'])), None)
    if start is None:
        return {}
    wyniki = {}
    for i in range(start + 1, start + 32):
        if i + 32 >= len(historia):
            return {}
        grupy = grupy_pozostalych(historia[i + 1][2])
        cel = set(historia[i][2])
        for nazwa, liczby in grupy.items():
            wyniki.setdefault(nazwa, []).append(len(set(liczby) & cel))
    return wyniki if all(len(x) == 31 for x in wyniki.values()) else {}


def analizuj_pozostale():
    try:
        grupy = wybierz_grupy()
        historia, starsze = historia_pozostalych()
        met = metryki(grupy, starsze)
        wyst = policz_wystapienia(grupy, starsze)
        linie = ['ANALIZA I TYPOWANIE POZOSTAŁYCH GRUP | 31 LOSOWAŃ',
                 f'Zakres: {starsze[-1][1]} — {starsze[0][1]}',
                 '', '1. CZĘSTOTLIWOŚĆ']
        for nazwa, liczby in grupy.items():
            linie += [nazwa + ': ' + ', '.join(map(str, liczby)),
                      'Wystąpienia: ' + ', '.join(map(str, wyst[nazwa]))]
        linie += ['', '2. ŚREDNIA, SUMA, MINIMUM I MAKSIMUM TRAFIEŃ']
        for nazwa, m in met.items():
            linie.append(f'{nazwa}: suma {m["suma"]}, średnia {m["srednia"]:.2f}, min {m["minimum"]}, max {m["maksimum"]}')
        linie += ['', '3. STABILNOŚĆ: ROZKŁAD TRAFIEŃ']
        for nazwa, m in met.items():
            linie.append(f'{nazwa}: ' + ', '.join(f'{k}: {m["rozklad"].get(k, 0)}' for k in range(11)))
        linie += ['', '4. TEST HISTORYCZNY (31 TESTÓW BEZ DANYCH Z PRZYSZŁOŚCI)']
        testy = test_historyczny_grup(historia, aktualne['znacznik'])
        if testy:
            for nazwa in grupy:
                if nazwa in testy:
                    wartosci = testy[nazwa]
                    linie.append(f'{nazwa}: suma {sum(wartosci)}, średnia {sum(wartosci)/31:.2f}, min {min(wartosci)}, max {max(wartosci)}')
        else:
            linie.append('Brak 31 kompletnych testów chronologicznych lub tryb ręczny.')
        linie += ['', 'TYPOWANIE | RANKING STATYSTYCZNY']
        c31 = Counter(n for _, _, los in starsze for n in los)
        c10 = Counter(n for _, _, los in starsze[:10] for n in los)
        for nazwa, liczby in grupy.items():
            # Każda grupa oceniana osobno; maksymalnie 10 różnych liczb.
            ranking = sorted(liczby, key=lambda n: (-(.5*c31[n]/31 + .3*c10[n]/10 + .2*met[nazwa]['srednia']/10), n))
            linie += [nazwa + ': ' + ', '.join(map(str, ranking[:10]))]
        linie += ['', 'Punktacja: 50% częstość w 31 losowaniach, 30% w ostatnich 10,',
                  '20% średnia trafień grupy. To ranking, nie prognoza losowań.']
        pokaz_pozostale('\n'.join(linie))
    except Exception as exc:
        messagebox.showerror('Błąd analizy', str(exc))


def kombinacje_pozostale():
    try:
        grupy = wybierz_grupy()
        _, starsze = historia_pozostalych()
        c31 = Counter(n for _, _, los in starsze for n in los)
        c10 = Counter(n for _, _, los in starsze[:10] for n in los)
        def punkt(n):
            return .7*c31[n]/31 + .3*c10[n]/10
        linie = ['KOMBINACJE 6–10 | POZOSTAŁE GRUPY',
                 'Do 10 najwyżej ocenionych kombinacji dla każdej długości i grupy.', '']
        for nazwa, liczby in grupy.items():
            linie += ['=' * 65, nazwa + ': ' + ', '.join(map(str, liczby))]
            for k in range(6, 11):
                linie.append(f'{k} liczb:')
                if len(liczby) < k:
                    linie.append('Za mało liczb w grupie.')
                    continue
                # W grupie jest najwyżej 10 liczb, więc maks. 210 kombinacji.
                ranking = sorted(combinations(liczby, k),
                                 key=lambda t: (-sum(punkt(n) for n in t), t))
                for j, komb in enumerate(ranking[:10], 1):
                    linie.append(f'{j:2}. ' + ', '.join(map(str, komb)) +
                                 f'    ocena: {sum(punkt(n) for n in komb):.3f}')
            linie.append('')
        linie.append('Ocena oparta na historii. Nie zwiększa prawdopodobieństwa trafienia.')
        pokaz_pozostale('\n'.join(linie))
    except Exception as exc:
        messagebox.showerror('Błąd kombinacji', str(exc))


# Porównanie wszystkich zestawów. Stronicowanie jest niezależne od grup.
strony_zestawow = []
indeks_zestawu = 0
strony_grup = []
indeks_grupy = 0


def porownaj_wszystkie_zestawy():
    global strony_zestawow, indeks_zestawu
    try:
        if aktualne['liczby'] is None:
            raise ValueError('Najpierw pobierz losowanie lub wpisz 20 liczb.')
        _, historia = historia_pozostalych()
        _, _, warianty = oblicz(aktualne['liczby'])
        zestawy = {**warianty, **grupy_pozostalych(aktualne['liczby'])}
        ranking = []
        szczegoly = []
        for nazwa, liczby in zestawy.items():
            poprawne = {n for n in liczby if 1 <= n <= 80}
            trafienia = [len(poprawne & set(los)) for _, _, los in historia]
            suma = sum(trafienia)
            srednia = suma / len(trafienia)
            ranking.append((nazwa, srednia, suma, len(poprawne), min(trafienia), max(trafienia)))
            wiersze = [nazwa, 'Liczby: ' + ', '.join(map(str, sorted(poprawne))),
                       f'Suma: {suma}, średnia: {srednia:.2f}, min: {min(trafienia)}, max: {max(trafienia)}',
                       '', 'TRAFIENIA W 31 LOSOWANIACH:']
            for _, data, los in historia:
                zgodne = sorted(poprawne & set(los))
                wiersze.append(f'{data}: {len(zgodne)} trafień | ' + ', '.join(map(str, zgodne)))
            szczegoly.append('\n'.join(wiersze))
        ranking.sort(key=lambda r: (-r[1], -r[2], r[0]))
        podsumowanie = ['PORÓWNANIE WSZYSTKICH ZESTAWÓW',
                         '31 WCZEŚNIEJSZYCH LOSOWAŃ',
                         f'Zakres: {historia[-1][1]} do {historia[0][1]}', '',
                         f'{"ZESTAW":<12} {"LICZBY":>6} {"SUMA":>7} {"ŚREDNIA":>9} {"MIN":>5} {"MAX":>5}',
                         '-' * 52]
        for nazwa, srednia, suma, ile, minimum, maksimum in ranking:
            podsumowanie.append(f'{nazwa:<12} {ile:>6} {suma:>7} {srednia:>9.2f} {minimum:>5} {maksimum:>5}')
        podsumowanie.extend(['', 'RANKING WEDŁUG ŚREDNIEJ TRAFIEŃ', ''])
        for i, (nazwa, srednia, suma, *_reszta) in enumerate(ranking, 1):
            podsumowanie.append(f'{i}. {nazwa}: średnia {srednia:.2f}, suma {suma}')
        podsumowanie.extend(['', 'Porównanie historyczne, nie prognoza przyszłych losowań.'])
        strony_zestawow = ['\n'.join(podsumowanie), *szczegoly]
        indeks_zestawu = 0
        pokaz_strone_zestawu()
    except Exception as exc:
        messagebox.showerror('Błąd porównania wszystkich zestawów', str(exc))


def pokaz_strone_zestawu():
    if strony_zestawow:
        pokaz_pozostale(f'STRONA {indeks_zestawu + 1}/{len(strony_zestawow)}\n\n' + strony_zestawow[indeks_zestawu])


def poprzedni_zestaw():
    global indeks_zestawu
    if strony_zestawow and indeks_zestawu > 0:
        indeks_zestawu -= 1
        pokaz_strone_zestawu()


def nastepny_zestaw():
    global indeks_zestawu
    if strony_zestawow and indeks_zestawu < len(strony_zestawow) - 1:
        indeks_zestawu += 1
        pokaz_strone_zestawu()


def pokaz_strone_grupy():
    if strony_grup:
        pokaz_pozostale(f'GRUPA {indeks_grupy + 1}/{len(strony_grup)}\n\n' + strony_grup[indeks_grupy])


def poprzednia_grupa():
    global indeks_grupy
    if strony_grup and indeks_grupy > 0:
        indeks_grupy -= 1
        pokaz_strone_grupy()


def nastepna_grupa():
    global indeks_grupy
    if strony_grup and indeks_grupy < len(strony_grup) - 1:
        indeks_grupy += 1
        pokaz_strone_grupy()


def kombinacje_grup_stronicowane():
    global strony_grup, indeks_grupy
    try:
        if wybor_grupy.get() != 'Wszystkie grupy':
            kombinacje_pozostale()
            return
        grupy = grupy_pozostalych(aktualne['liczby']) if aktualne['liczby'] else {}
        if not grupy:
            raise ValueError('Najpierw pobierz lub wpisz 20 liczb.')
        strony = []
        for nazwa in grupy:
            wybor_grupy.set(nazwa)
            kombinacje_pozostale()
            strony.append((nazwa, wynik_poz.get('1.0', 'end-1c')))
        wybor_grupy.set('Wszystkie grupy')
        strony_grup = [tekst for _, tekst in strony]
        indeks_grupy = 0
        pokaz_strone_grupy()
    except Exception as exc:
        messagebox.showerror('Błąd generowania grup', str(exc))


panel_poz = ttk.Frame(pozostale_frame)
panel_poz.pack(fill='x', pady=(0, 8))
ttk.Label(panel_poz, text='Grupa:').pack(side='left', padx=(0, 5))
wybor_grupy = ttk.Combobox(panel_poz, state='readonly', width=19,
                            values=['Wszystkie grupy'])
wybor_grupy.set('Wszystkie grupy')
wybor_grupy.pack(side='left', padx=(0, 8))
ttk.Button(panel_poz, text='Pokaż liczby', command=odswiez_pozostale).pack(side='left', padx=3)
ttk.Button(panel_poz, text='Porównaj 31 losowań', command=porownaj_pozostale).pack(side='left', padx=3)
ttk.Button(panel_poz, text='Analizuj i typuj', command=analizuj_pozostale).pack(side='left', padx=3)
ttk.Button(panel_poz, text='Kombinacje 6–10', command=kombinacje_grup_stronicowane).pack(side='left', padx=3)


nawigacja_grup = ttk.Frame(pozostale_frame)
nawigacja_grup.pack(fill='x', pady=(0, 5))
ttk.Button(nawigacja_grup, text='Poprzednia grupa', command=poprzednia_grupa).pack(side='left', padx=3)
ttk.Button(nawigacja_grup, text='Następna grupa', command=nastepna_grupa).pack(side='left', padx=3)
nawigacja_zestawow = ttk.Frame(pozostale_frame)
nawigacja_zestawow.pack(fill='x', pady=(0, 5))
ttk.Button(nawigacja_zestawow, text='Porównaj wszystkie zestawy', command=porownaj_wszystkie_zestawy).pack(side='left', padx=3)
ttk.Button(nawigacja_zestawow, text='Poprzedni zestaw', command=poprzedni_zestaw).pack(side='left', padx=3)
ttk.Button(nawigacja_zestawow, text='Następny zestaw', command=nastepny_zestaw).pack(side='left', padx=3)

obszar_poz = ttk.Frame(pozostale_frame)
obszar_poz.pack(fill='both', expand=True)
wynik_poz = tk.Text(obszar_poz, font=('Consolas', 11), wrap='none', padx=10, pady=10)
wynik_poz.pack(side='left', fill='both', expand=True)
scroll_poz = ttk.Scrollbar(obszar_poz, command=wynik_poz.yview)
scroll_poz.pack(side='right', fill='y')
wynik_poz.configure(yscrollcommand=scroll_poz.set)
scroll_x_poz = ttk.Scrollbar(pozostale_frame, orient='horizontal', command=wynik_poz.xview)
scroll_x_poz.pack(fill='x')
wynik_poz.configure(xscrollcommand=scroll_x_poz.set)

# Aktualizuj listę grup przy przejściu do nowej zakładki.
def po_zmianie_zakladki(event):
    if notebook.select() == str(pozostale_frame):
        odswiez_pozostale()
notebook.bind('<<NotebookTabChanged>>', po_zmianie_zakladki)

ttk.Button(panel, text='Pobierz ostatnie losowanie', command=automatycznie).pack(side='left', padx=(0, 7))
ttk.Button(panel, text='Oblicz wpisane liczby', command=recznie).pack(side='left', padx=(0, 7))
ttk.Button(panel, text='Porównaj 31 losowań', command=porownaj).pack(side='left', padx=(0, 7))
ttk.Button(panel, text='Analizuj i typuj', command=analizuj).pack(side='left', padx=(0, 7))
ttk.Button(panel, text='Generuj kombinacje 6-10', command=generuj_kombinacje).pack(side='left', padx=(0, 7))
ttk.Button(panel, text='Kopiuj wyniki', command=kopiuj).pack(side='left')
root.mainloop()
