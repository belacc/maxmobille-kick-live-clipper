# MaxMobille Kick Live Clipper

Windows desktop aplikacija za autorizirano snimanje Kick livestreamova, rolling buffer i brzo spremanje klipova dok je stream još uživo.

## Što radi verzija 0.2.1

- PySide6 dark-mode sučelje koje ostaje responzivno tijekom snimanja i izvoza.
- Neograničen popis streamera u SQLite bazi.
- `AUTO CLIP – 1 KLIK` pokreće praćenje omogućenih streamera.
- Streamlink pronalazi podržani live stream, a FFmpeg snima 6-sekundne rolling segmente.
- Podesiv buffer od 2 do 60 minuta i automatsko brisanje starih segmenata.
- Automatski reconnect s eksponencijalnim čekanjem.
- Ručno spremanje posljednjih 15/30/60/90/120 sekundi bez prekidanja snimanja.
- Manual Clipper automatski pokreće buffer, pokazuje napredak i izvozi čim ima dovoljno materijala.
- Auto Clipper lokalno prati relativne audio skokove i promjene scena, koristi cooldown i sprema razlog odabira.
- Testno okidanje automatskog klipa za provjeru cijelog toka.
- Novi profesionalni dashboard, statusne kartice, jasni LIVE indikatori i redizajnirana biblioteka klipova.
- Ugrađeni updater preuzima Setup.exe unutar aplikacije, prikazuje napredak, provjerava veličinu i SHA-256 te pokreće instalaciju.
- Ručna provjera nadogradnji dostupna je u Admin Panelu.
- Organizacija `streamer/datum/001/original.mp4` uz `metadata.json`.
- System tray, STOP ALL, log, CPU/RAM/disk statistika i provjera komponenti.
- Provjera novih verzija preko službenog GitHub Releases API-ja.

Whisper titlovi, napredna semantička AI analiza, vertikalni render, analiza chata i puni video editor planirani su za sljedeće faze. Trenutni Auto Clipper je funkcionalni lokalni audio/scene detektor.

## Pokretanje iz izvornog koda

Preduvjeti: Windows 10/11 x64, Python 3.11 ili 3.12 i FFmpeg u `PATH` varijabli.

1. Pokreni `instaliraj.bat`.
2. Pokreni `pokreni.bat`.
3. U Admin Panelu klikni **Provjeri komponente**.
4. Dodaj Kick kanal, zatim klikni **AUTO CLIP – 1 KLIK**.

Streamlink je službeno podržan način pristupa samo streamovima koje njegov Kick plugin može otvoriti. Koristi aplikaciju isključivo uz dozvolu vlasnika sadržaja i ne zaobilazi prijavu, zaštitu ili ograničenja platforme.

## Izrada instalacijskog `.exe`

Instaliraj Python 3.12, zatim u PowerShellu pokreni:

```powershell
.\build.ps1
```

Rezultat je `installer/Output/MaxMobilleKickClipper-Setup.exe`. Installer aplikaciju instalira po korisniku, registrira deinstalaciju i stvara Start Menu i desktop prečace.

## GitHub repozitorij i automatske nadogradnje

1. Kreiraj prazan GitHub repo i pushaj ovaj folder.
2. U Admin Panelu upiši `owner/repository`.
3. Objavi verziju tagom, primjerice:

```powershell
git tag v0.1.0
git push origin main --tags
```

GitHub Actions testira aplikaciju, izrađuje installer i dodaje ga GitHub Releaseu. Aplikacija pri pokretanju provjerava `/releases/latest` i korisniku nudi službeni installer kada postoji novija verzija.

## Kick API

Snimanje v1 ne zahtijeva Kick API tajnu: Streamlink rješava samo javno podržani stream URL. Za buduću analizu službenih chat eventova potrebno je kreirati Kick Developer aplikaciju, OAuth 2.1 podatke i javno dostupan HTTPS webhook. Tajne se ne smiju spremati u repo; predviđene su `.env`/Windows Credential Manager integracije.

## Razvoj

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m maxmobille --doctor
```

