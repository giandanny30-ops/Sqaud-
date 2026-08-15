# SQUAD Discord Bot

Ovo je kompletan Discord bot sa ljubavnim sistemom, virtuelnom ekonomijom,
kućama za parove, ribolovom, rang-listama, welcome panelom i Info/GWS & Events
panelom.

## 1. Instalacija

Potrebno je:

- Python 3.10 ili noviji
- Discord bot token

U folderu gdje se nalazi `bot.py` pokreni:

```bash
python -m pip install -r requirements.txt
```

Na Windowsu možeš koristiti i:

```bash
py -m pip install -r requirements.txt
```

## 2. Postavljanje tokena

Token nemoj upisivati direktno u `bot.py`.

### Windows PowerShell

```powershell
$env:DISCORD_TOKEN="OVDJE_UNESI_DISCORD_BOT_TOKEN"
python bot.py
```

### Windows CMD

```cmd
set DISCORD_TOKEN=OVDJE_UNESI_DISCORD_BOT_TOKEN
python bot.py
```

### Linux/macOS/Replit Shell

```bash
export DISCORD_TOKEN="OVDJE_UNESI_DISCORD_BOT_TOKEN"
python bot.py
```

Na Replitu napravi Secret/Environment Variable pod imenom:

```text
DISCORD_TOKEN
```

## 3. Discord Developer Portal

U bot podešavanjima uključi:

- **Message Content Intent**
- **Server Members Intent**

Botu na serveru daj najmanje ove dozvole:

- View Channel
- Send Messages
- Embed Links
- Read Message History
- Add Reactions

Za automatsku ulogu novim članovima dodatno treba:

- Manage Roles

Botova uloga mora biti iznad uloge koju pokušava dodijeliti.

Prilikom pozivanja bota koristi scopeove:

- `bot`
- `applications.commands`

## 4. Podešavanje Welcome sistema

Na serveru kao administrator pokreni:

```text
/welcome-podesi
```

Odaberi:

- `kanal` — kanal glavne welcome poruke
- `pravila` — kanal sa pravilima
- `chat` — glavni/chat kanal
- `music` — kanal na koji vodi dugme `play music`
- `pozdrav` — kanal gdje se šalje poruka nakon klika na `Poželi dobrodošlicu`
- `uloga` — automatska uloga za novog člana

Primjer:

```text
/welcome-podesi kanal:#welcome pravila:#pravila chat:#general music:#music pozdrav:#dobrodoslice uloga:@Member
```

Zatim provjeri izgled:

```text
/welcome-test
```

Pregled podešavanja:

```text
/welcome-status
```

Isključivanje:

```text
/welcome-iskljuci
```

Welcome dugme radi ovako:

- samo prva osoba može poslati dobrodošlicu za jednu welcome poruku
- nakon prvog klika dugme se deaktivira
- drugi pokušaji dobijaju objašnjenje da je dugme već iskorišteno
- iskorišteni klikovi se čuvaju u `ljubav_data.json`

## 5. Podešavanje Info/GWS & Events panela

Podesi kanale:

```text
/info-podesi kanal:#info gws:#giveaways events:#events
```

Postavi mali panel:

```text
/info-postavi
```

Panel ima dva dugmeta:

- `Info` — pravila, informacije o serveru i načini zabave
- `GWS & Events` — giveaway i event kanali

Pregled podešavanja:

```text
/info-status
```

## 6. Staff prijave i Ticket sistem

Podesi kanal u koji staff dobija prijave i opcionalnu staff ulogu:

```text
/staff-podesi kanal:#staff-prijave uloga:@Staff
```

Postavi Staff panel u trenutni ili izabrani kanal:

```text
/staff-postavi
/staff-postavi kanal:#prijave
```

Korisnik klikom na `Staff Apply` dobija privatni formular. Nakon slanja,
prijava se šalje samo u podešeni staff kanal.

Podesi kategoriju za privatne tickete i staff ulogu:

```text
/ticket-podesi kategorija:TICKETS uloga:@Staff
```

Postavi Ticket panel:

```text
/ticket-postavi
/ticket-postavi kanal:#podrska
```

Klik na `Otvori Tiket` pravi privatni kanal za korisnika i staff. Jedan
korisnik može imati samo jedan otvoren tiket, a tiket se zatvara dugmetom
`Zatvori tiket`.

Svi embed-i koriste crvenu boju i kompaktan prikaz bez `>` oznaka.

## 7. Slash komande

```text
/setkanal
/ukloni-kanal
/welcome-podesi
/welcome-status
/welcome-test
/welcome-iskljuci
/info-podesi
/info-postavi
/info-status
/staff-podesi
/staff-postavi
/ticket-podesi
/ticket-postavi
```

## 8. Sve prefix komande

Prefix je:

```text
.
```

### Ljubav i veze

```text
.veza @Korisnik
.profil [@Korisnik]
.brak @Partner
.prsten [@Partner]
.svadba
.obnova
.zakletva [tekst]
.razvod
.datum
.godisnjica
.ljubomora
.razina
.statistika
.djeca
.beba
.album
```

### Ljubavni bodovi i XP

```text
.spavanje
.srce
.zagrljaj @Korisnik
.poljubac @Korisnik
.izlet
.vecera
.putovanje
```

### Zabava

```text
.ples @Korisnik
.pijte
.film
.istina
.izazov
.ljubavni-test @Korisnik
.compatibility @Korisnik
```

### Pokloni

```text
.poklon @Korisnik
.cvijece @Korisnik
.cokolada @Korisnik
.ruza @Korisnik
.ogrlica @Korisnik
.sat @Korisnik
.parfem @Korisnik
.auto @Korisnik
.jahte @Korisnik
```

### Kuća i sobe

```text
.stan
.kuca
.soba
.kuhinja
.spavaca
.kupatilo
.vrt
.bazen
.garaza
.namjestaj
```

### Ekonomija

```text
.rad
.plata
.novac [@Korisnik]
.banka
.uplati <iznos>
.podigni <iznos>
.transfer @Korisnik <iznos>
.market
.kupi <predmet>
.pokloni @Korisnik <predmet>
```

### Ribolov

```text
.pecanje
.ribnjak [@Korisnik]
.prodaj
.ribar [@Korisnik]
```

### Rang-liste i pomoć

```text
.topljubav
.topxp
.topbogati
.topparovi
.topstanovi
.top-ribar
.pomoc
.pomoc 2
.pomoc 3
```

## 9. Podaci

Bot sam pravi fajl:

```text
ljubav_data.json
```

U njemu se čuvaju veze, brakovi, djeca, XP, novac, bankovni račun,
inventar, kuće, ribolov, podešeni kanali, Info panel i iskorištene welcome
poruke.

Redovno napravi backup tog fajla.

## 10. Provjera ovog paketa

Provjereno:

- 70 prefix komandi
- 13 slash komandi
- nema dupliranih naziva komandi
- Python sintaksa prolazi bez greške
- nema hardkodovanog Discord tokena
- nema stvarnih GIF fajlova ili GIF URL-ova u projektu

Važno:

- `.izazov` samo napiše tekstualni izazov koji može tražiti da korisnik pošalje GIF
- GWS & Events panel prikazuje podešene kanale, ali nije automatski giveaway/event sistem
- dugme `play music` vodi na kanal; ne pokreće audio player