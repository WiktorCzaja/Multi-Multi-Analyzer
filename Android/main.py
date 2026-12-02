# Android Kivy port of Multi Multi Analyzer 3.6
import json, re
import ssl
import certifi
from urllib.request import Request, urlopen
from datetime import datetime
from zoneinfo import ZoneInfo
from html.parser import HTMLParser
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
    with urlopen(req, timeout=25, context=ssl.create_default_context(cafile=certifi.where())) as response:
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
    with urlopen(req, timeout=20, context=ssl.create_default_context(cafile=certifi.where())) as response:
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

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.clock import Clock
from kivy.metrics import dp
from threading import Thread

ORDER = ('A-1', 'A', 'A+1')

def base_report(nums, desc):
    s, pairs, seq = oblicz(nums)
    lines = [desc, 'Losowanie: ' + ', '.join(map(str,s)), 'Odejmowanie:']
    lines += [f'{x} - {y} = {x-y}' for x,y in pairs]
    for name in ORDER:
        lines += ['', name + ': ' + ', '.join(map(str,seq[name]))]
    return '\n'.join(lines),seq

def history_for(records, current):
    if current['timestamp'] is None:
        return records[:31], None
    past=[r for r in records if r[0]<current['timestamp']]
    idx=next((i for i,r in enumerate(records) if r[0]==current['timestamp'] and sorted(r[2])==sorted(current['nums'])),None)
    return past[:31],idx

def backtest(records, idx):
    parallel={n:[] for n in ORDER}; selected=[]; gpt=[]
    if idx is None: return parallel,selected,gpt
    for i in range(idx+1,idx+32):
        if i+32>=len(records): break
        target=set(records[i][2]); _,_,variants=oblicz(records[i+1][2])
        training=records[i+2:i+33]
        scores=metryki(variants,training)
        winner=max(ORDER,key=lambda n:scores[n]['srednia'])
        selected.append((winner,len(set(n for n in variants[winner] if 1<=n<=80)&target)))
        picks,_=typowanie_gpt(variants,training)
        gpt.append(len(set(picks)&target))
        for name in ORDER:
            parallel[name].append(len(set(n for n in variants[name] if 1<=n<=80)&target))
    return parallel,selected,gpt

def report_compare(current,records):
    hist,_=history_for(records,current)
    if len(hist)<31: raise ValueError(f'Potrzeba 31 wcześniejszych losowań; dostępne: {len(hist)}')
    _,seq=base_report(current['nums'],current['desc'])
    counts=policz_wystapienia(seq,hist)
    lines=['PORÓWNANIE 31 LOSOWAŃ', 'Wystąpienia w kolejności A-1, A, A+1']
    for name in ORDER:
        lines+=['',name,'Liczby: '+', '.join(map(str,seq[name])),'Wystąpienia: '+', '.join(map(str,counts[name]))]
    return '\n'.join(lines)

