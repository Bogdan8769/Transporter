"""Algoritmul TSP (Travelling Salesperson Problem) pentru un singur curier.

Cum functioneaza algoritmul nostru TSP, in 3 pasi simpli:
  1. Verifica daca toate coletele incap in duba (greutate si volum).
  2. Construieste un traseu initial bun (Cheapest Insertion):
     ia coletele pe rand si il pune pe fiecare in pozitia care adauga cei mai putini km,
     respectand intervalele orare ale clientilor.
  3. Imbunatateste traseul (optimizare 2-Opt):
     incearca sa inverseze portiuni din traseu pentru a elimina ocolurile si intersectiile,
     pastrand respectarea orelor de livrare.
"""
from distante import calculeaza_distanta_km


def lungime_traseu(traseu, distanta=calculeaza_distanta_km):
    """Aduna distantele dintre toate punctele consecutive din traseu."""
    total_km = 0.0
    for i in range(len(traseu) - 1):
        total_km += distanta(traseu[i], traseu[i + 1])
    return total_km


def verifica_program(traseu, setari, distanta=calculeaza_distanta_km):
    """Simuleaza traseul curierului si verifica daca ajunge la timp la fiecare colet.

    Returneaza:
      - (lista_ore, ora_sosire_depozit) daca traseul este valid
      - (None, None) daca intarzie la cel putin un colet
    """
    ora_curenta = float(setari["plecare"])
    viteza = float(setari["viteza_kmh"])
    timp_oprire = float(setari["timp_oprire"])
    program = []

    # Parcurgem fiecare colet (fara depozitul de start si de final)
    for i in range(1, len(traseu) - 1):
        punct_anterior = traseu[i - 1]
        colet = traseu[i]

        # Calculam in cate minute ajungem de la oprirea anterioara la acest colet
        km = distanta(punct_anterior, colet)
        minute_drum = (km / viteza) * 60.0
        ora_sosire = ora_curenta + minute_drum

        ora_minima = float(colet[5])
        ora_maxima = float(colet[6])

        # Daca ajungem prea devreme, curierul asteapta pana la ora de inceput
        ora_livrare = max(ora_sosire, ora_minima)

        # Daca ajungem dupa ora limita, acest traseu nu este valid
        if ora_livrare > ora_maxima:
            return None, None

        asteptare = ora_livrare - ora_sosire
        program.append((ora_livrare, asteptare))

        # Adaugam timpul petrecut la client pentru predarea coletului
        ora_curenta = ora_livrare + timp_oprire

    # Calculam si drumul de intoarcere in depozit
    km_retur = distanta(traseu[-2], traseu[-1])
    ora_sosire_depozit = ora_curenta + (km_retur / viteza) * 60.0

    return program, ora_sosire_depozit


def rezolva_tsp(depozit, colete, setari, functie_distanta=calculeaza_distanta_km):
    """Functia principala TSP pentru un singur curier."""

    # --- PASUL 1: Verificam capacitatea dubei (greutate si volum) ---
    total_kg = sum(colet[3] for colet in colete)
    total_m3 = sum(colet[4] for colet in colete)

    if total_kg > setari["max_kg"]:
        raise ValueError(
            f"Coletele au {total_kg:.1f} kg, dar duba suportă maxim {setari['max_kg']:g} kg."
        )
    if total_m3 > setari["max_m3"]:
        raise ValueError(
            f"Coletele ocupă {total_m3:.2f} m³, dar duba are maxim {setari['max_m3']:g} m³."
        )

    # Memorie locala ca sa nu calculam de mai multe ori aceeasi distanta
    distante_memorate = {}

    def distanta(a, b):
        cheie = (a[0], a[1], b[0], b[1])
        if cheie not in distante_memorate:
            if a[0] == b[0] and a[1] == b[1]:
                distante_memorate[cheie] = 0.0
            else:
                distante_memorate[cheie] = functie_distanta(a, b)
        return distante_memorate[cheie]

    # Calculam cati km ar face curierul fara optimizare (in ordinea introdusa)
    traseu_neoptimizat = [depozit] + list(colete) + [depozit]
    km_neoptimizat = lungime_traseu(traseu_neoptimizat, distanta)

    # --- PASUL 2: Construim traseul initial (Cheapest Insertion) ---
    # Plecam din depozit si ne intoarcem in depozit
    traseu = [depozit, depozit]

    # Sortam coletele dupa ora limita (livram mai intai ce e mai urgent)
    colete_sortate = sorted(colete, key=lambda c: c[6])

    for colet in colete_sortate:
        cel_mai_bun_traseu = None
        km_minim = float("inf")

        # Incercam sa inseram coletul pe fiecare pozitie posibila din traseu
        for pozitie in range(1, len(traseu)):
            candidat = traseu[:pozitie] + [colet] + traseu[pozitie:]

            # Pastram doar variantele care respecta orele de livrare
            program_test, _ = verifica_program(candidat, setari, distanta)
            if program_test is None:
                continue

            km_candidat = lungime_traseu(candidat, distanta)
            if km_candidat < km_minim:
                km_minim = km_candidat
                cel_mai_bun_traseu = candidat

        if cel_mai_bun_traseu is None:
            raise ValueError(
                f"Nu se poate livra la timp coletul «{colet[2]}». "
                "Modifică ora de plecare sau intervalele orare."
            )

        traseu = cel_mai_bun_traseu

    # --- PASUL 3: Imbunatatire locala TSP (2-Opt) ---
    # Incercam sa inversam bucati din traseu pentru a scurta drumul
    am_imbunatatit = True
    while am_imbunatatit:
        am_imbunatatit = False
        km_curent = lungime_traseu(traseu, distanta)

        for i in range(1, len(traseu) - 2):
            for j in range(i + 1, len(traseu) - 1):
                # Inversam segmentul dintre pozitia i si pozitia j
                candidat = traseu[:i] + traseu[i:j + 1][::-1] + traseu[j + 1:]
                km_nou = lungime_traseu(candidat, distanta)

                # Daca traseul nou e mai scurt SI respecta orele, il pastram
                if km_nou + 0.001 < km_curent:
                    program_test, _ = verifica_program(candidat, setari, distanta)
                    if program_test is not None:
                        traseu = candidat
                        km_curent = km_nou
                        am_imbunatatit = True
                        break
            if am_imbunatatit:
                break

    # --- Rezultatul final si statisticile pentru curier ---
    program_final, ora_sosire = verifica_program(traseu, setari, distanta)
    km_optim = lungime_traseu(traseu, distanta)
    economie_km = max(0.0, km_neoptimizat - km_optim)
    litri = (km_optim * setari["consum"]) / 100.0
    cost_ron = litri * setari["pret_carburant"]
    timp_total_min = ora_sosire - setari["plecare"]
    depasire_tura = max(0.0, ora_sosire - setari["sfarsit_tura"])

    return {
        "traseu": traseu,
        "program": program_final,
        "km_optim": km_optim,
        "km_neoptimizat": km_neoptimizat,
        "economie_km": economie_km,
        "plecare": setari["plecare"],
        "sosire": ora_sosire,
        "timp_total": timp_total_min,
        "depasire_tura": depasire_tura,
        "litri": litri,
        "cost_ron": cost_ron,
    }
