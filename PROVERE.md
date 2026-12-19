# Evidencija provera i graničnih slučajeva

Projekat: **car_platform** (platforma za iznajmljivanje automobila)
Okruženje: Windows, XAMPP (MariaDB), Python, Flask, SQLAlchemy


Sve provere su ručne i ponovljive. Probni podaci se pune komandom `primer-podaci`.
Sve lozinke probnih naloga su `lozinka123`.

Probni nalozi:

| Uloga | Email |
|---|---|
| Klijent | ana.jovic@mail.com |
| Autoplac | info@acbeograd.rs |
| Administrator | marija.ilic@carplatform.com |

Kod odbijenih radnji pored poruke na stranici proverava se i baza (phpMyAdmin), da nije ostala delimična promena.

---

## GS01: uspešna rezervacija

- **Funkcionalnost:** rezervacija vozila
- **Početno stanje:** prijavljena klijentkinja Ana, Toyota Yaris (25 € po danu) je slobodna
- **Koraci:** Ponuda, Yaris, datum od = sutra, datum do = prekosutra, klik na "Rezerviši"
- **Očekivano:** poruka da je rezervacija poslata, nova rezervacija sa statusom "Na čekanju", ukupna cena 50.00 € (2 dana)
- **Stvarni rezultat:** rezervacija je poslata, sa statusom "Na čekanju", cena je 50 evra.
- **Status:** Prošlo

## GS02: preklapanje datuma (poslovno pravilo)

- **Funkcionalnost:** rezervacija vozila
- **Početno stanje:** Ana ima potvrđenu rezervaciju Golfa od danas + 5 do danas + 8 dana
- **Koraci:** prijavljen klijent Marko, Golf 7, datum od = danas + 6, datum do = danas + 9
- **Očekivano:** zahtev odbijen porukom "Vozilo je u tom periodu već rezervisano", u tabeli `rezervacija` nema novog reda
- **Stvarni rezultat:** rezervacija je odbijena, uz poruku da je vozilo već rezervisano u tom periodu.
- **Status:** Prošlo

## GS03: granica preklapanja (prvi slobodan dan)

- **Funkcionalnost:** rezervacija vozila
- **Početno stanje:** isto kao u GS02 (Golf zauzet od +5 do +8)
- **Koraci:** 
a) datum od = +8, datum do = +9. 
b) datum od = +9, datum do = +10
- **Očekivano:** 
a) odbijeno (poslednji zauzeti dan se preklapa), 
b) prolazi, jer je +9 prvi slobodan dan
- **Stvarni rezultat:** 
a) rezervacija je odbijena, uz poruku da je vozilo već rezervisano u tom periodu.
b)  rezervacija je poslata
- **Status:** Prošlo

## GS04: datum završetka pre početka (neispravan unos)

- **Funkcionalnost:** rezervacija vozila
- **Početno stanje:** prijavljen klijent, bilo koje slobodno vozilo
- **Koraci:** datum od = +10, datum do = +8
- **Očekivano:** odbijeno porukom o datumu završetka, u bazi nema novog reda
- **Stvarni rezultat:** rezervacija nije moguca, sa porukom "Datum završetka ne može biti pre datuma početka."
- **Status:** Prošlo

## GS05: trajanje rezervacije (granica od 60 dana)

- **Funkcionalnost:** rezervacija vozila
- **Početno stanje:** prijavljen klijent, Yaris slobodan u periodu od +10 pa nadalje
- **Koraci:** 
a) prvo datum od = +10, datum do = +70 (61 dan). 
b) zatim datum od = +10, datum do = +69 (60 dana)
- **Očekivano:** 
a) odbijeno ("najviše 60 dana"), 
b) prolazi
- **Stvarni rezultat:** 
a) rezervacija je odbijena uz poruku "Rezervacija može trajati najviše 60 dana."
b)rezervacija je prosla
- **Status:** Prošlo

## GS06: neispravna cena pri dodavanju vozila (granice vrednosti)

- **Funkcionalnost:** dodavanje vozila
- **Početno stanje:** prijavljen autoplac `info@acbeograd.rs`, forma "Dodaj vozilo", sva ostala polja ispravno popunjena (jedinstvena registarska oznaka, godište 2020)
- **Koraci:** upisati cenu redom: `0`, `-5`, `abc`, `10001`, pa `10000`
- **Očekivano:** `0`, `-5`, `abc` i `10001` odbijeni sa porukom o ceni, a `10000` prolazi i oglas ostaje "Na čekanju"
- **Stvarni rezultat:** cene 0, -5 i 10001 su odbijene sa porukom da cena mora bit veća od 0 i najviše 10000, dok je abc odbijeno sa porukom da cena mora biti broj. 10000 je prihvaceno.
- **Status:** Prošlo.

## GS07: duplikat registarske oznake (identitet zapisa)

- **Funkcionalnost:** dodavanje vozila
- **Početno stanje:** vozilo sa oznakom `BG 101-AA` već postoji
- **Koraci:** dodati novo vozilo sa registarskom oznakom `bg 101-aa`
- **Očekivano:** odbijeno porukom da vozilo sa tom oznakom već postoji (provera ne razlikuje mala i velika slova), nije dodato ništa
- **Stvarni rezultat:** odbijena rezervacija sa porukom "Vozilo sa tom registarskom oznakom već postoji"
- **Status:** Prošlo

