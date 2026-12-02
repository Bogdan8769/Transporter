"""Interfata grafica Transporter AI — un singur curier, optimizare TSP.

Fisiere folosite:
  stil.py      - culori si harti
  pini.py      - pin-uri pe harta si logo
  colete.py    - validare date colet, setari curier si import CSV
  distante.py  - cautare adrese si distante rutiere
  optimizer.py - algoritmul TSP (Cheapest Insertion + 2-Opt)
"""
import threading
import time
import tkinter.font as tkfont
from tkinter import filedialog, messagebox

import customtkinter as ctk
import tkintermapview
from PIL import ImageTk

from colete import date_colet, date_curier, citeste_csv, format_ora
from distante import gaseste_coordonate_adresa, obtine_drum_pe_strazi
from optimizer import rezolva_tsp
from pini import construieste_pin, construieste_logo, nume_scurt, fmt_timp
from stil import (BG, PANEL, CAMP, CARD, CARD2, LINE, TEXT, MUTED, FAINT, INK,
                  CIAN, CIAN_H, INDIGO, INDIGO_H, AMBRA, OPRIRE, VERDE, ROSU,
                  TILE_NOAPTE, TILE_STRAZI, TILE_SATELIT, TXT_CALC, TXT_RECALC)

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


class FereastraCurier(ctk.CTk):

    # ════════════════════ 1. PORNIRE ════════════════════
    def __init__(self):
        super().__init__()
        self.title("Transporter AI · Traseu Curier (TSP)")
        self.geometry("1440x860")
        self.minsize(1180, 720)
        self.configure(fg_color=BG)
        self._alege_fonturi()

        # Datele curierului
        self.depozit = None     # [lat, lon, nume]
        self.colete = []        # lista de [lat, lon, nume, kg, m3, ora_start, ora_sfarsit]
        self.rezultat = None    # rezultatul TSP sau None
        self.setari = date_curier("08:00", "17:00", "1200", "10", "35", "4", "9.5", "7.5")

        # Elemente desenate pe harta / lista
        self.markere = []
        self.linii = []
        self.carduri = {}
        self._poze = {}
        self._selectat = None
        self._ocupat = False
        self._t_marker = 0.0

        self._construieste_sidebar()
        self._construieste_harta()

        self.actualizeaza_pasi()
        self.actualizeaza_duba()
        self.reseteaza_kpi()
        self.randeaza_opriri()
        self.seteaza_status("Setează depozitul: scrie o adresă sau dă click pe hartă.", "info")

    def _alege_fonturi(self):
        disponibile = set(tkfont.families(self))
        self.familie = next((f for f in ("Segoe UI Variable Text", "Segoe UI", "Inter",
                                         "Helvetica Neue", "Arial") if f in disponibile), "Helvetica")

    def f(self, size, bold=False):
        return ctk.CTkFont(family=self.familie, size=size, weight="bold" if bold else "normal")

    def _stil_camp(self, height=38):
        return dict(height=height, corner_radius=10, fg_color=CAMP, border_color=LINE, border_width=1,
                    text_color=TEXT, placeholder_text_color=FAINT, font=self.f(13))

    def _card(self, parent, titlu, subtitlu=None):
        c = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=14, border_width=1, border_color=LINE)
        c.pack(fill="x", padx=(0, 6), pady=(0, 12))
        ctk.CTkLabel(c, text=titlu, font=self.f(14, True), text_color=TEXT, anchor="w").pack(
            anchor="w", padx=16, pady=(14, 2 if subtitlu else 10))
        if subtitlu:
            ctk.CTkLabel(c, text=subtitlu, font=self.f(11), text_color=MUTED, anchor="w",
                         justify="left", wraplength=340).pack(anchor="w", padx=16, pady=(0, 10))
        return c

    def seteaza_status(self, text, tip="info"):
        culori = {"info": CIAN, "ok": VERDE, "warn": AMBRA, "work": AMBRA, "err": ROSU}
        self.punct_status.configure(text_color=culori.get(tip, CIAN))
        self.lbl_status.configure(text=text)

    # ════════════════════ 2. PANOUL DIN STANGA ════════════════════
    def _construieste_sidebar(self):
        sb = ctk.CTkFrame(self, width=445, corner_radius=0, fg_color=PANEL)
        sb.pack(side="left", fill="y")
        sb.pack_propagate(False)
        ctk.CTkFrame(self, width=1, corner_radius=0, fg_color=LINE).pack(side="left", fill="y")

        # Antet
        antet = ctk.CTkFrame(sb, fg_color="transparent")
        antet.pack(fill="x", padx=22, pady=(20, 0))
        logo = construieste_logo()
        self._logo = ctk.CTkImage(light_image=logo, dark_image=logo, size=(44, 44))
        ctk.CTkLabel(antet, image=self._logo, text="").pack(side="left")
        bloc = ctk.CTkFrame(antet, fg_color="transparent")
        bloc.pack(side="left", padx=14)
        ctk.CTkLabel(bloc, text="Transporter AI", font=self.f(21, True), text_color=TEXT).pack(anchor="w")
        ctk.CTkLabel(bloc, text="Planificator traseu TSP pentru curier", font=self.f(12), text_color=MUTED).pack(anchor="w")

        # Cei 3 pasi
        pasi = ctk.CTkFrame(sb, fg_color="transparent")
        pasi.pack(fill="x", padx=22, pady=(16, 0))
        self.chip_pasi = []
        for i, nume in enumerate(("Depozit", "Colete", "Traseu")):
            pasi.grid_columnconfigure(i, weight=1, uniform="p")
            ch = ctk.CTkFrame(pasi, corner_radius=10, fg_color=CARD, border_width=1, border_color=LINE)
            ch.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 6, 0))
            badge = ctk.CTkLabel(ch, text=str(i + 1), width=22, height=22, corner_radius=11,
                                 fg_color=CARD2, text_color=MUTED, font=self.f(11, True))
            badge.pack(side="left", padx=(8, 6), pady=7)
            txt = ctk.CTkLabel(ch, text=nume, font=self.f(12, True), text_color=MUTED)
            txt.pack(side="left", padx=(0, 8))
            self.chip_pasi.append((ch, badge, txt))

        # Casuta de status
        st = ctk.CTkFrame(sb, corner_radius=10, fg_color=CARD, border_width=1, border_color=LINE)
        st.pack(fill="x", padx=22, pady=(10, 0))
        self.punct_status = ctk.CTkLabel(st, text="●", font=self.f(12), text_color=CIAN, width=14)
        self.punct_status.pack(side="left", padx=(12, 6), pady=9)
        self.lbl_status = ctk.CTkLabel(st, text="", font=self.f(12), text_color=TEXT, anchor="w",
                                       justify="left", wraplength=345)
        self.lbl_status.pack(side="left", fill="x", expand=True, padx=(0, 12), pady=8)

        # Selector tab-uri
        self.tab_sel = ctk.CTkSegmentedButton(
            sb, values=["Colete", "Dubă & Tură", "Traseu"], command=self.schimba_tab, height=36, corner_radius=10,
            fg_color="#0A0F19", selected_color=CARD2, selected_hover_color=CARD2,
            unselected_color="#0A0F19", unselected_hover_color=CARD, text_color=TEXT, font=self.f(12, True))
        self.tab_sel.pack(fill="x", padx=22, pady=(12, 0))
        self.tab_sel.set("Colete")

        # Subsol: butonul mare de calcul
        subsol = ctk.CTkFrame(sb, fg_color="transparent")
        subsol.pack(side="bottom", fill="x", padx=22, pady=(8, 18))
        self.bara = ctk.CTkProgressBar(subsol, height=4, mode="indeterminate", progress_color=CIAN, fg_color=LINE)
        self.btn_calculeaza = ctk.CTkButton(
            subsol, text=TXT_CALC, height=48, corner_radius=12, fg_color=CIAN, hover_color=CIAN_H,
            text_color=INK, text_color_disabled="#3B6F78", font=self.f(15, True),
            command=self.calculeaza_traseu_actiune)
        self.btn_calculeaza.pack(fill="x")

        # Construim cele 3 tab-uri
        self._construieste_tab_colete(sb)
        self._construieste_tab_duba(sb)
        self._construieste_tab_traseu(sb)
        self.tab_colete.pack(fill="both", expand=True, padx=(16, 8), pady=(12, 0))

    # ---- Tab 1: Colete ----
    def _construieste_tab_colete(self, sb):
        self.tab_colete = ctk.CTkScrollableFrame(sb, fg_color="transparent", scrollbar_button_color=LINE,
                                                 scrollbar_button_hover_color=FAINT)
        t = self.tab_colete

        # Card incarcare duba (live)
        c_inc = self._card(t, "Încărcare dubă")
        corp = ctk.CTkFrame(c_inc, fg_color="transparent")
        corp.pack(fill="x", padx=16, pady=(0, 14))

        r1 = ctk.CTkFrame(corp, fg_color="transparent")
        r1.pack(fill="x")
        ctk.CTkLabel(r1, text="Greutate", font=self.f(11), text_color=MUTED).pack(side="left")
        self.lbl_kg = ctk.CTkLabel(r1, text="0 / 1200 kg (0%)", font=self.f(11, True), text_color=TEXT)
        self.lbl_kg.pack(side="right")
        self.bar_kg = ctk.CTkProgressBar(corp, height=7, corner_radius=4, fg_color=CAMP, progress_color=VERDE)
        self.bar_kg.pack(fill="x", pady=(4, 10))
        self.bar_kg.set(0)

        r2 = ctk.CTkFrame(corp, fg_color="transparent")
        r2.pack(fill="x")
        ctk.CTkLabel(r2, text="Volum", font=self.f(11), text_color=MUTED).pack(side="left")
        self.lbl_m3 = ctk.CTkLabel(r2, text="0 / 10 m³ (0%)", font=self.f(11, True), text_color=TEXT)
        self.lbl_m3.pack(side="right")
        self.bar_m3 = ctk.CTkProgressBar(corp, height=7, corner_radius=4, fg_color=CAMP, progress_color=VERDE)
        self.bar_m3.pack(fill="x", pady=(4, 0))
        self.bar_m3.set(0)

        # Card adaugare adresa
        c_adr = self._card(t, "Adaugă o oprire", "Scrie o adresă sau dă click pe hartă. Prima oprire e depozitul.")
        self.camp_adresa = ctk.CTkEntry(c_adr, placeholder_text="Ex: Firiza 96 sau Bd. Unirii 10", **self._stil_camp())
        self.camp_adresa.pack(fill="x", padx=16)
        self.camp_adresa.bind("<Return>", lambda e: self.adauga_adresa_actiune())
        self.btn_adauga = ctk.CTkButton(c_adr, text="Adaugă pe hartă", height=38, corner_radius=10, fg_color=INDIGO,
                                        hover_color=INDIGO_H, font=self.f(13, True), command=self.adauga_adresa_actiune)
        self.btn_adauga.pack(fill="x", padx=16, pady=(10, 14))

        # Card detalii colet
        c_det = self._card(t, "Detalii colet nou", "Se aplică următoarelor colete adăugate.")
        grila = ctk.CTkFrame(c_det, fg_color="transparent")
        grila.pack(fill="x", padx=16, pady=(0, 14))
        grila.grid_columnconfigure((0, 1), weight=1, uniform="c")
        self.campuri_colet = []
        for i, (eticheta, val) in enumerate([
            ("Greutate (kg)", "5"), ("Volum (m³)", "0.05"),
            ("Livrare de la (HH:MM)", "08:00"), ("Livrare până la (HH:MM)", "17:00"),
        ]):
            rand, col = divmod(i, 2)
            cel = ctk.CTkFrame(grila, fg_color="transparent")
            cel.grid(row=rand, column=col, sticky="ew", padx=(0, 6) if col == 0 else (6, 0),
                     pady=(0, 10) if rand == 0 else 0)
            ctk.CTkLabel(cel, text=eticheta, font=self.f(11), text_color=MUTED).pack(anchor="w", pady=(0, 4))
            camp = ctk.CTkEntry(cel, **self._stil_camp(36))
            camp.insert(0, val)
            camp.pack(fill="x")
            self.campuri_colet.append(camp)

        # Import CSV + butoane rapide
        c_imp = self._card(t, "Import colete")
        ctk.CTkButton(c_imp, text="Importă colete din CSV", height=38, corner_radius=10, fg_color=CARD2,
                      hover_color=LINE, border_width=1, border_color=LINE, text_color=TEXT, font=self.f(13, True),
                      command=self.importa_csv).pack(fill="x", padx=16, pady=(0, 14))

        rand = ctk.CTkFrame(t, fg_color="transparent")
        rand.pack(fill="x", padx=(0, 6), pady=(0, 12))
        rand.grid_columnconfigure((0, 1, 2), weight=1, uniform="a")
        for i, (txt, fg, hov, tc, cmd) in enumerate([
            ("Demo (8 colete)", INDIGO, INDIGO_H, "#FFFFFF", self.incarca_demo),
            ("↩ Anulează", CARD2, LINE, TEXT, self.sterge_ultimul),
            ("Resetează", "#3A1A24", "#4D202D", ROSU, self.reseteaza_tot),
        ]):
            ctk.CTkButton(rand, text=txt, height=38, corner_radius=10, fg_color=fg, hover_color=hov,
                          text_color=tc, font=self.f(12, True), command=cmd).grid(
                row=0, column=i, sticky="ew", padx=(0 if i == 0 else 4, 0))

    # ---- Tab 2: Duba & Tura ----
    def _construieste_tab_duba(self, sb):
        self.tab_duba = ctk.CTkScrollableFrame(sb, fg_color="transparent", scrollbar_button_color=LINE,
                                               scrollbar_button_hover_color=FAINT)
        c = self._card(self.tab_duba, "Program curier & setări dubă",
                       "Configurează programul de lucru, capacitatea dubei și consumul.")
        grila = ctk.CTkFrame(c, fg_color="transparent")
        grila.pack(fill="x", padx=16, pady=(0, 14))
        grila.grid_columnconfigure((0, 1), weight=1, uniform="d")

        self.campuri_duba = {}
        campuri = [
            ("plecare", "Plecare depozit (HH:MM)", "08:00"),
            ("sfarsit_tura", "Final tură (HH:MM)", "17:00"),
            ("max_kg", "Greutate max dubă (kg)", "1200"),
            ("max_m3", "Volum max dubă (m³)", "10"),
            ("viteza", "Viteză medie (km/h)", "35"),
            ("timp_oprire", "Timp / livrare (min)", "4"),
            ("consum", "Consum (L/100km)", "9.5"),
            ("pret", "Carburant (RON/L)", "7.5"),
        ]
        for i, (cheie, eticheta, val) in enumerate(campuri):
            rand, col = divmod(i, 2)
            cel = ctk.CTkFrame(grila, fg_color="transparent")
            cel.grid(row=rand, column=col, sticky="ew", padx=(0, 6) if col == 0 else (6, 0), pady=(0, 10))
            ctk.CTkLabel(cel, text=eticheta, font=self.f(11), text_color=MUTED).pack(anchor="w", pady=(0, 4))
            camp = ctk.CTkEntry(cel, **self._stil_camp(36))
            camp.insert(0, val)
            camp.pack(fill="x")
            self.campuri_duba[cheie] = camp

        ctk.CTkButton(c, text="Salvează setările dubei", height=38, corner_radius=10, fg_color=CARD2,
                      hover_color=LINE, border_width=1, border_color=LINE, text_color=TEXT, font=self.f(13, True),
                      command=self.salveaza_setari_duba).pack(fill="x", padx=16, pady=(2, 14))

    # ---- Tab 3: Traseu ----
    def _construieste_tab_traseu(self, sb):
        self.tab_traseu = ctk.CTkScrollableFrame(sb, fg_color="transparent", scrollbar_button_color=LINE,
                                                 scrollbar_button_hover_color=FAINT)
        t = self.tab_traseu

        # Cei 4 indicatori
        grila = ctk.CTkFrame(t, fg_color="transparent")
        grila.pack(fill="x", padx=(6, 6))
        grila.grid_columnconfigure((0, 1), weight=1, uniform="k")
        self.kpi = {}
        for i, (cheie, eticheta) in enumerate([
            ("dist", "Distanță TSP"), ("eco", "Economisit"),
            ("timp", "Durată & Sosire"), ("cost", "Combustibil"),
        ]):
            tile = ctk.CTkFrame(grila, corner_radius=12, fg_color=CARD, border_width=1, border_color=LINE)
            tile.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0, 5) if i % 2 == 0 else (5, 0), pady=(0, 10))
            ctk.CTkLabel(tile, text=eticheta, font=self.f(11), text_color=MUTED).pack(anchor="w", padx=14, pady=(10, 0))
            valoare = ctk.CTkLabel(tile, text="—", font=self.f(19, True), text_color=TEXT)
            valoare.pack(anchor="w", padx=14, pady=(2, 10))
            self.kpi[cheie] = valoare

        self.lbl_info_duba = ctk.CTkLabel(t, text="", font=self.f(11), text_color=MUTED, anchor="w")
        self.lbl_info_duba.pack(fill="x", padx=(8, 6), pady=(0, 4))

        self.lbl_avertisment = ctk.CTkLabel(t, text="", font=self.f(12, True), text_color=AMBRA, anchor="w",
                                            justify="left", wraplength=380)
        self.lbl_avertisment.pack(fill="x", padx=(8, 6), pady=(0, 6))

        # Antet lista + export
        cap = ctk.CTkFrame(t, fg_color="transparent")
        cap.pack(fill="x", padx=(6, 6), pady=(4, 8))
        ctk.CTkLabel(cap, text="Foaie de parcurs", font=self.f(14, True), text_color=TEXT).pack(side="left")
        self.lbl_nr_opriri = ctk.CTkLabel(cap, text="0 opriri", font=self.f(11, True), text_color=MUTED,
                                          fg_color=CARD2, corner_radius=8, width=68, height=22)
        self.lbl_nr_opriri.pack(side="left", padx=10)
        ctk.CTkButton(cap, text="Salvează TXT", width=104, height=30, corner_radius=8, fg_color=CARD2,
                      hover_color=LINE, text_color=TEXT, font=self.f(12, True),
                      command=self.salveaza_txt).pack(side="right")

        self.lista = ctk.CTkFrame(t, fg_color="transparent")
        self.lista.pack(fill="x", padx=(4, 2))

    def schimba_tab(self, valoare):
        self.tab_sel.set(valoare)
        for tab in (self.tab_colete, self.tab_duba, self.tab_traseu):
            tab.pack_forget()
        if valoare == "Traseu":
            self.tab_traseu.pack(fill="both", expand=True, padx=(16, 8), pady=(12, 0))
        elif valoare == "Dubă & Tură":
            self.tab_duba.pack(fill="both", expand=True, padx=(16, 8), pady=(12, 0))
        else:
            self.tab_colete.pack(fill="both", expand=True, padx=(16, 8), pady=(12, 0))

    # ════════════════════ 3. HARTA ════════════════════
    def _construieste_harta(self):
        dr = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        dr.pack(side="right", fill="both", expand=True)

        bara = ctk.CTkFrame(dr, fg_color="transparent")
        bara.pack(fill="x", padx=18, pady=(16, 12))
        for text, culoare in (("Depozit", INDIGO), ("Colet", AMBRA), ("Oprire TSP", OPRIRE)):
            ctk.CTkLabel(bara, text="●", text_color=culoare, font=self.f(14)).pack(side="left")
            ctk.CTkLabel(bara, text=text, font=self.f(12), text_color=MUTED).pack(side="left", padx=(4, 18))

        self.comutator_harta = ctk.CTkSegmentedButton(
            bara, values=["Noapte", "Străzi", "Satelit"], command=self.schimba_harta, height=34, corner_radius=10,
            fg_color=CARD, selected_color=CARD2, selected_hover_color=CARD2, unselected_color=CARD,
            unselected_hover_color=CARD2, text_color=TEXT, font=self.f(12, True))
        self.comutator_harta.pack(side="right")
        self.comutator_harta.set("Noapte")

        self.sw_etichete = ctk.CTkSwitch(bara, text="Etichete pe hartă", command=self.redesenare_markere,
                                         progress_color=CIAN, fg_color=LINE, button_color=TEXT,
                                         button_hover_color="#FFFFFF", text_color=MUTED, font=self.f(12))
        self.sw_etichete.select()
        self.sw_etichete.pack(side="right", padx=(0, 20))

        try:
            self.harta = tkintermapview.TkinterMapView(dr, corner_radius=14, bg_color=BG)
        except TypeError:
            self.harta = tkintermapview.TkinterMapView(dr, corner_radius=14)
        self.harta.pack(fill="both", expand=True, padx=(0, 18), pady=(0, 18))
        try:
            self.harta.canvas.configure(bg="#0B101B")
        except Exception:
            pass
        self.harta.set_tile_server(TILE_NOAPTE, max_zoom=19)
        self.harta.set_position(47.6567, 23.5850)  # Baia Mare
        self.harta.set_zoom(14)
        self.harta.add_left_click_map_command(self.click_harta_actiune)

    def schimba_harta(self, valoare):
        if valoare == "Noapte":
            self.harta.set_tile_server(TILE_NOAPTE, max_zoom=19)
        elif valoare == "Străzi":
            self.harta.set_tile_server(TILE_STRAZI, max_zoom=22)
        else:
            self.harta.set_tile_server(TILE_SATELIT, max_zoom=22)

    def click_harta_actiune(self, coords):
        if time.time() - self._t_marker < 0.5 or self._ocupat:
            return
        lat, lon = coords[0], coords[1]
        nume = "Sediu Central" if self.depozit is None else f"Locație ({lat:.4f}, {lon:.4f})"
        self.adauga_punct_harta(lat, lon, nume)

    def deseneaza_ruta(self, puncte):
        self.sterge_ruta()
        self.linii.append(self.harta.set_path(puncte, color="#050A12", width=9))
        self.linii.append(self.harta.set_path(puncte, color=CIAN, width=5))

    def sterge_ruta(self):
        for linie in self.linii:
            try:
                linie.delete()
            except Exception:
                pass
        self.linii.clear()

    def incadreaza_puncte(self, puncte):
        if not puncte:
            return
        lats = [p[0] for p in puncte]
        lons = [p[1] for p in puncte]
        if len(puncte) == 1 or (max(lats) - min(lats) < 1e-5 and max(lons) - min(lons) < 1e-5):
            self.harta.set_position(lats[0], lons[0])
            self.harta.set_zoom(16)
            return
        ml = (max(lats) - min(lats)) * 0.15 + 0.0008
        mo = (max(lons) - min(lons)) * 0.15 + 0.0008
        try:
            self.harta.fit_bounding_box((max(lats) + ml, min(lons) - mo), (min(lats) - ml, max(lons) + mo))
        except Exception:
            self.harta.set_position(sum(lats) / len(lats), sum(lons) / len(lons))
            self.harta.set_zoom(13)

    # ════════════════════ 4. PIN-URI & LISTA ════════════════════
    def _pune_pin(self, punct, simbol, culoare, culoare_text, eticheta, cheie):
        cheie_img = (culoare, simbol, eticheta if self.sw_etichete.get() else None, culoare_text)
        if cheie_img not in self._poze:
            self._poze[cheie_img] = ImageTk.PhotoImage(construieste_pin(*cheie_img))
        comanda = lambda _m, k=cheie: self.la_click_pin(k)
        try:
            m = self.harta.set_marker(punct[0], punct[1], icon=self._poze[cheie_img], icon_anchor="s", command=comanda)
        except TypeError:
            m = self.harta.set_marker(punct[0], punct[1], icon=self._poze[cheie_img], command=comanda)
        self.markere.append(m)

    def redesenare_markere(self):
        for m in self.markere:
            m.delete()
        self.markere.clear()
        if not self.depozit:
            return
        if self.rezultat:
            traseu = self.rezultat["traseu"]
            self._pune_pin(self.depozit, "home", INDIGO, "#FFFFFF", "Start / sosire", "dep")
            for pas in range(1, len(traseu) - 1):
                oprire = traseu[pas]
                self._pune_pin(oprire, str(pas), OPRIRE, "#FFFFFF", nume_scurt(oprire[2], 26), pas)
        else:
            self._pune_pin(self.depozit, "home", INDIGO, "#FFFFFF", nume_scurt(self.depozit[2], 26), "dep")
            for i, colet in enumerate(self.colete, start=1):
                self._pune_pin(colet, str(i), AMBRA, "#1B1200", nume_scurt(colet[2], 26), i)

    def la_click_pin(self, cheie):
        self._t_marker = time.time()
        self.schimba_tab("Traseu")
        self.selecteaza_oprire(cheie)

    def la_click_card(self, cheie):
        self.selecteaza_oprire(cheie)
        if cheie in ("dep", "sosire"):
            punct = self.depozit
        elif self.rezultat:
            punct = self.rezultat["traseu"][cheie]
        else:
            punct = self.colete[cheie - 1] if 1 <= cheie <= len(self.colete) else None
        if punct:
            self.harta.set_position(punct[0], punct[1])
            self.harta.set_zoom(max(self.harta.zoom, 16))

    def _leaga_click(self, widget, comanda):
        try:
            widget.bind("<Button-1>", comanda)
        except Exception:
            pass
        for copil in widget.winfo_children():
            if not isinstance(copil, ctk.CTkButton):
                self._leaga_click(copil, comanda)

    def _card_oprire(self, cheie, culoare_badge, text_badge, culoare_text, titlu, subtitlu,
                     dreapta=None, sub_dreapta=None, sterge_idx=None):
        card = ctk.CTkFrame(self.lista, corner_radius=12, fg_color=CARD, border_width=1, border_color=LINE)
        card.pack(fill="x", padx=(2, 2), pady=(0, 8))
        card.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(card, text=text_badge, width=34, height=34, corner_radius=17, fg_color=culoare_badge,
                     text_color=culoare_text, font=self.f(14, True)).grid(
            row=0, column=0, rowspan=2, padx=(12, 10), pady=12)
        ctk.CTkLabel(card, text=titlu, font=self.f(13, True), text_color=TEXT, anchor="w", justify="left",
                     wraplength=200).grid(row=0, column=1, sticky="w", pady=(11, 0))
        ctk.CTkLabel(card, text=subtitlu, font=self.f(11), text_color=MUTED, anchor="w").grid(
            row=1, column=1, sticky="w", pady=(0, 11))
        if dreapta:
            ctk.CTkLabel(card, text=dreapta, font=self.f(14, True), text_color=CIAN).grid(
                row=0, column=2, sticky="e", padx=(6, 12), pady=(11, 0))
            if sub_dreapta:
                ctk.CTkLabel(card, text=sub_dreapta, font=self.f(10), text_color=MUTED).grid(
                    row=1, column=2, sticky="e", padx=(6, 12), pady=(0, 11))
        elif sterge_idx is not None:
            ctk.CTkButton(card, text="✕", width=28, height=28, corner_radius=8, fg_color="transparent",
                          hover_color="#3A1A24", text_color=MUTED, font=self.f(12, True),
                          command=lambda idx=sterge_idx: self.sterge_colet(idx)).grid(
                row=0, column=2, rowspan=2, padx=(4, 10))
        self._leaga_click(card, lambda e, k=cheie: self.la_click_card(k))
        self.carduri[cheie] = card

    def randeaza_opriri(self):
        for w in self.lista.winfo_children():
            w.destroy()
        self.carduri.clear()
        self._selectat = None

        if not self.depozit and not self.colete:
            gol = ctk.CTkFrame(self.lista, fg_color="transparent")
            gol.pack(fill="x", pady=40)
            ctk.CTkLabel(gol, text="Nicio oprire încă", font=self.f(15, True), text_color=TEXT).pack()
            ctk.CTkLabel(gol, text="Adaugă prima adresă, încarcă Demo sau dă click pe hartă.\nPrima oprire devine depozitul.",
                         font=self.f(12), text_color=MUTED, justify="center").pack(pady=(6, 0))
            self.lbl_nr_opriri.configure(text="0 opriri")
            return

        if self.rezultat:
            traseu, program = self.rezultat["traseu"], self.rezultat["program"]
            self._card_oprire("dep", INDIGO, "⌂", "#FFFFFF", nume_scurt(self.depozit[2], 55),
                              "Punct de plecare", format_ora(self.rezultat["plecare"]), "plecare")
            for pas in range(1, len(traseu) - 1):
                op = traseu[pas]
                ora, asteptare = program[pas - 1]
                det = f"{op[3]:g} kg · {op[4]:g} m³ · {format_ora(op[5])}–{format_ora(op[6])}"
                sub = f"așteptare {asteptare:.0f} min" if asteptare >= 1 else "la timp"
                self._card_oprire(pas, OPRIRE, str(pas), "#FFFFFF", nume_scurt(op[2], 55), det, format_ora(ora), sub)
            self._card_oprire("sosire", INDIGO, "⌂", "#FFFFFF", nume_scurt(self.depozit[2], 55),
                              "Întoarcere în depozit", format_ora(self.rezultat["sosire"]), "sosire")
            self.lbl_nr_opriri.configure(text=f"{len(traseu) - 2} opriri")
        else:
            if self.depozit:
                self._card_oprire("dep", INDIGO, "⌂", "#FFFFFF", nume_scurt(self.depozit[2], 55), "Punct de plecare")
            for i, c in enumerate(self.colete, start=1):
                det = f"{c[3]:g} kg · {c[4]:g} m³ · {format_ora(c[5])}–{format_ora(c[6])}"
                self._card_oprire(i, AMBRA, str(i), "#1B1200", nume_scurt(c[2], 55), det, sterge_idx=i - 1)
            self.lbl_nr_opriri.configure(text=f"{len(self.colete)} colete")

    def selecteaza_oprire(self, cheie):
        if self._selectat in self.carduri:
            self.carduri[self._selectat].configure(border_color=LINE, border_width=1, fg_color=CARD)
        self._selectat = cheie
        if cheie in self.carduri:
            self.carduri[cheie].configure(border_color=CIAN, border_width=2, fg_color=CARD2)

    # ════════════════════ 5. SETARI DUBA & STATISTICI ════════════════════
    def _citeste_setari(self, arata_eroare=False):
        try:
            c = self.campuri_duba
            self.setari = date_curier(
                c["plecare"].get(), c["sfarsit_tura"].get(),
                c["max_kg"].get(), c["max_m3"].get(),
                c["viteza"].get(), c["timp_oprire"].get(),
                c["consum"].get(), c["pret"].get(),
            )
            return True
        except ValueError as e:
            if arata_eroare:
                self.seteaza_status("Verifică setările din tab-ul Dubă & Tură.", "err")
                messagebox.showerror("Setări dubă", str(e))
            return False

    def salveaza_setari_duba(self):
        if self._citeste_setari(arata_eroare=True):
            self.actualizeaza_duba()
            self.seteaza_status("Setările dubei și ale turei au fost salvate.", "ok")

    def actualizeaza_duba(self):
        kg = sum(c[3] for c in self.colete)
        m3 = sum(c[4] for c in self.colete)
        max_kg = self.setari["max_kg"]
        max_m3 = self.setari["max_m3"]

        p_kg = kg / max_kg if max_kg > 0 else 0
        p_m3 = m3 / max_m3 if max_m3 > 0 else 0
        col_kg = ROSU if p_kg > 1 else (AMBRA if p_kg > 0.8 else VERDE)
        col_m3 = ROSU if p_m3 > 1 else (AMBRA if p_m3 > 0.8 else VERDE)

        self.bar_kg.set(min(1.0, p_kg))
        self.bar_kg.configure(progress_color=col_kg)
        self.lbl_kg.configure(text=f"{kg:g} / {max_kg:g} kg ({p_kg * 100:.0f}%)", text_color=col_kg if p_kg > 1 else TEXT)

        self.bar_m3.set(min(1.0, p_m3))
        self.bar_m3.configure(progress_color=col_m3)
        self.lbl_m3.configure(text=f"{m3:g} / {max_m3:g} m³ ({p_m3 * 100:.0f}%)", text_color=col_m3 if p_m3 > 1 else TEXT)

    def reseteaza_kpi(self):
        for k in self.kpi.values():
            k.configure(text="—", text_color=TEXT)
        self.lbl_avertisment.configure(text="")
        kg = sum(c[3] for c in self.colete)
        m3 = sum(c[4] for c in self.colete)
        if self.colete:
            self.lbl_info_duba.configure(text=f"Încărcătură: {kg:g} kg · {m3:g} m³ · Apasă pe Calculează TSP.")
        else:
            self.lbl_info_duba.configure(text="Estimările apar după calcularea traseului.")

    def actualizeaza_pasi(self):
        stari = [bool(self.depozit), bool(self.colete), self.rezultat is not None]
        activ = next((i for i, s in enumerate(stari) if not s), None)
        for i, (ch, badge, txt) in enumerate(self.chip_pasi):
            if stari[i]:
                badge.configure(text="✓", fg_color=VERDE, text_color="#052016")
                txt.configure(text_color=TEXT)
                ch.configure(border_color="#1F4D3F")
            elif i == activ:
                badge.configure(text=str(i + 1), fg_color=CIAN, text_color=INK)
                txt.configure(text_color=TEXT)
                ch.configure(border_color=CIAN)
            else:
                badge.configure(text=str(i + 1), fg_color=CARD2, text_color=MUTED)
                txt.configure(text_color=MUTED)
                ch.configure(border_color=LINE)

    def invalideaza_traseu(self):
        self.sterge_ruta()
        self.rezultat = None
        self.btn_calculeaza.configure(text=TXT_CALC)
        self.actualizeaza_duba()
        self.reseteaza_kpi()
        self.redesenare_markere()
        self.randeaza_opriri()
        self.actualizeaza_pasi()

    # ════════════════════ 6. CALCUL IN FUNDAL ════════════════════
    def _seteaza_ocupat(self, ocupat):
        self._ocupat = ocupat
        if ocupat:
            self.bara.pack(fill="x", pady=(0, 10), before=self.btn_calculeaza)
            self.bara.start()
            self.btn_calculeaza.configure(state="disabled")
            self.btn_adauga.configure(state="disabled")
        else:
            self.bara.stop()
            self.bara.pack_forget()
            self.btn_calculeaza.configure(state="normal")
            self.btn_adauga.configure(state="normal")

    def _ruleaza_in_fundal(self, functie, la_succes, la_eroare):
        rezultat = {}

        def fir():
            try:
                rezultat["ok"] = functie()
            except Exception as e:
                rezultat["err"] = e

        t = threading.Thread(target=fir, daemon=True)
        t.start()

        def verifica():
            if t.is_alive():
                self.after(80, verifica)
            elif "err" in rezultat:
                la_eroare(rezultat["err"])
            else:
                la_succes(rezultat["ok"])

        self.after(80, verifica)

    # ════════════════════ 7. ACTIUNILE BUTOANELOR ════════════════════
    def adauga_punct_harta(self, lat, lon, nume, date=None, redesenare=True):
        if self.depozit is None:
            self.depozit = [lat, lon, f"Depozit ({nume})"]
            self.seteaza_status("Depozit setat. Acum adaugă adresele coletelor.", "ok")
            if redesenare:
                self.invalideaza_traseu()
            return

        if date is None:
            try:
                date = date_colet(*(c.get() for c in self.campuri_colet))
            except ValueError as e:
                messagebox.showerror("Date colet", str(e))
                return

        nr = len(self.colete) + 1
        self.colete.append([lat, lon, f"Colet {nr}: {nume}"] + date)
        self.seteaza_status(f"{nr} colete în dubă. Apasă pe Calculează TSP când ești gata.", "ok")
        if redesenare:
            self.invalideaza_traseu()

    def adauga_adresa_actiune(self):
        if self._ocupat:
            return
        adresa = self.camp_adresa.get().strip()
        if not adresa:
            return
        self.seteaza_status(f"Caut adresa: {adresa}…", "work")
        self._seteaza_ocupat(True)

        def gata(rez):
            self._seteaza_ocupat(False)
            if not rez:
                self.seteaza_status("Adresa nu a fost găsită. Încearcă cu oraș sau număr.", "err")
                return
            self.harta.set_position(rez[0], rez[1])
            self.harta.set_zoom(16)
            self.adauga_punct_harta(rez[0], rez[1], rez[2])
            self.camp_adresa.delete(0, "end")

        def eroare(_e):
            self._seteaza_ocupat(False)
            self.seteaza_status("Căutarea a eșuat. Verifică internetul.", "err")

        self._ruleaza_in_fundal(lambda: gaseste_coordonate_adresa(adresa), gata, eroare)

    def calculeaza_traseu_actiune(self):
        if self._ocupat:
            return
        if not self.depozit or not self.colete:
            self.seteaza_status("Pune depozitul și minim un colet.", "warn")
            return
        if not self._citeste_setari(arata_eroare=True):
            return

        self.invalideaza_traseu()
        self.seteaza_status("Calculez cel mai bun traseu TSP…", "work")
        self._seteaza_ocupat(True)

        depozit = list(self.depozit)
        colete = [list(c) for c in self.colete]
        setari = dict(self.setari)

        def munca():
            rez = rezolva_tsp(depozit, colete, setari)
            rez["puncte_sosea"] = obtine_drum_pe_strazi(rez["traseu"])
            return rez

        def gata(rez):
            self._seteaza_ocupat(False)
            self.rezultat = rez
            self.deseneaza_ruta(rez["puncte_sosea"])
            self.redesenare_markere()
            self.randeaza_opriri()
            self.actualizeaza_pasi()

            self.kpi["dist"].configure(text=f"{rez['km_optim']:.1f} km")
            self.kpi["eco"].configure(text=f"-{rez['economie_km']:.1f} km", text_color=VERDE)
            self.kpi["timp"].configure(text=f"{fmt_timp(rez['timp_total'])} · {format_ora(rez['sosire'])}")
            self.kpi["cost"].configure(text=f"{rez['cost_ron']:.1f} RON ({rez['litri']:.1f} L)")

            kg = sum(c[3] for c in self.colete)
            m3 = sum(c[4] for c in self.colete)
            self.lbl_info_duba.configure(
                text=f"Dubă: {kg:g}/{self.setari['max_kg']:g} kg · {m3:g}/{self.setari['max_m3']:g} m³"
            )
            if rez["depasire_tura"] > 0:
                self.lbl_avertisment.configure(
                    text=f"⚠ Depășești finalul turei ({format_ora(self.setari['sfarsit_tura'])}) "
                         f"cu ~{rez['depasire_tura']:.0f} min."
                )
                self.seteaza_status("Traseu TSP calculat, dar depășește ora de final a turei!", "warn")
            else:
                self.lbl_avertisment.configure(text="")
                self.seteaza_status("Traseu TSP optimizat! Click pe o oprire pentru zoom.", "ok")

            self.btn_calculeaza.configure(text=TXT_RECALC)
            self.incadreaza_puncte([(p[0], p[1]) for p in rez["traseu"]])
            self.schimba_tab("Traseu")

        def eroare(e):
            self._seteaza_ocupat(False)
            self.seteaza_status("Nu s-a putut calcula traseul.", "err")
            messagebox.showerror("Traseu TSP", str(e))

        self._ruleaza_in_fundal(munca, gata, eroare)

    def incarca_demo(self):
        self.reseteaza_tot()
        demo = [
            (47.6533, 23.5514, "Depozit Curierat Baia Mare", None),
            (47.6661, 23.5679, "Spitalul Județean Baia Mare", [18.0, 0.25, 480, 660]),
            (47.6415, 23.5843, "Gara CFR Baia Mare", [42.0, 0.60, 510, 780]),
            (47.6593, 23.5818, "Str. Gheorghe Șincai 37", [12.5, 0.15, 480, 720]),
            (47.6472, 23.5691, "VIVO! Mall Baia Mare", [85.0, 1.20, 600, 960]),
            (47.6628, 23.5964, "Centrul Vechi (Piața Libertății)", [9.0, 0.12, 540, 840]),
            (47.6512, 23.5752, "Bd. Unirii 14 (UTCN / CUNBM)", [30.0, 0.45, 480, 900]),
            (47.6574, 23.5425, "Parcul Industrial / Bd. Independenței", [110.0, 1.60, 540, 960]),
            (47.6715, 23.5890, "Parcul Regina Maria", [24.0, 0.35, 600, 1020]),
        ]
        for lat, lon, nume, date in demo:
            self.adauga_punct_harta(lat, lon, nume, date, redesenare=False)
        self.invalideaza_traseu()
        self.incadreaza_puncte([(d[0], d[1]) for d in demo])
        self.seteaza_status("Demo încărcat: 1 depozit și 8 colete. Apasă pe Calculează TSP.", "ok")

    def importa_csv(self):
        if self._ocupat:
            return
        if self.depozit is None:
            messagebox.showinfo("Import", "Adaugă mai întâi depozitul pe hartă.")
            return
        cale = filedialog.askopenfilename(filetypes=[("Listă colete", "*.csv")])
        if not cale:
            return
        self.seteaza_status("Import colete din CSV…", "work")
        self._seteaza_ocupat(True)

        def gata(colete_noi):
            self._seteaza_ocupat(False)
            self.colete.extend(colete_noi)
            self.invalideaza_traseu()
            self.incadreaza_puncte([(self.depozit[0], self.depozit[1])] + [(c[0], c[1]) for c in self.colete])
            self.seteaza_status(f"Importate {len(colete_noi)} colete.", "ok")

        def eroare(e):
            self._seteaza_ocupat(False)
            self.seteaza_status("Importul a eșuat.", "err")
            messagebox.showerror("Import CSV", str(e))

        self._ruleaza_in_fundal(lambda: citeste_csv(cale, gaseste_coordonate_adresa), gata, eroare)

    def salveaza_txt(self):
        if not self.depozit:
            messagebox.showinfo("Export", "Nu există nimic de salvat încă.")
            return
        cale = filedialog.asksaveasfilename(defaultextension=".txt", initialfile="foaie_parcurs_tsp.txt",
                                            filetypes=[("Text", "*.txt")])
        if not cale:
            return

        linii = ["=== FOAIE DE PARCURS - TRANSPORTER AI (TSP) ===", ""]
        if self.rezultat:
            r = self.rezultat
            traseu, program = r["traseu"], r["program"]
            linii.append(f"0. PLECARE ({format_ora(r['plecare'])}): {self.depozit[2]}")
            for pas in range(1, len(traseu) - 1):
                op = traseu[pas]
                ora, asteptare = program[pas - 1]
                linii.append(f"{pas}. {op[2]} | {op[3]:g} kg | {op[4]:g} m³")
                linii.append(f"   Livrare: {format_ora(ora)} (așteptare {asteptare:.0f} min)")
            linii.append(f"{len(traseu) - 1}. SOSIRE ({format_ora(r['sosire'])}): {self.depozit[2]}")
            linii.append("")
            linii.append(f"Distanță TSP: {r['km_optim']:.2f} km (Economisit: {r['economie_km']:.2f} km)")
            linii.append(f"Timp: {fmt_timp(r['timp_total'])} | Combustibil: {r['cost_ron']:.2f} RON ({r['litri']:.2f} L)")
        else:
            linii.append(f"DEPOZIT: {self.depozit[2]}")
            for c in self.colete:
                linii.append(f"  • {c[2]} | {c[3]:g} kg | {c[4]:g} m³ | {format_ora(c[5])}–{format_ora(c[6])}")

        with open(cale, "w", encoding="utf-8") as f:
            f.write("\n".join(linii) + "\n")
        self.seteaza_status(f"Salvat: {cale}", "ok")

    def sterge_colet(self, idx):
        if self._ocupat or not (0 <= idx < len(self.colete)):
            return
        self.colete.pop(idx)
        self.invalideaza_traseu()
        self.seteaza_status("Colet șters.", "info")

    def sterge_ultimul(self):
        if self._ocupat:
            return
        if self.colete:
            self.colete.pop()
            self.invalideaza_traseu()
            self.seteaza_status("Ultimul colet a fost șters.", "info")
        elif self.depozit:
            self.depozit = None
            self.invalideaza_traseu()
            self.seteaza_status("Setează depozitul pentru a începe.", "info")

    def reseteaza_tot(self):
        if self._ocupat:
            return
        self.depozit = None
        self.colete.clear()
        self.invalideaza_traseu()
        self.schimba_tab("Colete")
        self.seteaza_status("Totul a fost resetat. Setează depozitul.", "info")


if __name__ == "__main__":
    FereastraCurier().mainloop()