def report_analysis(current,records):
    hist,idx=history_for(records,current)
    if len(hist)<31: raise ValueError(f'Potrzeba 31 wcześniejszych losowań; dostępne: {len(hist)}')
    _,seq=base_report(current['nums'],current['desc'])
    stats=metryki(seq,hist); counts=policz_wystapienia(seq,hist)
    parallel,chosen,gpt_test=backtest(records,idx)
    lines=['ANALIZUJ I TYPUJ | 31 LOSOWAŃ', '1. CZĘSTOTLIWOŚĆ']
    for name in ORDER:
        lines+=['',name,'Liczby: '+', '.join(map(str,seq[name])),'Wystąpienia: '+', '.join(map(str,counts[name]))]
    lines+=['','2. SUMA I ŚREDNIA TRAFIEŃ']
    for name in ORDER:
        s=stats[name]; lines.append(f'{name}: suma {s["suma"]}, średnia {s["srednia"]:.2f}, min {s["minimum"]}, max {s["maksimum"]}')
    lines+=['','3. ROZKŁAD TRAFIEŃ']
    for name in ORDER:
        lines.append(name+': '+', '.join(f'{k}:{stats[name]["rozklad"][k]}' for k in range(11)))
    lines+=['','4. TEST HISTORYCZNY I 5. TEST RÓWNOLEGŁY']
    full=len(chosen)==31
    if full:
        values=[n for _,n in chosen]
        lines.append(f'Wybór według częstotliwości: suma {sum(values)}, średnia {sum(values)/31:.2f}, min {min(values)}, max {max(values)}')
        for name in ORDER:
            v=parallel[name]; lines.append(f'{name}: suma {sum(v)}, średnia {sum(v)/31:.2f}, min {min(v)}, max {max(v)}, testy 5+: {sum(x>=5 for x in v)}')
            lines.append('Rozkład: '+', '.join(f'{k}:{Counter(v)[k]}' for k in range(11)))
        lines.append(f'6. TEST GPT: suma {sum(gpt_test)}, średnia {sum(gpt_test)/31:.2f}')
    else:
        lines.append('Brak pełnych 31 testów chronologicznych. Potrzeba 63 wcześniejszych losowań i automatycznego losowania bazowego.')
    freq=max(ORDER,key=lambda n:stats[n]['srednia'])
    best=max(ORDER,key=lambda n:sum(parallel[n])) if full else None
    picks, scores=typowanie_gpt(seq,hist)
    lines+=['','TYPOWANIE 1: CZĘSTOTLIWOŚĆ',freq+': '+', '.join(map(str,seq[freq])), 'TYPOWANIE 2: TEST HISTORYCZNY']
    lines.append(best+': '+', '.join(map(str,seq[best])) if best else 'Brak pełnego testu')
    lines+=['','TYPOWANIE 3: GPT',', '.join(map(str,picks))]
    lines += [f'{n}: {scores[n][1]} / {scores[n][0]:.4f}' for n in picks]
    lines+=['','Statystyki nie przewidują przyszłych wyników.']
    return '\n'.join(lines)

def report_combos(current,records):
    hist,idx=history_for(records,current)
    if len(hist)<31: raise ValueError('Potrzeba 31 wcześniejszych losowań')
    _,seq=base_report(current['nums'],current['desc'])
    stats=metryki(seq,hist)
    freq=max(ORDER,key=lambda n:stats[n]['srednia'])
    parallel,selected,gpt_test=backtest(records,idx)
    sets=[('1. CZĘSTOTLIWOŚĆ '+freq,seq[freq])]
    if len(selected)==31:
        best=max(ORDER,key=lambda n:sum(parallel[n]));sets.append(('2. TEST HISTORYCZNY '+best,seq[best]))
    picks,_=typowanie_gpt(seq,hist)
    sets.append(('3. TYPOWANIE GPT',picks))
    c31=Counter(n for _,_,draw in hist for n in draw)
    c10=Counter(n for _,_,draw in hist[:10] for n in draw)
    lines=['KOMBINACJE 6, 7, 8, 9, 10', 'Maksymalnie 10 najwyżej ocenionych dla każdej metody.']
    if len(selected)!=31:lines.append('Brak pełnego testu: metoda 2 pominięta.')
    for name,seqnums in sets:
        nums=sorted(set(n for n in seqnums if 1<=n<=80))
        lines+=['',name,'Źródło: '+', '.join(map(str,nums))]
        for k in range(6,11):
            lines+=['',f'{k} LICZB:']
            if len(nums)<k:
                lines.append('Za mało różnych poprawnych liczb');continue
            score=lambda comb:sum(.7*c31[n]/31+.3*c10[n]/10 for n in comb)
            ranked=sorted(combinations(nums,k),key=lambda c:(-score(c),c))[:10]
            lines += [f'{i}. '+', '.join(map(str,c))+f' | {score(c):.3f}' for i,c in enumerate(ranked,1)]
    return '\n'.join(lines)

def grupy_pozostalych(nums):
    """Wyklucza łączną sumę zbiorów A-1, A, A+1, bez ich modyfikacji."""
    _, _, seq = oblicz(nums)
    excluded = set(seq['A-1']) | set(seq['A']) | set(seq['A+1'])
    remaining = [n for n in range(1, 81) if n not in excluded]
    return {f'Grupa {i//10+1}': remaining[i:i+10]
            for i in range(0, len(remaining), 10)}