## GS08: brisanje vozila (povezani podaci)

- **Funkcionalnost:** brisanje vozila
- **Početno stanje:** Golf `BG 101-AA` ima rezervaciju, a vozilo dodato u GS06 (cena 10000) nema nijednu
- **Koraci:** 
a) autoplac pokuša da obriše Golf. 
b) autoplac briše vozilo bez rezervacija
- **Očekivano:** 
a) odbijeno ("Vozilo ima rezervacije i ne može se obrisati"), vozilo i oglas ostaju u bazi. 
b) obrisano zajedno sa oglasom (u tabelama `vozilo` i `oglas` nema tog reda)
- **Stvarni rezultat:**
a) zahtev za brisanje odbijen jer vozilo već ima rezervacije
b) vozilo je obrisano
- **Status:** Prošlo

## GS09: plaćanje u dva dela

- **Funkcionalnost:** plaćanje rezervacije
- **Početno stanje:** Ana ima potvrđenu rezervaciju Golfa, ukupna cena 120.00 € (4 dana)
- **Koraci:** Moje rezervacije, Detalji, izabrati način plaćanja, "Uplati: kapara", zatim "Uplati: preostali iznos"
- **Očekivano:** kapara 36.00 €, zatim preostali iznos 84.00 €, status plaćanja "plaćeno u celosti", dugme "Otkaži rezervaciju" nestaje, u tabeli `uplata` dva reda sa tipom "Kapara" i "Preostali iznos"
- **Stvarni rezultat:** plaćanje: plaćeno u celosti, dva reda u tabeli uplata
- **Status:** Prošlo

## GS10: otkazivanje posle kapare

- **Funkcionalnost:** otkazivanje rezervacije
- **Početno stanje:** nova rezervacija potvrđena od administratora, uplaćena samo kapara
- **Koraci:** klijent klikne "Otkaži rezervaciju"
- **Očekivano:** rezervacija je "Otkazana", poruka da se kapara ne vraća, uplata ostaje u tabeli `uplata`, status plaćanja "kapara zadržana"
- **Stvarni rezultat:** rezervacija uspesno otkazana uz poruku da se kapara ne vraća, red ostao u tabeli uplata
- **Status:** Prošlo

## GS11: pristup tuđim podacima i zabranjenim stranama

- **Funkcionalnost:** kontrola pristupa
- **Početno stanje:** Ana prijavljena
- **Koraci:** 
a) otvoriti `/admin`. 
b) otvoriti Markovu rezervaciju (`/rezervacija/2`). c) otvoriti `/rezervacija/999`. 
d) odjaviti se pa otvoriti `/rezervacije`
- **Očekivano:** 
a) greška 403, 
b) greška 403, 
c) greška 404, 
d) preusmerenje na prijavu
- **Stvarni rezultat:** 
a) i b) greška 403,
c) greška 404,
d) preusmerenje na prijavu
- **Status:** Prošlo

## GS12: prijava i registracija

- **Funkcionalnost:** prijava i registracija klijenta
- **Početno stanje:** odjavljen korisnik
- **Koraci:** 
a) prijava sa pogrešnom lozinkom. 
b) registracija sa lozinkom od 3 znaka. 
c) registracija sa lozinkama koje se ne poklapaju. d) registracija sa već postojećim emailom (`ana.jovic@mail.com`)
- **Očekivano:** 
a) "Pogrešan email ili lozinka", 
b) odbijeno (najmanje 6 znakova), 
c) odbijeno, 
d) odbijeno (email već postoji), u tabeli `klijent` nema novih redova
- **Stvarni rezultat:**
a) neuspešna prijava, pogrešan email ili lozinka
b) odbijena registracija, "Lozinka mora imati najmanje 6 znakova"
c) odbijena registracija, "Lozinke se ne poklapaju"
d) odbijena registracija, "Email već postoji u bazi."
- **Status:** Prošlo

---

## Poznate greške i ograničenja

- Plaćena rezervacija se ne može otkazati i nema povraćaja novca (kapara se ne vraća).
- Plaćanje je evidencija uplate, nema prave naplate karticom. Iznos se ne čuva u tabeli `Uplata`, nego se računa iz ukupne cene (kapara je 30%).
- Tabela `Iznajmljivanje` iz ER modela nije implementirana, izdavanje i vraćanje vozila odvija se van sistema.
- Slika vozila zavisi od modela, a ne od vozila, i nema slanja slika kroz formu.
- Novi modeli automobila se ne mogu dodati kroz aplikaciju, već samo direktno u bazu podataka.
- Registracija autoplaca i administratora ne postoji, nalozi se prave u probnim podacima.
- Nema automatskih testova, provere su ručne.

## Rezime

Ručno je izvedeno 12 provera koje pokrivaju glavne tokove aplikacije:

- rezervaciju vozila (uspešan tok, preklapanje datuma, granice trajanja)
- unos i izmenu vozila (cena, duplikat registarske oznake)
- brisanje vozila sa povezanim rezervacijama
- plaćanje u dva dela (kapara i preostali iznos) i otkazivanje
- kontrolu pristupa po ulogama (klijent, autoplac, administrator)
- prijavu i registraciju

Prošlo: __ od 12. Palo: __. Ispravljeno posle prve provere: __.