from datetime import date, timedelta, datetime
from decimal import Decimal, InvalidOperation
from functools import wraps
from werkzeug.security import check_password_hash, generate_password_hash

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from flask_wtf import CSRFProtect
from sqlalchemy import URL
from sqlalchemy.exc import SQLAlchemyError

from dotenv import load_dotenv
import os

load_dotenv()


app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

app.config["SQLALCHEMY_DATABASE_URI"] = URL.create(
    "mysql+pymysql",
    username="root",
    password="",
    host="127.0.0.1",
    port=3306,
    database="car_platform",
    query={"charset": "utf8mb4"}
)


from models import (
    db, STATUSI_OGLASA, STATUSI_REZERVACIJE,
    Autoplac, ModelVozila, Vozilo, Administrator, StatusOglasa, Oglas,
    Klijent, StatusRezervacije, Rezervacija, Uplata
)

csrf = CSRFProtect(app)
db.init_app(app)


KAROSERIJE = ["Hečbek", "Limuzina", "Karavan", "SUV", "Kupe"]
MENJACI = ["Manuelni", "Automatski"]
POLJA_VOZILA = ["sifra_modela", "registarska_oznaka", "karoserija",
                "tip_menjaca", "godiste", "cena_po_danu", "dodatne_informacije"]
POLJA_KLIJENTA = ["ime", "prezime", "pol", "broj_vozacke_dozvole",
                  "adresa", "telefon", "email"]
NAJDUZA_REZERVACIJA = 60  # dana
NAJKRACA_LOZINKA = 6
NACINI_PLACANJA = ["Kartica", "Uplata na račun"]
KAPARA_PROCENAT = 30  # kapara je 30% ukupne cene

# Koja klasa modela odgovara kojoj ulozi pri prijavi
ULOGE = {"klijent": Klijent, "autoplac": Autoplac, "administrator": Administrator}


# ---------------------------------------------------------------- pomoćne funkcije

def nadji_status(klasa, naziv):
    """Vraća red iz tabele statusa po nazivu (npr. 'Aktivan')."""
    return db.session.scalar(db.select(klasa).where(klasa.naziv_statusa == naziv))


def sacuvaj_promene():
    """Commit; pri grešci baze rollback i poruka. Vraća True/False."""
    try:
        db.session.commit()
        return True
    except SQLAlchemyError:
        db.session.rollback()
        flash("Greška pri čuvanju u bazi. Promena nije sačuvana.")
        return False


def procitaj_formu(polja):
    return {p: request.form.get(p, "").strip() for p in polja}

def iznos_kapare(r):
    return (r.ukupna_cena * KAPARA_PROCENAT / 100).quantize(Decimal("0.01"))


def sledeca_uplata(r):
    """Šta klijent sledeće treba da uplati: 'Kapara', 'Preostali iznos', ili None ako je sve plaćeno."""
    tipovi = {u.tip_uplate for u in r.uplate}
    if "Kapara" not in tipovi:
        return "Kapara"
    if "Preostali iznos" not in tipovi:
        return "Preostali iznos"
    return None


def iznos_uplate(r, tip):
    if tip == "Kapara":
        return iznos_kapare(r)
    return r.ukupna_cena - iznos_kapare(r)


def placanje_status(r):
    if r.status.naziv_statusa == "Otkazana" and r.uplate:
        return "kapara zadržana (ne vraća se)"
    sledeca = sledeca_uplata(r)
    if sledeca == "Kapara":
        return "nije plaćeno"
    if sledeca == "Preostali iznos":
        return "kapara plaćena"
    return "plaćeno u celosti"


# ---------------------------------------------------------------- prijava i uloge

def uloga_obavezna(*dozvoljene):
    """Dekorator: ruta je dostupna samo prijavljenom korisniku jedne od navedenih uloga.
    Neprijavljen korisnik ide na prijavu, a prijavljen sa pogrešnom ulogom dobija 403."""
    def dekorator(funkcija):
        @wraps(funkcija)
        def omotac(*args, **kwargs):
            if "uloga" not in session:
                flash("Prijavite se da biste nastavili.")
                return redirect(url_for("prijava"))
            if session["uloga"] not in dozvoljene:
                abort(403)
            return funkcija(*args, **kwargs)
        return omotac
    return dekorator