def report_remaining(current):
    groups = grupy_pozostalych(current['nums'])
    lines = ['POZOSTAŁE LICZBY 1–80',
             'Wykluczone: A-1, A, A+1',
             'Zbiory źródłowe pozostają bez zmian.', '']
    for name, nums in groups.items():
        lines.append(f'{name} ({len(nums)}): '+', '.join(map(str, nums)))
    return '\n'.join(lines)


def selected_groups(current, selection):
    groups = grupy_pozostalych(current['nums'])
    if selection == 'Wszystkie grupy':
        return groups
    if selection not in groups:
        raise ValueError('Nieprawidłowa grupa. Odśwież listę grup.')
    return {selection: groups[selection]}


def report_remaining_compare(current, records, selection):
    hist, _ = history_for(records, current)
    if len(hist) < 31:
        raise ValueError(f'Potrzeba 31 wcześniejszych losowań; dostępne: {len(hist)}')
    groups = selected_groups(current, selection)
    counts = policz_wystapienia(groups, hist)
    stats = metryki(groups, hist)
    lines = ['POZOSTAŁE GRUPY | PORÓWNANIE 31 LOSOWAŃ',
             f'Zakres: {hist[-1][1]} — {hist[0][1]}']
    for name, nums in groups.items():
        hits = [len(set(nums) & set(draw)) for _, _, draw in hist]
        lines += ['', name, 'Liczby: '+', '.join(map(str,nums)),
                  'Wystąpienia: '+', '.join(map(str, counts[name])),
                  f'Suma: {stats[name]["suma"]}, średnia: {stats[name]["srednia"]:.2f}',
                  'Trafienia w 31 losowaniach (od najnowszego):',
                  ', '.join(map(str, hits))]
    return '\n'.join(lines)


def remaining_backtest(records, idx):
    if idx is None:
        return {}
    results = {}
    for i in range(idx+1, idx+32):
        if i+1 >= len(records):
            return {}
        groups = grupy_pozostalych(records[i+1][2])
        target = set(records[i][2])
        for name, nums in groups.items():
            results.setdefault(name, []).append(len(set(nums) & target))
    return results if results and all(len(v)==31 for v in results.values()) else {}


def report_remaining_analysis(current, records, selection):
    hist, idx = history_for(records, current)
    if len(hist)<31:
        raise ValueError(f'Potrzeba 31 wcześniejszych losowań; dostępne: {len(hist)}')
    groups = selected_groups(current, selection)
    counts = policz_wystapienia(groups, hist)
    stats = metryki(groups, hist)
    lines = ['POZOSTAŁE GRUPY | ANALIZA I TYPOWANIE',
             f'Zakres: {hist[-1][1]} — {hist[0][1]}', '',
             '1. CZĘSTOTLIWOŚĆ']
    for name, nums in groups.items():
        lines += [name+': '+', '.join(map(str,nums)),
                  'Wystąpienia: '+', '.join(map(str,counts[name]))]
    lines += ['', '2. SUMA, ŚREDNIA, MINIMUM, MAKSIMUM']
    for name, st in stats.items():
        lines.append(f'{name}: suma {st["suma"]}, średnia {st["srednia"]:.2f}, min {st["minimum"]}, max {st["maksimum"]}')
    lines += ['', '3. ROZKŁAD TRAFIEŃ']
    for name, st in stats.items():
        lines.append(name+': '+', '.join(f'{k}:{st["rozklad"].get(k,0)}' for k in range(11)))
    lines += ['', '4. TEST HISTORYCZNY']
    tests = remaining_backtest(records,idx)
    if tests:
        for name in groups:
            vals = tests.get(name,[])
            if len(vals)==31:
                lines.append(f'{name}: suma {sum(vals)}, średnia {sum(vals)/31:.2f}, min {min(vals)}, max {max(vals)}')
    else:
        lines.append('Brak 31 pełnych testów chronologicznych lub tryb ręczny.')
    lines += ['', 'TYPOWANIE | RANKING STATYSTYCZNY']
    c31 = Counter(n for _,_,draw in hist for n in draw)
    c10 = Counter(n for _,_,draw in hist[:10] for n in draw)
    for name, nums in groups.items():
        ranking = sorted(nums, key=lambda n:(-(.5*c31[n]/31+.3*c10[n]/10+.2*stats[name]['srednia']/10),n))
        lines.append(name+': '+', '.join(map(str,ranking)))
    lines += ['', 'Ranking statystyczny, nie prognoza przyszłych losowań.']
    return '\n'.join(lines)


