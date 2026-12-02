"""Functii simple pentru verificarea datelor unui colet, a dubei si citirea CSV."""
import csv
import math


def ora_in_minute(text):
    """Transforma o ora din format 'HH:MM' in numar de minute (ex: '08:30' -> 510)."""
    if not isinstance(text, str):
        raise ValueError("Ora lipsește; folosește HH:MM.")
    parti = text.strip().split(":")
    if len(parti) != 2 or not all(p.isdigit() for p in parti):
        raise ValueError("Ora trebuie scrisă HH:MM (ex: 08:30).")
    ore, minute = map(int, parti)
    if not (0 <= ore <= 23 and 0 <= minute <= 59):
        raise ValueError("Ora trebuie să fie între 00:00 și 23:59.")
    return ore * 60 + minute


def format_ora(minute):
    """Transforma minutele inapoi in text 'HH:MM' (ex: 510 -> '08:30')."""
    minute = math.ceil(minute)
    zile, minute = divmod(minute, 1440)
    return f"{minute // 60:02d}:{minute % 60:02d}" + (f" (+{zile} zi)" if zile else "")


def numar_pozitiv(text, nume, permite_zero=False):
    """Verifica daca un text este un numar valid pozitiv (sau >= 0)."""
    valoare = float(str(text).strip().replace(",", "."))
    if not math.isfinite(valoare) or (valoare < 0 if permite_zero else valoare <= 0):
        cerinta = "un număr >= 0" if permite_zero else "un număr pozitiv"
        raise ValueError(f"{nume} trebuie să fie {cerinta}.")
    return valoare


def date_colet(greutate, volum, inceput, sfarsit):
    """Valideaza datele unui colet si returneaza [kg, m3, ora_start, ora_sfarsit]."""
    kg = numar_pozitiv(greutate, "Greutatea")
    m3 = numar_pozitiv(volum, "Volumul")
    start = ora_in_minute(inceput)
    stop = ora_in_minute(sfarsit)
    if start > stop:
        raise ValueError("Începutul intervalului trebuie să fie înainte de sfârșit.")
    return [kg, m3, start, stop]


def date_curier(plecare, sfarsit_tura, max_kg, max_m3, viteza, timp_oprire, consum, pret):
    """Valideaza setarile curierului si ale dubei si returneaza un dictionar simplu."""
    t_plecare = ora_in_minute(plecare)
    t_sfarsit = ora_in_minute(sfarsit_tura)
    if t_sfarsit <= t_plecare:
        raise ValueError("Ora de final de tură trebuie să fie după ora de plecare.")

    return {
        "plecare": t_plecare,
        "sfarsit_tura": t_sfarsit,
        "max_kg": numar_pozitiv(max_kg, "Greutatea maximă (kg)"),
        "max_m3": numar_pozitiv(max_m3, "Volumul maxim (m³)"),
        "viteza_kmh": numar_pozitiv(viteza, "Viteza medie (km/h)"),
        "timp_oprire": numar_pozitiv(timp_oprire, "Timpul per livrare (min)", permite_zero=True),
        "consum": numar_pozitiv(consum, "Consumul (L/100km)"),
        "pret_carburant": numar_pozitiv(pret, "Prețul carburantului (RON/L)"),
    }


def citeste_csv(cale, cauta_adresa):
    """Citeste coletele dintr-un fisier CSV."""
    colete = []
    with open(cale, encoding="utf-8-sig", newline="") as fisier:
        mostra = fisier.read(4096)
        fisier.seek(0)
        separator = ";" if mostra.splitlines() and ";" in mostra.splitlines()[0] else ","
        reader = csv.DictReader(fisier, delimiter=separator)

        obligatorii = {"adresa", "greutate_kg", "volum_m3", "ora_start", "ora_sfarsit"}
        if not obligatorii.issubset(reader.fieldnames or []):
            raise ValueError("Coloane obligatorii: " + ", ".join(sorted(obligatorii)))

        for linie, rand in enumerate(reader, 2):
            try:
                date = date_colet(rand["greutate_kg"], rand["volum_m3"], rand["ora_start"], rand["ora_sfarsit"])
                adresa = (rand["adresa"] or "").strip()
                if not adresa:
                    raise ValueError("Adresa lipsește.")

                lat, lon = rand.get("latitudine"), rand.get("longitudine")
                if lat and lon:
                    lat, lon = float(lat), float(lon)
                    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                        raise ValueError("Coordonate invalide.")
                    punct = [lat, lon, adresa]
                else:
                    punct = cauta_adresa(adresa)
                    if not punct:
                        raise ValueError(f"Adresa nu a fost găsită: {adresa}")

                colete.append(list(punct[:3]) + date)
            except (ValueError, TypeError) as eroare:
                raise ValueError(f"Rândul {linie}: {eroare}") from eroare

    if not colete:
        raise ValueError("Fișierul nu conține colete.")
    return colete