@app.context_processor
def podaci_o_korisniku():
    """Čini uloga, korisnik_id i korisnik_ime dostupnim u svim šablonima."""
    return {"uloga": session.get("uloga"),
            "korisnik_id": session.get("korisnik_id"),
            "korisnik_ime": session.get("ime"),
            "placanje_status": placanje_status}


def identitet(uloga, korisnik):
    """Vraća (šifru, ime za prikaz) prijavljenog korisnika."""
    if uloga == "klijent":
        return korisnik.sifra_klijenta, f"{korisnik.ime} {korisnik.prezime}"
    if uloga == "autoplac":
        return korisnik.sifra_autoplaca, korisnik.naziv_autoplaca
    return korisnik.sifra_administratora, f"{korisnik.ime} {korisnik.prezime}"


def sme_da_vidi(r):
    """Rezervaciju vidi administrator, klijent koji ju je napravio i autoplac čije je vozilo."""
    uloga = session.get("uloga")
    korisnik_id = session.get("korisnik_id")
    return (uloga == "administrator"
            or (uloga == "klijent" and r.sifra_klijenta == korisnik_id)
            or (uloga == "autoplac" and r.vozilo.sifra_autoplaca == korisnik_id))


@app.route("/prijava", methods=["GET", "POST"])
def prijava():
    forma = {"email": "", "uloga": "klijent"}
    greske = []
    if request.method == "POST":
        forma = procitaj_formu(["email", "uloga"])
        lozinka = request.form.get("lozinka", "")  # lozinku ne sečemo i ne vraćamo u formu
        klasa = ULOGE.get(forma["uloga"])
        korisnik = None
        if klasa is not None:
            korisnik = db.session.scalar(db.select(klasa).where(klasa.email == forma["email"]))
        # Ista poruka za nepostojeći email i pogrešnu lozinku
        if korisnik is None or not check_password_hash(korisnik.lozinka_hash, lozinka):
            greske.append("Pogrešan email ili lozinka.")
        else:
            korisnik_id, ime = identitet(forma["uloga"], korisnik)
            session.clear()
            session["uloga"] = forma["uloga"]
            session["korisnik_id"] = korisnik_id
            session["ime"] = ime
            flash(f"Dobrodošli, {ime}.")
            if forma["uloga"] == "autoplac":
                return redirect(url_for("autoplac", autoplac_id=korisnik_id), code=303)
            if forma["uloga"] == "administrator":
                return redirect(url_for("admin"), code=303)
            return redirect(url_for("ponuda"), code=303)
        return render_template("prijava.html", forma=forma, greske=greske), 400
    return render_template("prijava.html", forma=forma, greske=greske)


@app.route("/odjava", methods=["POST"])
def odjava():
    session.clear()
    flash("Odjavljeni ste.")
    return redirect(url_for("pocetna"), code=303)


# ---------------------------------------------------------------- provere unosa

def proveri_vozilo(forma, vozilo_id=None):
    greske = []
    podaci = {}

    try:
        podaci["sifra_modela"] = int(forma["sifra_modela"])
        if db.session.get(ModelVozila, podaci["sifra_modela"]) is None:
            greske.append("Izabrani model ne postoji.")
    except ValueError:
        greske.append("Izaberite model vozila.")

    reg = forma["registarska_oznaka"].upper()
    podaci["registarska_oznaka"] = reg
    if not reg:
        greske.append("Registarska oznaka je obavezna.")
    elif len(reg) > 20:
        greske.append("Registarska oznaka može imati najviše 20 znakova.")
    else:
        upit = db.select(Vozilo).where(Vozilo.registarska_oznaka == reg)
        if vozilo_id is not None:  # pri izmeni ne poredimo vozilo sa samim sobom
            upit = upit.where(Vozilo.sifra_vozila != vozilo_id)
        if db.session.scalars(upit).first():
            greske.append("Vozilo sa tom registarskom oznakom već postoji.")

    podaci["karoserija"] = forma["karoserija"]
    if forma["karoserija"] not in KAROSERIJE:
        greske.append("Izaberite karoseriju iz liste.")

    podaci["tip_menjaca"] = forma["tip_menjaca"]
    if forma["tip_menjaca"] not in MENJACI:
        greske.append("Izaberite tip menjača iz liste.")

    try:
        godiste = int(forma["godiste"])
        podaci["godiste"] = godiste
        if not 1990 <= godiste <= date.today().year + 1:
            greske.append(f"Godište mora biti od 1990 do {date.today().year + 1}.")
    except ValueError:
        greske.append("Godište mora biti ceo broj.")

    try:
        cena = Decimal(forma["cena_po_danu"].replace(",", "."))
        podaci["cena_po_danu"] = cena
        if not cena.is_finite() or not 0 < cena <= 10000:
            greske.append("Cena po danu mora biti veća od 0 i najviše 10000.")
    except InvalidOperation:
        greske.append("Cena po danu mora biti broj.")

    if len(forma["dodatne_informacije"]) > 1000:
        greske.append("Dodatne informacije mogu imati najviše 1000 znakova.")
    podaci["dodatne_informacije"] = forma["dodatne_informacije"] or None
    return podaci, greske


