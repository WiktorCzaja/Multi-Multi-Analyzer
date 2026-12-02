# Multi Multi Analyzer 3.8 dla Linuxa

Autor: Wiktor Czaja (wiki)
Licencja: GPL-3.0

## Środowisko

- LMDE 7
- Python 3.13.5
- Architektura x86_64

## Instalacja zależności

    python3 -m venv venv
    source venv/bin/activate
    python -m pip install -r requirements.txt

## Uruchomienie programu

    python main.py

## Kompilacja

    pyinstaller --clean --noconfirm MultiMultiAnalyzer38.spec

## Przygotowanie AppImage

    mkdir -p AppDir/usr/bin
    cp -a dist/MultiMultiAnalyzer38/. AppDir/usr/bin/
    chmod +x AppDir/AppRun

Pobierz appimagetool ze strony:

https://github.com/AppImage/appimagetool/releases

Umieść narzędzie w katalogu Linux.

    chmod +x appimagetool-x86_64.AppImage
    ARCH=x86_64 ./appimagetool-x86_64.AppImage AppDir MultiMultiAnalyzer-3.8-x86_64.AppImage

## Informacje

Program jest darmowy i posiada otwarty kod źródłowy.

Wersje bibliotek zapisano na podstawie dostępnego
środowiska deweloperskiego. Odtworzenie kompilacji
nie zostało jeszcze ponownie przetestowane.