def report_remaining_combos(current, records, selection):
    hist,_ = history_for(records,current)
    if len(hist)<31:
        raise ValueError(f'Potrzeba 31 wcześniejszych losowań; dostępne: {len(hist)}')
    groups = selected_groups(current,selection)
    c31 = Counter(n for _,_,draw in hist for n in draw)
    c10 = Counter(n for _,_,draw in hist[:10] for n in draw)
    def score(combo):
        return sum(.7*c31[n]/31+.3*c10[n]/10 for n in combo)
    lines = ['POZOSTAŁE GRUPY | KOMBINACJE 6–10',
             'Maksymalnie 10 najwyżej ocenionych dla każdej długości i grupy.']
    for name, nums in groups.items():
        lines += ['', name+': '+', '.join(map(str,nums))]
        for k in range(6,11):
            lines += ['', f'{k} LICZB:']
            if len(nums)<k:
                lines.append('Za mało liczb w grupie.'); continue
            ranked = sorted(combinations(nums,k),key=lambda c:(-score(c),c))[:10]
            lines += [f'{i}. '+', '.join(map(str,c))+f' | {score(c):.3f}' for i,c in enumerate(ranked,1)]
    lines += ['', 'Statystyki nie zwiększają prawdopodobieństwa trafienia.']
    return '\n'.join(lines)

def report_all_sets_compare(current, records):
    hist, _ = history_for(records, current)

    if len(hist) < 31:
        raise ValueError(
            f"Potrzeba 31 wcześniejszych losowań; dostępne: {len(hist)}"
        )

    _, _, variants = oblicz(current['nums'])
    groups = grupy_pozostalych(current['nums'])

    sets = {**variants, **groups}

    lines = [
        "PORÓWNANIE WSZYSTKICH ZESTAWÓW",
        "31 WCZEŚNIEJSZYCH LOSOWAŃ",
        f"Zakres: {hist[-1][1]} do {hist[0][1]}",
        "",
        f"{'ZESTAW':<12} {'LICZBY':>6} {'SUMA':>7} {'ŚREDNIA':>9} {'MIN':>5} {'MAX':>5}",
        "-" * 52
    ]

    ranking = []

    for name, nums in sets.items():
        valid = set(n for n in nums if 1 <= n <= 80)

        hits = [
            len(valid & set(draw))
            for _, _, draw in hist
        ]

        total = sum(hits)
        average = total / len(hits)

        ranking.append((name, average, total))

        lines.append(
            f"{name:<12} {len(valid):>6} {total:>7} "
            f"{average:>9.2f} {min(hits):>5} {max(hits):>5}"
        )

    lines += ["", "RANKING WEDŁUG ŚREDNIEJ TRAFIEŃ", ""]

    ranking.sort(key=lambda x: (-x[1], -x[2], x[0]))

    for i, (name, average, total) in enumerate(ranking, 1):
        lines.append(
            f"{i}. {name}: średnia {average:.2f}, suma {total}"
        )

    lines += [
        "",
        "TRAFIENIA W POSZCZEGÓLNYCH LOSOWANIACH",
        ""
    ]

    for name, nums in sets.items():
        valid = set(n for n in nums if 1 <= n <= 80)

        lines.append(name)

        for _, date, draw in hist:
            matched = sorted(valid & set(draw))
            lines.append(
                f"{date}: {len(matched)} trafień | "
                + ", ".join(map(str, matched))
            )

        lines.append("")

    lines.append(
        "Porównanie historyczne, nie prognoza przyszłych losowań."
    )

    return "\n".join(lines)