def proveri_rezervaciju(forma, vozilo):
    greske = []
    podaci = {}

    try:
        podaci["sifra_klijenta"] = int(forma["sifra_klijenta"])
        if db.session.get(Klijent, podaci["sifra_klijenta"]) is None:
            greske.append("Izabrani klijent ne postoji.")
    except ValueError:
        greske.append("Izaberite klijenta.")

    try:
        datum_od = date.fromisoformat(forma["datum_od"])
        datum_do = date.fromisoformat(forma["datum_do"])
    except ValueError:
        greske.append("Unesite oba datuma u ispravnom formatu.")
        return podaci, greske

    podaci["datum_od"], podaci["datum_do"] = datum_od, datum_do
    if datum_od < date.today():
        greske.append("Datum početka ne može biti u prošlosti.")
    elif datum_do < datum_od:
        greske.append("Datum završetka ne može biti pre datuma početka.")
    elif (datum_do - datum_od).days + 1 > NAJDUZA_REZERVACIJA:
        greske.append(f"Rezervacija može trajati najviše {NAJDUZA_REZERVACIJA} dana.")
    else:
        # Poslovno pravilo: nema preklapanja sa neotkazanim rezervacijama istog vozila.
        upit = (
            db.select(Rezervacija).join(Rezervacija.status)
            .where(Rezervacija.sifra_vozila == vozilo.sifra_vozila,
                   StatusRezervacije.naziv_statusa != "Otkazana",
                   Rezervacija.datum_od <= datum_do,
                   Rezervacija.datum_do >= datum_od)
        )
        if db.session.scalars(upit).first():
            greske.append("Vozilo je u tom periodu već rezervisano.")
    return podaci, greske


def proveri_klijenta(forma):
    greske = []
    obavezna = [("ime", "Ime"), ("prezime", "Prezime"),
                ("broj_vozacke_dozvole", "Broj vozačke dozvole"),
                ("telefon", "Telefon"), ("email", "Email")]
    for polje, naziv in obavezna:
        if not forma[polje]:
            greske.append(f"{naziv} je obavezno polje.")
    if forma["pol"] not in ("", "M", "Ž"):
        greske.append("Pol mora biti M ili Ž.")
    if forma["email"] and "@" not in forma["email"]:
        greske.append("Email nije ispravan.")
    for polje, naziv in [("email", "Email"), ("broj_vozacke_dozvole", "Broj vozačke dozvole")]:
        if forma[polje] and db.session.scalars(
                db.select(Klijent).where(getattr(Klijent, polje) == forma[polje])).first():
            greske.append(f"{naziv} već postoji u bazi.")
    podaci = dict(forma)
    podaci["pol"] = forma["pol"] or None
    podaci["adresa"] = forma["adresa"] or None
    return podaci, greske


# ---------------------------------------------------------------- javne stranice i klijent

@app.route("/")
def pocetna():
    return render_template("pocetna.html")


