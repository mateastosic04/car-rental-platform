# PitStop

PitStop je veb aplikacija za iznajmljivanje automobila, razvijena kao studentski projekat iz predmeta Razvoj softvera (akademska godina 2026/2027).

Aplikacija radi kao platforma-posrednik: autoplacevi objavljuju svoja vozila, a klijenti pretražuju ponudu po filterima i rezervišu vozilo. Oglas postaje vidljiv klijentima tek kad ga odobri administrator.

Sistem je izrađen pomoću Pythona, Flask-a, SQLAlchemy-ja i MariaDB baze podataka.

**Članovi tima:** Matea Stošić, Uroš Pantelejić

## Status projekta

Glavne funkcionalnosti za sve tri uloge su realizovane. Projekat je u završnoj fazi testiranja i dokumentovanja.

## Tehnologije

- Python
- Flask
- Flask-SQLAlchemy
- SQLAlchemy
- Flask-WTF (CSRF zaštita formi)
- MariaDB (XAMPP)
- PyMySQL
- HTML
- CSS
- Jinja2
- Git i GitHub

## Korisničke uloge

| Uloga | Šta radi |
|---|---|
| Klijent | pretražuje ponudu, rezerviše vozilo, plaća kaparu i preostali iznos, otkazuje rezervaciju, vidi svoje rezervacije |
| Autoplac | dodaje, menja i briše svoja vozila, vidi rezervacije svojih vozila |
| Administrator | odobrava ili odbija oglase, potvrđuje ili odbija rezervacije, vidi sve rezervacije |

## Realizovane funkcionalnosti

### Baza podataka i podešavanje aplikacije

- Relaciona baza zasnovana na ER modelu, sa 10 tabela.
- SQLAlchemy modeli sa definisanim vezama između entiteta.
- Povezivanje Flask aplikacije sa MariaDB bazom.
- Komanda za pravljenje tabela (`init-db`) i komanda za učitavanje probnih podataka (`primer-podaci`).

### Prijava i kontrola pristupa

- Prijava i odjava za tri uloge: klijent, autoplac i administrator.
- Lozinke se čuvaju kao hash.
- Pristup stranama zavisi od uloge, a podacima samo njihov vlasnik: autoplac menja samo svoja vozila, a klijent vidi samo svoje rezervacije.
- Registracija klijenta.
- CSRF zaštita svih formi koje šalju podatke.

### Ponuda i rezervacija (klijent)

- Pregled ponude i detalji oglasa sa slikom vozila.
- Filtriranje ponude po marki, mestu, tipu menjača i najvišoj ceni po danu.
- Rezervacija vozila sa proverom datuma i preklapanja sa postojećim rezervacijama.
- Pregled sopstvenih rezervacija i otkazivanje rezervacije.
- Plaćanje u dva dela: kapara (30% ukupne cene) i preostali iznos.

### Upravljanje vozilima (autoplac)

Realizovane su sve četiri CRUD operacije nad vozilima:

- **CREATE**: dodavanje novog vozila, uz koje nastaje oglas na čekanju.
- **READ**: pregled sopstvenih vozila i statusa oglasa.
- **UPDATE**: izmena podataka o vozilu i opisa oglasa.
- **DELETE**: brisanje vozila, i to samo ako nema rezervacija.


### Administracija

- Odobravanje i odbijanje oglasa.
- Potvrda i odbijanje rezervacija.
- Pregled svih rezervacija.

### Poslovna pravila

- Isto vozilo se ne može rezervisati u periodu koji se preklapa sa neotkazanom rezervacijom.
- Datum početka ne sme biti u prošlosti, datum završetka ne sme biti pre početka, a rezervacija traje najviše 60 dana.
- Klijenti vide samo oglase sa statusom "Aktivan".
- Vozilo koje ima rezervacije ne može se obrisati.
- Cena se računa na serveru: broj dana puta cena po danu.
- Plaća se samo potvrđena rezervacija, prvo kapara, pa preostali iznos.
- Rezervacija plaćena u celosti ne može se otkazati, a uplaćena kapara se pri otkazivanju ne vraća.

## Struktura baze podataka

Baza ima 10 tabela:

- Autoplac, Klijent i Administrator
- Model i Vozilo
- Oglas i Status_oglasa
- Rezervacija i Status_rezervacije
- Uplata

Strani ključevi povezuju vozila sa autoplacevima i modelima, oglase sa vozilima, a rezervacije sa klijentima i vozilima.

### Veza sa ER modelom

Baza je zasnovana na ER modelu izrađenom u prethodnoj etapi, uz sledeća prilagođavanja:

