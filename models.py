from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

STATUSI_OGLASA = ["Na čekanju", "Aktivan", "Odbijen", "Uklonjen"]
STATUSI_REZERVACIJE = ["Na čekanju", "Potvrđena", "Otkazana", "Završena"]


class Autoplac(db.Model):
    __tablename__ = "autoplac"

    sifra_autoplaca = db.Column(db.Integer, primary_key=True)
    naziv_autoplaca = db.Column(db.String(100), nullable=False)
    adresa = db.Column(db.String(150), nullable=False)
    mesto = db.Column(db.String(80), nullable=False)
    telefon = db.Column(db.String(30), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    ziro_racun = db.Column(db.String(50), nullable=False)
    lozinka_hash = db.Column(db.String(255), nullable=False)

    vozila = db.relationship("Vozilo", back_populates="autoplac")


class ModelVozila(db.Model):
    __tablename__ = "model"

    sifra_modela = db.Column(db.Integer, primary_key=True)
    naziv_modela = db.Column(db.String(80), nullable=False)
    marka = db.Column(db.String(80), nullable=False)

    vozila = db.relationship("Vozilo", back_populates="model")


class Vozilo(db.Model):
    __tablename__ = "vozilo"

    sifra_vozila = db.Column(db.Integer, primary_key=True)
    sifra_autoplaca = db.Column(
        db.Integer, db.ForeignKey("autoplac.sifra_autoplaca"), nullable=False
    )
    sifra_modela = db.Column(
        db.Integer, db.ForeignKey("model.sifra_modela"), nullable=False
    )
    registarska_oznaka = db.Column(db.String(20), unique=True, nullable=False)
    karoserija = db.Column(db.String(50), nullable=False)
    tip_menjaca = db.Column(db.String(30), nullable=False)
    godiste = db.Column(db.Integer, nullable=False)
    cena_po_danu = db.Column(db.Numeric(10, 2), nullable=False)
    

    autoplac = db.relationship("Autoplac", back_populates="vozila")
    model = db.relationship("ModelVozila", back_populates="vozila")
    oglasi = db.relationship("Oglas", back_populates="vozilo")
    rezervacije = db.relationship("Rezervacija", back_populates="vozilo")


class Administrator(db.Model):
    __tablename__ = "administrator"

    sifra_administratora = db.Column(db.Integer, primary_key=True)
    ime = db.Column(db.String(50), nullable=False)
    prezime = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    lozinka_hash = db.Column(db.String(255), nullable=False)

    oglasi = db.relationship("Oglas", back_populates="administrator")
    rezervacije = db.relationship("Rezervacija", back_populates="administrator")


class StatusOglasa(db.Model):
    __tablename__ = "status_oglasa"

    sifra_statusa_oglasa = db.Column(db.Integer, primary_key=True)
    naziv_statusa = db.Column(db.String(50), unique=True, nullable=False)

    oglasi = db.relationship("Oglas", back_populates="status")


class Oglas(db.Model):
    __tablename__ = "oglas"

    sifra_oglasa = db.Column(db.Integer, primary_key=True)
    sifra_vozila = db.Column(
        db.Integer, db.ForeignKey("vozilo.sifra_vozila"), nullable=False
    )
    sifra_administratora = db.Column(
        db.Integer, db.ForeignKey("administrator.sifra_administratora"), nullable=True
    )
    sifra_statusa_oglasa = db.Column(
        db.Integer, db.ForeignKey("status_oglasa.sifra_statusa_oglasa"), nullable=False
    )
    dodatne_informacije = db.Column(db.Text, nullable=True)
    datum_postavljanja = db.Column(db.DateTime, nullable=False, default=datetime.now)

    vozilo = db.relationship("Vozilo", back_populates="oglasi")
    administrator = db.relationship("Administrator", back_populates="oglasi")
    status = db.relationship("StatusOglasa", back_populates="oglasi")


class Klijent(db.Model):
    __tablename__ = "klijent"

    sifra_klijenta = db.Column(db.Integer, primary_key=True)
    ime = db.Column(db.String(50), nullable=False)
    prezime = db.Column(db.String(50), nullable=False)
    pol = db.Column(db.String(20), nullable=True)
    broj_vozacke_dozvole = db.Column(db.String(30), nullable=True)
    adresa = db.Column(db.String(150), nullable=True)
    telefon = db.Column(db.String(30), nullable=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    lozinka_hash = db.Column(db.String(255), nullable=False)

    rezervacije = db.relationship("Rezervacija", back_populates="klijent")


class StatusRezervacije(db.Model):
    __tablename__ = "status_rezervacije"

    sifra_statusa_rezervacije = db.Column(db.Integer, primary_key=True)
    naziv_statusa = db.Column(db.String(50), unique=True, nullable=False)

    rezervacije = db.relationship("Rezervacija", back_populates="status")


class Rezervacija(db.Model):
    __tablename__ = "rezervacija"

    sifra_rezervacije = db.Column(db.Integer, primary_key=True)
    sifra_klijenta = db.Column(
        db.Integer, db.ForeignKey("klijent.sifra_klijenta"), nullable=False
    )
    sifra_vozila = db.Column(
        db.Integer, db.ForeignKey("vozilo.sifra_vozila"), nullable=False
    )
    sifra_administratora = db.Column(
        db.Integer, db.ForeignKey("administrator.sifra_administratora"), nullable=True
    )
    sifra_statusa_rezervacije = db.Column(
        db.Integer,
        db.ForeignKey("status_rezervacije.sifra_statusa_rezervacije"),
        nullable=False,
    )
    datum_od = db.Column(db.Date, nullable=False)
    datum_do = db.Column(db.Date, nullable=False)

    klijent = db.relationship("Klijent", back_populates="rezervacije")
    vozilo = db.relationship("Vozilo", back_populates="rezervacije")
    administrator = db.relationship("Administrator", back_populates="rezervacije")
    status = db.relationship("StatusRezervacije", back_populates="rezervacije")
    iznajmljivanja = db.relationship("Iznajmljivanje", back_populates="rezervacija")
    uplate = db.relationship("Uplata", back_populates="rezervacija")

    @property
    def broj_dana(self):
        return (self.datum_do - self.datum_od).days + 1

    @property
    def ukupna_cena(self):
        return self.broj_dana * self.vozilo.cena_po_danu


class Iznajmljivanje(db.Model):
    __tablename__ = "iznajmljivanje"

    sifra_iznajmljivanja = db.Column(db.Integer, primary_key=True)
    sifra_rezervacije = db.Column(
        db.Integer, db.ForeignKey("rezervacija.sifra_rezervacije"), nullable=False
    )
    datum_izdavanja = db.Column(db.DateTime, nullable=False)
    datum_vracanja = db.Column(db.DateTime, nullable=True)

    rezervacija = db.relationship("Rezervacija", back_populates="iznajmljivanja")


class Uplata(db.Model):
    __tablename__ = "uplata"

    sifra_uplate = db.Column(db.Integer, primary_key=True)
    sifra_rezervacije = db.Column(
        db.Integer, db.ForeignKey("rezervacija.sifra_rezervacije"), nullable=False
    )
    tip_uplate = db.Column(db.String(50), nullable=False)
    nacin_placanja = db.Column(db.String(50), nullable=False)
    datum_uplate = db.Column(db.DateTime, nullable=False, default=datetime.now)

    rezervacija = db.relationship("Rezervacija", back_populates="uplate")