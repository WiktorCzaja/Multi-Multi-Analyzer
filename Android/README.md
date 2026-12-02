# Multi Multi Analyzer 3.8 dla Androida

Autor: Wiktor Czaja (wiki)
Licencja: GPL-3.0

## Środowisko kompilacji

- LMDE 7
- Python 3.13.5
- Buildozer 1.6.0
- Cython 0.29.34
- OpenJDK 21
- Android SDK API 35
- Android NDK r28c
- Android Build Tools 37.0.0

## Wymagania urządzenia

- Android 7.0 lub nowszy
- Procesor ARM64
- Dostęp do Internetu

## Przygotowanie środowiska

    python3 -m venv venv
    source venv/bin/activate
    python -m pip install buildozer==1.6.0 Cython==0.29.34 setuptools==84.2.1

## Przygotowanie python-for-android

    git clone https://github.com/kivy/python-for-android.git p4a
    git -C p4a checkout "$(cat python-for-android-commit.txt)"
    git -C p4a apply ../python-for-android.patch

W sekcji [app] pliku buildozer.spec należy dodać:

    p4a.source_dir = ./p4a

## Kompilacja APK

    buildozer -v android debug

Gotowy plik APK znajdzie się w katalogu bin.

## Informacje

Dołączona poprawka python-for-android rozwiązuje
problemy z aktualizacją pip oraz instalacją
biblioteki charset-normalizer 3.5.2.

Udostępniana wersja APK jest wersją debug.

Program jest darmowy i posiada otwarty kod źródłowy.

Instrukcja odtwarza znane ustawienia kompilacji.
Może wymagać dodatkowych pakietów systemowych.
Nie została jeszcze przetestowana od podstaw.