- Tabela **Iznajmljivanje** nije implementirana (izdavanje i vraćanje vozila odvija se van sistema).
- U tabele Autoplac, Klijent i Administrator dodata je kolona `lozinka_hash`, zbog prijave.
- Kolona `sifra_administratora` u tabelama Oglas i Rezervacija može biti prazna, jer administrator još nije obradio novi oglas ili rezervaciju.
- Tabela Uplata nema iznos, jer se iznos računa iz ukupne cene rezervacije.

## Struktura projekta

```
car_platform/
  app.py              rute, provere unosa, komande init-db i primer-podaci
  models.py           SQLAlchemy modeli (tabele)
  requirements.txt    spisak zavisnosti
  templates/          Jinja2 šabloni
  static/             style.css i slike vozila (static/slike)
  PROVERE.md          evidencija provera i graničnih slučajeva
```

## Instalacija i pokretanje

### Preduslovi

- Python 3.15
- XAMPP sa MariaDB (MySQL)
- Git

### 1. Preuzimanje repozitorijuma

```bash
git clone https://github.com/mateastosic04/car-rental-platform.git 
cd car_platform
```

### 2. Pravljenje i aktiviranje virtuelnog okruženja

Komande su za Windows (Command Prompt ili PowerShell):

```bash
py -m venv .venv
.venv\Scripts\activate
```

### 3. Instalacija zavisnosti

```bash
python -m pip install -r requirements.txt
```

### 4. Podešavanje baze

Pokreni MySQL u XAMPP Control Panel-u, a zatim u phpMyAdmin-u (http://localhost/phpmyadmin/), na kartici SQL, napravi bazu:

```sql
CREATE DATABASE car_platform CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Aplikacija se povezuje sa bazom kao korisnik root bez lozinke (podrazumevano podešavanje XAMPP-a). Ako lokalno podešavanje baze ima drugo korisničko ime, lozinku ili port, odgovarajuće vrednosti treba izmeniti u delu URL.create(...) na vrhu fajla app.py.

### 5. Pravljenje tabela

```bash
python -m flask --app app init-db
```

### 6. Učitavanje probnih podataka

```bash
python -m flask --app app primer-podaci
```

Komanda ne dodaje ništa ako baza već ima podatke.

### 7. Pokretanje aplikacije

```bash
python -m flask --app app run --debug
```

Aplikacija je dostupna na adresi http://127.0.0.1:5000/

Podaci ostaju sačuvani u bazi i posle ponovnog pokretanja aplikacije.

## Probni nalozi

Lozinka za sve probne naloge je `lozinka123`.

| Uloga | Email |
|---|---|
| Klijent | ana.jovic@mail.com |
| Klijent | marko.p@mail.com |
| Autoplac | info@acbeograd.rs |
| Autoplac | kontakt@nscars.rs |
| Administrator | marija.ilic@carplatform.com |

## Provere

Provere su ručne, a opisane su sa koracima, očekivanim i stvarnim rezultatima u fajlu [PROVERE.md](PROVERE.md). Automatski testovi nisu napravljeni.

## Obim projekta i ograničenja

Projekat obuhvata zaokružen proces od objave vozila, preko pretrage i rezervacije, do plaćanja.

Poznata ograničenja:

- Tabela Iznajmljivanje nije implementirana.
- Plaćanje je evidencija uplate, bez prave naplate karticom, a plaćena rezervacija se ne može otkazati i nema povraćaja novca.
- Slika vozila zavisi od modela, a ne od vozila. Slike su u `static/slike`, a ime fajla je naziv modela malim slovima i sa crticom umesto razmaka (npr. `golf-7.jpg`). Upload slika nije implementiran.
- Novi modeli automobila dodaju se u tabelu `model` kroz bazu, ne kroz aplikaciju.
- Registracija autoplaca i administratora ne postoji, ti nalozi se prave u probnim podacima.


## Napomena o probnim podacima

Svi podaci u bazi su izmišljeni i služe isključivo za razvoj, testiranje i demonstraciju. Imena, emailovi, telefoni, autoplacevi, vozila i cene ne predstavljaju stvarne osobe ni firme.

## Upotreba AI alata

AI alati su korišćeni kao pomoć pri razvoju, a opis upotrebe po delovima projekta nalazi se u zasebnom AI statement dokumentu. Slike automobila generisane su AI alatom (Gemini).

AI predlozi su pregledani, prilagođeni i testirani tokom razvoja. Autori su odgovorni za konačnu implementaciju i razumeju funkcionalnost i kod aplikacije.