@app.route("/ponuda")
def ponuda():
    marka = request.args.get("marka", "").strip()
    mesto = request.args.get("mesto", "").strip()
    menjac = request.args.get("menjac", "").strip()
    cena_tekst = request.args.get("cena_do", "").strip()
    greske = []

    upit = (
        db.select(Oglas)
        .join(Oglas.vozilo).join(Vozilo.model).join(Vozilo.autoplac).join(Oglas.status)
        .where(StatusOglasa.naziv_statusa == "Aktivan")
    )
    if marka:
        upit = upit.where(ModelVozila.marka == marka)
    if mesto:
        upit = upit.where(Autoplac.mesto == mesto)
    if menjac:
        upit = upit.where(Vozilo.tip_menjaca == menjac)
    if cena_tekst:
        try:
            cena_do = Decimal(cena_tekst.replace(",", "."))
            if not cena_do.is_finite() or cena_do <= 0:
                raise InvalidOperation
            upit = upit.where(Vozilo.cena_po_danu <= cena_do)
        except InvalidOperation:
            greske.append("Maksimalna cena mora biti broj veći od 0. Filter cene je zanemaren.")
    upit = upit.order_by(Vozilo.cena_po_danu, Oglas.sifra_oglasa)
    oglasi = db.session.scalars(upit).all()

    marke = db.session.scalars(db.select(ModelVozila.marka).distinct().order_by(ModelVozila.marka)).all()
    mesta = db.session.scalars(db.select(Autoplac.mesto).distinct().order_by(Autoplac.mesto)).all()
    return render_template("ponuda.html", oglasi=oglasi, marke=marke, mesta=mesta,
                           menjaci=MENJACI, greske=greske,
                           filter={"marka": marka, "mesto": mesto,
                                   "menjac": menjac, "cena_do": cena_tekst})


@app.route("/oglas/<int:oglas_id>", methods=["GET", "POST"])
def oglas(oglas_id):
    o = db.get_or_404(Oglas, oglas_id)
    if o.status.naziv_statusa != "Aktivan":
        abort(404)  # klijenti vide samo odobrene oglase
    forma = {"datum_od": "", "datum_do": ""}
    greske = []

    if request.method == "POST":
        if session.get("uloga") != "klijent":
            flash("Rezervaciju može da napravi samo prijavljen klijent.")
            return redirect(url_for("prijava"), code=303)
        forma = procitaj_formu(forma.keys())
        # Klijent dolazi iz sesije, ne iz forme: niko ne može da rezerviše u tuđe ime.
        forma["sifra_klijenta"] = str(session["korisnik_id"])
        podaci, greske = proveri_rezervaciju(forma, o.vozilo)
        if not greske:
            r = Rezervacija(
                sifra_vozila=o.sifra_vozila,
                sifra_statusa_rezervacije=nadji_status(
                    StatusRezervacije, "Na čekanju").sifra_statusa_rezervacije,
                **podaci)
            db.session.add(r)
            if sacuvaj_promene():
                flash("Rezervacija je poslata i čeka potvrdu administratora.")
                return redirect(url_for("rezervacija", rezervacija_id=r.sifra_rezervacije),
                                code=303)
        return render_template("oglas.html", oglas=o, forma=forma, greske=greske), 400
    return render_template("oglas.html", oglas=o, forma=forma, greske=greske)


@app.route("/rezervacije")
@uloga_obavezna("klijent", "autoplac", "administrator")
def rezervacije():
    upit = db.select(Rezervacija).order_by(Rezervacija.datum_od.desc(),
                                           Rezervacija.sifra_rezervacije.desc())
    if session["uloga"] == "klijent":      # klijent vidi samo svoje rezervacije
        upit = upit.where(Rezervacija.sifra_klijenta == session["korisnik_id"])
    elif session["uloga"] == "autoplac":   # autoplac vidi rezervacije svojih vozila
        upit = upit.join(Rezervacija.vozilo).where(Vozilo.sifra_autoplaca == session["korisnik_id"])
    return render_template("rezervacije.html",
                           rezervacije=db.session.scalars(upit).all())


@app.route("/rezervacija/<int:rezervacija_id>")
@uloga_obavezna("klijent", "autoplac", "administrator")
def rezervacija(rezervacija_id):
    r = db.get_or_404(Rezervacija, rezervacija_id)
    if not sme_da_vidi(r):
        abort(403)
    sledeca = sledeca_uplata(r)
    iznos = iznos_uplate(r, sledeca) if sledeca else None
    return render_template("rezervacija.html", r=r, nacini=NACINI_PLACANJA,
                           sledeca=sledeca, iznos=iznos)