class MobileApp(App):
    def build(self):
        self.title='Multi Multi Analyzer 3.8 Android'
        self.current={'nums':None,'timestamp':None,'desc':''}
        self.records=None
        outer=BoxLayout(orientation='vertical',padding=dp(8),spacing=dp(6))
        outer.add_widget(Label(text='MULTI MULTI ANALYZER 3.8',size_hint_y=None,height=dp(36),bold=True,font_size='19sp'))
        tabs=BoxLayout(orientation='horizontal',size_hint_y=None,height=dp(40),spacing=dp(5))
        for label,method in [('Główna',self.show_main),('Pozostałe',self.show_remaining),('Autor',self.show_author)]:
            btn=Button(text=label)
            btn.bind(on_release=lambda inst,method=method:method())
            tabs.add_widget(btn)
        outer.add_widget(tabs)
        self.entry=TextInput(hint_text='20 liczb, oddzielonych spacjami lub przecinkami',multiline=False,size_hint_y=None,height=dp(48))
        self.outer=outer
        self.main_widgets=[]
        outer.add_widget(self.entry)
        self.main_widgets.append(self.entry)
        controls=BoxLayout(orientation='vertical',size_hint_y=None,height=dp(168),spacing=dp(5))
        for title,fn in [('Pobierz ostatnie losowanie',self.fetch),('Oblicz wpisane liczby',self.manual),('Porównaj 31 losowań',self.compare),('Analizuj i typuj',self.analyze),('Generuj kombinacje 6–10',self.combos)]:
            b=Button(text=title,size_hint_y=None,height=dp(30));b.bind(on_release=lambda inst,fn=fn:fn());controls.add_widget(b)
        outer.add_widget(controls)
        self.main_widgets.append(controls)
        self.status=Label(text='Gotowy',size_hint_y=None,height=dp(34),font_size='12sp')
        outer.add_widget(self.status)
        self.main_widgets.append(self.status)
        self.output=Label(
            text='', font_size='15sp',
            size_hint=(1,None), halign='left',
            valign='top', color=(1,1,1,1),
            padding=(dp(4),dp(4))
        )
        self.output.bind(
            width=lambda inst,w: setattr(inst,'text_size',(w-dp(8),None)),
            texture_size=lambda inst,size: setattr(inst,'height',size[1]+dp(8))
        )
        self.output_scroll=ScrollView(
            size_hint_y=1, do_scroll_x=False
        )
        self.output_scroll.add_widget(self.output)
        outer.add_widget(self.output_scroll)
        self.main_widgets.append(self.output_scroll)
        self.remaining_panel=BoxLayout(orientation='vertical',spacing=dp(5))
        self.group_picker=Spinner(text='Wszystkie grupy',values=['Wszystkie grupy'],size_hint_y=None,height=dp(42))
        self.remaining_panel.add_widget(self.group_picker)
        for label,fn in [('Pokaż pozostałe liczby',self.remaining_show),('Porównaj 31 losowań',self.remaining_compare),('Analizuj i typuj',self.remaining_analyze),('Kombinacje 6–10',self.remaining_combos),('Porównaj wszystkie zestawy',self.compare_all)]:
            btn=Button(text=label,size_hint_y=None,height=dp(42))
            btn.bind(on_release=lambda inst,fn=fn:fn())
            self.remaining_panel.add_widget(btn)
        navigation=BoxLayout(
            orientation='horizontal',
            size_hint_y=None,
            height=dp(42),
            spacing=dp(5)
        )
        previous=Button(text='Poprzednia grupa')
        following=Button(text='Następna grupa')
        previous.bind(on_release=self.combo_previous)
        following.bind(on_release=self.combo_next)
        navigation.add_widget(previous)
        navigation.add_widget(following)
        self.remaining_panel.add_widget(navigation)

        set_navigation = BoxLayout(
            orientation='horizontal',
            size_hint_y=None,
            height=dp(42),
            spacing=dp(5)
        )
        previous_set = Button(text='Poprzedni zestaw')
        next_set = Button(text='Następny zestaw')
        previous_set.bind(on_release=self.compare_previous)
        next_set.bind(on_release=self.compare_next)
        set_navigation.add_widget(previous_set)
        set_navigation.add_widget(next_set)
        self.remaining_panel.add_widget(set_navigation)

        self.remaining_output=Label(
            text='', font_size='15sp',
            size_hint=(1,None), halign='left',
            valign='top', color=(1,1,1,1),
            padding=(dp(4),dp(4))
        )
        self.remaining_output.bind(
            width=lambda inst,w: setattr(inst,'text_size',(w-dp(8),None)),
            texture_size=lambda inst,size: setattr(inst,'height',size[1]+dp(8))
        )
        self.remaining_scroll=ScrollView(
            do_scroll_x=False
        )
        self.remaining_scroll.add_widget(self.remaining_output)
        self.remaining_panel.add_widget(self.remaining_scroll)
        self.author_panel=BoxLayout(orientation='vertical')
        self.author_panel.add_widget(Label(text='Autor\nWiktor Czaja\ntel. +48 606 981 693\nemail: wiktorc80@gmail.com\n\nMulti Multi Analyzer 3.8',halign='center'))
        self.active_tab='main'
        return outer
    def switch_tab(self,tab):
        for widget in self.main_widgets:
            if widget.parent is self.outer:
                self.outer.remove_widget(widget)
        for panel in (self.remaining_panel,self.author_panel):
            if panel.parent is self.outer:
                self.outer.remove_widget(panel)
        self.active_tab=tab
        if tab=='main':
            for widget in self.main_widgets:
                self.outer.add_widget(widget)
        elif tab=='remaining':
            self.outer.add_widget(self.remaining_panel)
        else:
            self.outer.add_widget(self.author_panel)

    def show_main(self):
        self.switch_tab('main')
    def show_remaining(self):
        self.switch_tab('remaining')
        self.refresh_groups()
    def show_author(self):
        self.switch_tab('author')
    def refresh_groups(self):
        if self.current['nums'] is None:
            self.remaining_output.text='Najpierw pobierz losowanie lub wpisz 20 liczb w zakładce Główna.'
            return
        groups=grupy_pozostalych(self.current['nums'])
        options=['Wszystkie grupy',*groups]
        self.group_picker.values=options
        if self.group_picker.text not in options:
            self.group_picker.text='Wszystkie grupy'
        self.remaining_output.text=report_remaining(self.current)
        Clock.schedule_once(lambda dt: setattr(self.remaining_output, 'scroll_y', 1), 0)
    def remaining_show(self):
        try:
            self.require()
            self.refresh_groups()
        except Exception as exc:
            self.remaining_output.text='BŁĄD: '+str(exc)
    def remaining_run(self,label,report):
        try:
            self.require()
            current=dict(self.current)
            selection=self.group_picker.text
        except Exception as exc:
            self.remaining_output.text='BŁĄD: '+str(exc)
            return
        self.remaining_output.text=label+'...'
        def worker():
            try:
                result=report(current,self.get_records(),selection)
            except Exception as exc:
                result='BŁĄD: '+str(exc)
            Clock.schedule_once(lambda dt:self.set_remaining_output(result),0)
        Thread(target=worker,daemon=True).start()
    def set_remaining_output(self,value):
        self.remaining_output.text=value
        Clock.schedule_once(self.refresh_remaining_scroll, 0)

    def refresh_remaining_scroll(self,dt):
        label=self.remaining_output
        label.text_size=(max(1,label.width-dp(8)),None)
        label.texture_update()
        label.height=label.texture_size[1]+dp(8)
        Clock.schedule_once(
            lambda dt: setattr(self.remaining_scroll, 'scroll_y', 1),
            0.2
        )
    def remaining_compare(self):
        self.remaining_run('Porównywanie',report_remaining_compare)
    def remaining_analyze(self):
        self.remaining_run('Analizowanie',report_remaining_analysis)
    def remaining_combos(self):
        self.require()
        selection=self.group_picker.text
        if selection != 'Wszystkie grupy':
            self.remaining_run('Generowanie kombinacji',report_remaining_combos)
            return
        groups=list(grupy_pozostalych(self.current['nums']))
        self.combo_pages=groups
        self.combo_page=0
        self.show_combo_page()

    def compare_all(self):
        try:
            self.require()
            current = dict(self.current)
        except Exception as exc:
            self.set_remaining_output('BŁĄD: ' + str(exc))
            return

        self.remaining_output.text = 'Porównywanie wszystkich zestawów...'

        def worker():
            try:
                report = report_all_sets_compare(
                    current, self.get_records()
                )

                marker = "TRAFIENIA W POSZCZEGÓLNYCH LOSOWANIACH"
                header, details = report.split(marker, 1)

                pages = [header.strip()]
                names = list({
                    **oblicz(current['nums'])[2],
                    **grupy_pozostalych(current['nums'])
                })

                lines = details.strip().splitlines()
                section = []

                for line in lines:
                    if line in names and section:
                        pages.append("\n".join(section).strip())
                        section = []
                    section.append(line)

                if section:
                    pages.append("\n".join(section).strip())

                Clock.schedule_once(
                    lambda dt: self.load_compare_pages(pages), 0
                )
            except Exception as exc:
                msg = str(exc)
                Clock.schedule_once(
                    lambda dt: self.set_remaining_output('BŁĄD: ' + msg), 0
                )

        Thread(target=worker, daemon=True).start()

    def load_compare_pages(self, pages):
        self.navigation_mode = 'compare'

        self.compare_pages = pages
        self.compare_page = 0
        self.show_compare_page()

    def show_compare_page(self):
        pages = getattr(self, 'compare_pages', [])
        if not pages:
            return
        self.set_remaining_output(
            f"STRONA {self.compare_page + 1}/{len(pages)}\n\n"
            + pages[self.compare_page]
        )

    def show_combo_page(self):
        self.navigation_mode = 'groups'

        name=self.combo_pages[self.combo_page]
        self.remaining_run('Generowanie kombinacji',
            lambda current,records,selection:
                report_remaining_combos(current,records,name))

    def compare_previous(self, instance):
        if not getattr(self, 'compare_pages', None):
            return
        if self.compare_page > 0:
            self.compare_page -= 1
            self.show_compare_page()

    def compare_next(self, instance):
        if not getattr(self, 'compare_pages', None):
            return
        if self.compare_page < len(self.compare_pages) - 1:
            self.compare_page += 1
            self.show_compare_page()

    def combo_previous(self,instance):

        if not getattr(self, 'combo_pages', None):
            return
        if self.combo_page>0:
            self.combo_page-=1
            self.show_combo_page()

    def combo_next(self,instance):

        if not getattr(self, 'combo_pages', None):
            return
        if self.combo_page<len(self.combo_pages)-1:
            self.combo_page+=1
            self.show_combo_page()

    def set_output(self,value):
        self.output.text=value
        Clock.schedule_once(lambda dt: setattr(self.output_scroll,'scroll_y',1),0)
    def run_async(self,label,fn):
        self.status.text=label
        def worker():
            try:
                result=fn()
                Clock.schedule_once(lambda dt:self.done(result),0)
            except Exception as exc:
                msg=str(exc)
                Clock.schedule_once(lambda dt:self.fail(msg),0)
        Thread(target=worker,daemon=True).start()
    def done(self,text):
        self.set_output(text);self.status.text='Gotowe'
    def fail(self,msg):
        self.status.text='Błąd';self.set_output('BŁĄD: '+msg)
    def get_records(self):
        if self.records is None:self.records=pobierz_losowania()
        return self.records
    def fetch(self):
        def job():
            self.records=pobierz_losowania()
            if not self.records:raise ValueError('Brak wyników')
            stamp,date,nums=self.records[0]
            self.current={'nums':nums,'timestamp':stamp,'desc':'Losowanie: '+date}
            Clock.schedule_once(lambda dt: setattr(self.entry, 'text', ' '.join(map(str, sorted(nums)))), 0)
            return base_report(nums,self.current['desc'])[0]
        self.run_async('Pobieranie wyników...',job)
    def manual(self):
        try:
            nums=[int(x) for x in re.split(r'[\s,;]+',self.entry.text.strip()) if x]
            sprawdz(nums)
            self.current={'nums':nums,'timestamp':None,'desc':'Dane ręczne'}
            self.done(base_report(nums,'Dane ręczne')[0])
        except Exception as exc:self.fail(str(exc))
    def require(self):
        if self.current['nums'] is None:raise ValueError('Najpierw pobierz lub wpisz 20 liczb')
    def compare(self):
        self.run_async('Porównywanie...',lambda:(self.require(),report_compare(self.current,self.get_records()))[1])
    def analyze(self):
        self.run_async('Analiza...',lambda:(self.require(),report_analysis(self.current,self.get_records()))[1])
    def combos(self):
        self.run_async('Generowanie kombinacji...',lambda:(self.require(),report_combos(self.current,self.get_records()))[1])

if __name__=='__main__':
    MobileApp().run()