@app.route("/rezervacija/<int:rezervacija_id>/otkazi", methods=["POST"])
@uloga_obavezna("klijent", "autoplac", "administrator")
def otkazi_rezervaciju(rezervacija_id):
    r = db.get_or_404(Rezervacija, rezervacija_id)
    if not sme_da_vidi(r):
        abort(403)
    if r.status.naziv_statusa not in ("Na čekanju", "Potvrđena"):
        flash(f"Rezervacija se ne može otkazati (status: {r.status.naziv_statusa}).")
    elif sledeca_uplata(r) is None:
        flash("Rezervacija plaćena u celosti ne može se otkazati.")
    else:
        r.status = nadji_status(StatusRezervacije, "Otkazana")
        if sacuvaj_promene():
            flash("Rezervacija je otkazana." + (" Uplaćena kapara se ne vraća." if r.uplate else ""))
    return redirect(url_for("rezervacija", rezervacija_id=r.sifra_rezervacije), code=303)


@app.route("/rezervacija/<int:rezervacija_id>/placanje", methods=["POST"])
@uloga_obavezna("klijent")
def plati_rezervaciju(rezervacija_id):
    r = db.get_or_404(Rezervacija, rezervacija_id)
    if r.sifra_klijenta != session["korisnik_id"]:  # klijent plaća samo svoju rezervaciju
        abort(403)
    nacin = request.form.get("nacin_placanja", "")
    tip = request.form.get("tip_uplate", "")
    sledeca = sledeca_uplata(r)
    if r.status.naziv_statusa != "Potvrđena":
        flash("Plaćanje je moguće samo za potvrđenu rezervaciju.")
    elif sledeca is None:
        flash("Rezervacija je već u potpunosti plaćena.")
    elif tip != sledeca:
        # Zaštita od dvostrukog klika: forma je poslata za uplatu koja je već evidentirana
        flash("Stanje plaćanja se promenilo. Proverite uplate i pokušajte ponovo.")
    elif nacin not in NACINI_PLACANJA:
        flash("Izaberite način plaćanja.")
    else:
        db.session.add(Uplata(rezervacija=r, tip_uplate=sledeca, nacin_placanja=nacin))
        if sacuvaj_promene():
            flash(f"Uplata je evidentirana: {sledeca.lower()}.")
    return redirect(url_for("rezervacija", rezervacija_id=r.sifra_rezervacije), code=303)


@app.route("/registracija", methods=["GET", "POST"])
def novi_klijent():
    forma = {p: "" for p in POLJA_KLIJENTA}
    greske = []
    if request.method == "POST":
        forma = procitaj_formu(POLJA_KLIJENTA)
        lozinka = request.form.get("lozinka", "")
        lozinka2 = request.form.get("lozinka2", "")
        podaci, greske = proveri_klijenta(forma)
        if len(lozinka) < NAJKRACA_LOZINKA:
            greske.append(f"Lozinka mora imati najmanje {NAJKRACA_LOZINKA} znakova.")
        elif lozinka != lozinka2:
            greske.append("Lozinke se ne poklapaju.")
        if not greske:
            podaci["lozinka_hash"] = generate_password_hash(lozinka)
            db.session.add(Klijent(**podaci))
            if sacuvaj_promene():
                flash("Nalog je napravljen. Sada se možete prijaviti.")
                return redirect(url_for("prijava"), code=303)
        return render_template("klijent_forma.html", forma=forma, greske=greske), 400
    return render_template("klijent_forma.html", forma=forma, greske=greske)


# ---------------------------------------------------------------- autoplac

@app.route("/autoplac/<int:autoplac_id>")
@uloga_obavezna("autoplac")
def autoplac(autoplac_id):
    a = db.get_or_404(Autoplac, autoplac_id)
    if a.sifra_autoplaca != session["korisnik_id"]:  # autoplac vidi samo svoju stranu
        abort(403)
    return render_template("autoplac.html", a=a)


@app.route("/autoplac/<int:autoplac_id>/vozilo/novo", methods=["GET", "POST"])
@uloga_obavezna("autoplac")
def novo_vozilo(autoplac_id):
    a = db.get_or_404(Autoplac, autoplac_id)
    if a.sifra_autoplaca != session["korisnik_id"]:  # samo u svoj autoplac
        abort(403)
    forma = {p: "" for p in POLJA_VOZILA}
    greske = []
    if request.method == "POST":
        forma = procitaj_formu(POLJA_VOZILA)
        podaci, greske = proveri_vozilo(forma)
        if not greske:
            info = podaci.pop("dodatne_informacije")
            v = Vozilo(sifra_autoplaca=a.sifra_autoplaca, **podaci)
            o = Oglas(vozilo=v, dodatne_informacije=info,
                      sifra_statusa_oglasa=nadji_status(
                          StatusOglasa, "Na čekanju").sifra_statusa_oglasa)
            db.session.add(v)
            db.session.add(o)
            if sacuvaj_promene():
                flash("Vozilo je dodato. Oglas čeka odobrenje administratora.")
                return redirect(url_for("autoplac", autoplac_id=a.sifra_autoplaca), code=303)
        return render_template("vozilo_forma.html", naslov="Novo vozilo", a=a, forma=forma,
                               greske=greske, modeli=sviModeli(), karoserije=KAROSERIJE,
                               menjaci=MENJACI), 400
    return render_template("vozilo_forma.html", naslov="Novo vozilo", a=a, forma=forma,
                           greske=greske, modeli=sviModeli(), karoserije=KAROSERIJE,
                           menjaci=MENJACI)


def sviModeli():
    return db.session.scalars(
        db.select(ModelVozila).order_by(ModelVozila.marka, ModelVozila.naziv_modela)).all()


@app.route("/vozilo/<int:vozilo_id>/izmena", methods=["GET", "POST"])
@uloga_obavezna("autoplac")
def izmeni_vozilo(vozilo_id):
    v = db.get_or_404(Vozilo, vozilo_id)
    if v.sifra_autoplaca != session["korisnik_id"]:  # samo svoja vozila
        abort(403)
    o = v.oglasi[0] if v.oglasi else None
    forma = {
        "sifra_modela": str(v.sifra_modela),
        "registarska_oznaka": v.registarska_oznaka,
        "karoserija": v.karoserija,
        "tip_menjaca": v.tip_menjaca,
        "godiste": str(v.godiste),
        "cena_po_danu": str(v.cena_po_danu),
        "dodatne_informacije": (o.dodatne_informacije or "") if o else "",
    }
    greske = []
    if request.method == "POST":
        forma = procitaj_formu(POLJA_VOZILA)
        podaci, greske = proveri_vozilo(forma, vozilo_id=v.sifra_vozila)
        if not greske:
            info = podaci.pop("dodatne_informacije")
            for polje, vrednost in podaci.items():
                setattr(v, polje, vrednost)
            if o:
                o.dodatne_informacije = info
            if sacuvaj_promene():
                flash("Vozilo je izmenjeno.")
                return redirect(url_for("autoplac", autoplac_id=v.sifra_autoplaca), code=303)
        return render_template("vozilo_forma.html", naslov="Izmena vozila", a=v.autoplac,
                               forma=forma, greske=greske, modeli=sviModeli(),
                               karoserije=KAROSERIJE, menjaci=MENJACI), 400
    return render_template("vozilo_forma.html", naslov="Izmena vozila", a=v.autoplac,
                           forma=forma, greske=greske, modeli=sviModeli(),
                           karoserije=KAROSERIJE, menjaci=MENJACI)


@app.route("/vozilo/<int:vozilo_id>/brisanje", methods=["GET", "POST"])
@uloga_obavezna("autoplac")
def obrisi_vozilo(vozilo_id):
    v = db.get_or_404(Vozilo, vozilo_id)
    if v.sifra_autoplaca != session["korisnik_id"]:  # samo svoja vozila
        abort(403)
    ima_rezervacije = len(v.rezervacije) > 0
    if request.method == "POST":
        # Poslovno pravilo: vozilo na koje se pozivaju rezervacije se ne briše.
        if ima_rezervacije:
            flash("Vozilo ima rezervacije i ne može se obrisati.")
            return redirect(url_for("autoplac", autoplac_id=v.sifra_autoplaca), code=303)
        for o in list(v.oglasi):
            db.session.delete(o)
        db.session.delete(v)
        if sacuvaj_promene():
            flash("Vozilo je obrisano.")
        return redirect(url_for("autoplac", autoplac_id=v.sifra_autoplaca), code=303)
    return render_template("vozilo_brisanje.html", v=v, ima_rezervacije=ima_rezervacije)


# ---------------------------------------------------------------- administrator

@app.route("/admin")
@uloga_obavezna("administrator")
def admin():
    oglasi = db.session.scalars(
        db.select(Oglas).join(Oglas.status)
        .where(StatusOglasa.naziv_statusa == "Na čekanju")
        .order_by(Oglas.datum_postavljanja, Oglas.sifra_oglasa)).all()
    rezervacije_cekanje = db.session.scalars(
        db.select(Rezervacija).join(Rezervacija.status)
        .where(StatusRezervacije.naziv_statusa == "Na čekanju")
        .order_by(Rezervacija.datum_od)).all()
    return render_template("admin.html", oglasi=oglasi, rezervacije=rezervacije_cekanje)


def prvi_administrator():
    return db.session.scalars(db.select(Administrator).order_by(Administrator.sifra_administratora)).first()


@app.route("/admin/oglas/<int:oglas_id>/<akcija>", methods=["POST"])
@uloga_obavezna("administrator")
def admin_oglas(oglas_id, akcija):
    if akcija not in ("odobri", "odbij"):
        abort(404)
    o = db.get_or_404(Oglas, oglas_id)
    if o.status.naziv_statusa != "Na čekanju":
        flash("Oglas je već obrađen.")
    else:
        o.status = nadji_status(StatusOglasa, "Aktivan" if akcija == "odobri" else "Odbijen")
        o.sifra_administratora = session["korisnik_id"]  # administrator koji je obradio oglas
        if sacuvaj_promene():
            flash("Oglas je odobren." if akcija == "odobri" else "Oglas je odbijen.")
    return redirect(url_for("admin"), code=303)


@app.route("/admin/rezervacija/<int:rezervacija_id>/<akcija>", methods=["POST"])
@uloga_obavezna("administrator")
def admin_rezervacija(rezervacija_id, akcija):
    if akcija not in ("potvrdi", "odbij"):
        abort(404)
    r = db.get_or_404(Rezervacija, rezervacija_id)
    if r.status.naziv_statusa != "Na čekanju":
        flash("Rezervacija je već obrađena.")
    else:
        r.status = nadji_status(StatusRezervacije, "Potvrđena" if akcija == "potvrdi" else "Otkazana")
        r.sifra_administratora = session["korisnik_id"]
        if sacuvaj_promene():
            flash("Rezervacija je potvrđena." if akcija == "potvrdi" else "Rezervacija je odbijena.")
    return redirect(url_for("admin"), code=303)


# ---------------------------------------------------------------- CLI komande

@app.cli.command("init-db")
def init_db():
    db.create_all()
    print("Tabele su kreirane.")


@app.cli.command("primer-podaci")
def primer_podaci():
    if db.session.scalars(db.select(StatusOglasa)).first():
        print("Tabele već imaju podatke, ništa nije dodato.")
        return
    lozinka = generate_password_hash("lozinka123")
    s_oglasa = {n: StatusOglasa(naziv_statusa=n) for n in STATUSI_OGLASA}
    s_rez = {n: StatusRezervacije(naziv_statusa=n) for n in STATUSI_REZERVACIJE}
    admin_1 = Administrator(ime="Marija", prezime="Ilić", email="marija.ilic@carplatform.com", lozinka_hash=lozinka)

    a1 = Autoplac(naziv_autoplaca="Auto centar Beograd", adresa="Bulevar oslobođenja 10",
                  mesto="Beograd", telefon="011/123-4567", email="info@acbeograd.rs",
                  ziro_racun="160-0000000001-11", lozinka_hash=lozinka)
    a2 = Autoplac(naziv_autoplaca="Novi Sad Cars", adresa="Futoška 25", mesto="Novi Sad",
                  telefon="021/765-4321", email="kontakt@nscars.rs", ziro_racun="160-0000000002-22", lozinka_hash=lozinka)

    m1 = ModelVozila(marka="Volkswagen", naziv_modela="Golf 7")
    m2 = ModelVozila(marka="Škoda", naziv_modela="Octavia")
    m3 = ModelVozila(marka="Toyota", naziv_modela="Yaris")
    m4 = ModelVozila(marka="BMW", naziv_modela="X3")

    v1 = Vozilo(autoplac=a1, model=m1, registarska_oznaka="BG 101-AA", karoserija="Hečbek",
                tip_menjaca="Manuelni", godiste=2019, cena_po_danu=Decimal("30.00"))
    v2 = Vozilo(autoplac=a1, model=m2, registarska_oznaka="BG 202-BB", karoserija="Karavan",
                tip_menjaca="Automatski", godiste=2021, cena_po_danu=Decimal("45.00"))
    v3 = Vozilo(autoplac=a1, model=m4, registarska_oznaka="BG 303-CC", karoserija="SUV",
                tip_menjaca="Automatski", godiste=2022, cena_po_danu=Decimal("80.00"))
    v4 = Vozilo(autoplac=a2, model=m3, registarska_oznaka="NS 404-DD", karoserija="Hečbek",
                tip_menjaca="Manuelni", godiste=2020, cena_po_danu=Decimal("25.00"))
    v5 = Vozilo(autoplac=a2, model=m1, registarska_oznaka="NS 505-EE", karoserija="Hečbek",
                tip_menjaca="Automatski", godiste=2023, cena_po_danu=Decimal("40.00"))

    oglasi = [
        Oglas(vozilo=v1, status=s_oglasa["Aktivan"], administrator=admin_1,
              dodatne_informacije="Štedljiv dizel, klima, odličan za grad."),
        Oglas(vozilo=v2, status=s_oglasa["Aktivan"], administrator=admin_1,
              dodatne_informacije="Veliki prtljažnik, idealan za porodicu."),
        Oglas(vozilo=v3, status=s_oglasa["Aktivan"], administrator=admin_1),
        Oglas(vozilo=v4, status=s_oglasa["Aktivan"], administrator=admin_1,
              dodatne_informacije="Mali gradski automobil."),
        Oglas(vozilo=v5, status=s_oglasa["Na čekanju"],
              dodatne_informacije="Novo vozilo, čeka odobrenje."),
    ]

    k1 = Klijent(ime="Ana", prezime="Jović", pol="Ž", broj_vozacke_dozvole="1234567",
                 adresa="Knez Mihailova 5, Beograd", telefon="064/111-2223",
                 email="ana.jovic@mail.com", lozinka_hash=lozinka)
    k2 = Klijent(ime="Marko", prezime="Petrović", pol="M", broj_vozacke_dozvole="7654321",
                 telefon="065/333-4445", email="marko.p@mail.com", lozinka_hash=lozinka)
    k3 = Klijent(ime="Jelena", prezime="Stanić", pol="Ž", broj_vozacke_dozvole="1122334",
                 telefon="063/555-6667", email="jelena.s@mail.com", lozinka_hash=lozinka)

    danas = date.today()
    r1 = Rezervacija(klijent=k1, vozilo=v1, status=s_rez["Potvrđena"], administrator=admin_1,
                     datum_od=danas + timedelta(days=5), datum_do=danas + timedelta(days=8))
    r2 = Rezervacija(klijent=k2, vozilo=v2, status=s_rez["Na čekanju"],
                     datum_od=danas + timedelta(days=10), datum_do=danas + timedelta(days=12))


    dodatni_modeli = [
        ("Fiat", "Punto"), ("Fiat", "500"), ("Fiat", "Panda"),
        ("Opel", "Astra"), ("Opel", "Corsa"),
        ("Renault", "Clio"), ("Renault", "Megane"),
        ("Peugeot", "208"), ("Peugeot", "308"),
        ("Audi", "A3"), ("Audi", "A4"),
        ("Mercedes-Benz", "C klasa"),
        ("Volkswagen", "Passat"), ("Volkswagen", "Polo"),
        ("Ford", "Focus"), ("Ford", "Fiesta"),
        ("Škoda", "Fabia"), ("Hyundai", "i30"), ("Kia", "Sportage"),
        ("Dacia", "Duster"), ("Toyota", "Corolla"),
    ]
    db.session.add_all([ModelVozila(marka=m, naziv_modela=n) for m, n in dodatni_modeli])


    db.session.add_all([admin_1, a1, a2, k1, k2, k3, r1, r2, *oglasi,
                        *s_oglasa.values(), *s_rez.values()])
    try:
        db.session.commit()
        print("Probni podaci su dodati.")
    except SQLAlchemyError as e:
        db.session.rollback()
        print("Greška pri upisu:", e)