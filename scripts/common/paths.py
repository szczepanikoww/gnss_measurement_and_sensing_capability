import os
import re
import sys

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(CODE)
KLUCZE = {"event_analysis.py": "ogolne", "auc_presence.py": "ogolne", "auc_presence_figures.py": "ogolne", "auc_rotation.py": "gesty_podnosne", "auc_rotation_figures.py": "gesty_podnosne", "b2_gpsense_style.py": "diagnoza_gesty/b2", "b2_best_satellite.py": "diagnoza_gesty/b2", "b2_figures.py": "diagnoza_gesty/b2", "b3_effect.py": "diagnoza_gesty/b3", "b5_stability.py": "diagnoza_gesty/b5", "ci_sensing.py": "rysunki_pracy", "breathing_rate.py": "ogolne", "breathing_rate_phase.py": "czestosc_faza", "breathing_rate_per_satellite.py": "oddech_nowy_dzien", "data_gestures.py": "gesty_podnosne", "data_gpsense_gestures.py": "gpsense_gesty", "data_breathing.py": "oddech_podnosne", "data_counting.py": "zliczanie_podnosne", "phase_finesat.py": "gpsense_gesty", "figures_diagnosis.py": "rysunki_pracy", "figures_goal2.py": "rysunki_pracy", "figures_scatter.py": "rysunki_pracy", "figures_setup.py": "rysunki_pracy", "figures_signals.py": "rysunki_pracy", "figures_thesis.py": "rysunki_pracy", "fw_goal2.py": "malina", "gestures.py": "gpsense_gesty", "gestures8.py": "gpsense_gesty", "gestures_scenarios.py": "gesty_nowy_dzien", "gestures_new_day_v2.py": "gesty_nowy_dzien", "gestures_8class_without_first_session.py": "gesty_nowy_dzien", "gestures_csi.py": "gesty_podnosne", "gestures_csi_rotation.py": "gesty_podnosne", "gestures_new_day.py": "gesty_nowy_dzien", "gestures_new_day_3methods.py": "gesty_nowy_dzien", "gestures_pairs_in_recording.py": "gesty_nowy_dzien", "gga_from_raw.py": "uwagi_1911", "gpsense_gestures.py": "gpsense_gesty", "gpsense_breathing.py": "uzupelnienia_0811", "gpsense_core.py": "uzupelnienia_0811", "gpsense_breathing_spectrum.py": "oddech_nowy_dzien", "gestures_interpolation.py": "gpsense_gesty", "confusion_matrices_percent.py": "gesty_nowy_dzien", "msm7.py": "gpsense_gesty", "msm7v2.py": "uzupelnienia_0811", "breathing.py": "ogolne", "breathing_new_day_v1.py": "oddech_nowy_dzien", "breathing_new_day_v2.py": "oddech_nowy_dzien", "breathing_csi.py": "oddech_podnosne", "breathing_new_day_3methods.py": "oddech_nowy_dzien", "breathing_periodicity.py": "oddech_nowy_dzien", "breathing_periodicity_stage_control.py": "oddech_nowy_dzien", "breathing_rhythm_error.py": "oddech_nowy_dzien", "counting_mean_signals_room.py": "analiza_1710", "pilot.py": "malina", "counting_csi.py": "zliczanie_podnosne", "reference_cross_day.py": "repo_tools", "rtk_watch.py": "malina", "rtklib_run.ps1": "malina", "rtklib_run.sh": "malina", "spp_goal2.sh": "malina", "spp_goal2_table.py": "malina", "stat_robust.py": "malina", "external_style.py": "rysunki_pracy", "counting_all_signals_garden.py": "analiza_2410", "same_satellite.py": "oddech_nowy_dzien", "presence_tables.py": "ogolne", "thesis_style.py": "rysunki_pracy", "attenuation_goal2.py": "malina", "lost_satellites.py": "rysunki_pracy", "common.py": "analiza_1710", "commonv2.py": "uzupelnienia_0811", "make_figures_base.py": "rysunki_pracy", "make_figures.py": "rysunki_pracy", "plots_gpsense_gestures.py": "gpsense_gesty", "zebra.py": "ogolne"}
NAZWY = {("gesty_podnosne", "dane.py"): "data_gestures.py", ("oddech_podnosne", "dane.py"): "data_breathing.py",
         ("zliczanie_podnosne", "dane.py"): "data_counting.py", ("czestosc_faza", "msm7.py"): "msm7v2.py",
         ("uzupelnienia_0811", "msm7.py"): "msm7v2.py"}
WYJSCIA_SESJI = re.compile(r"^(tabela_a_v\d|roc_a_v\d|auc_ponizej_05|auc_rysunki|oddech|czestosc|zebra|analiza)")


def inz_root():
    return os.environ.get("INZ_ROOT", REPO)


def results():
    return os.environ.get("GNSS_RESULTS", os.path.join(REPO, "results", "script_outputs"))


def wyniki(klucz):
    p = os.path.join(results(), *klucz.split("/"))
    os.makedirs(p, exist_ok=True)
    return p


def cache(klucz):
    p = os.path.join(os.environ.get("GNSS_CACHE", os.path.join(REPO, "cache")), *klucz.split("/"))
    os.makedirs(p, exist_ok=True)
    return p


def dane_lokalne(klucz):
    return os.path.join(inz_root(), "skrypty", *klucz.split("/"), "dane")


def sesje_malina():
    return os.path.join(inz_root(), "dane", "malina_0211", "sesje")


def sesja(k):
    p = os.path.join(results(), "sesje", os.path.basename(os.path.normpath(k)))
    os.makedirs(p, exist_ok=True)
    return p


def script(name):
    """Full path of a script in scripts/ or any of its subfolders (by file name)."""
    for d, _, files in os.walk(CODE):
        if name in files:
            return os.path.join(d, name)
    return os.path.join(CODE, name)


def nazwa(folder, plik):
    return NAZWY.get((os.path.basename(os.path.normpath(folder)), plik), plik)


def glowny():
    m = os.environ.get("GNSS_MAIN") or os.path.basename(sys.argv[0] if sys.argv and sys.argv[0] else "")
    return KLUCZE.get(m)


def klucz_wspolny(domyslny, mozliwe):
    k = glowny()
    return k if k in mozliwe else domyslny


def stary(*czesci):
    c = [str(x) for x in czesci]
    if not c:
        return inz_root()
    if c[0] == "skrypty":
        if c[-1].endswith(".py"):
            return script(nazwa(c[-2] if len(c) > 2 else "", c[-1]))
        return os.path.join(results(), *c[1:])
    if c[0] in ("wyniki", "rysunki_finalne"):
        return os.path.join(results(), *c)
    if len(c) >= 2 and WYJSCIA_SESJI.match(c[-1]):
        return os.path.join(results(), "sesje", c[-2], c[-1])
    p = os.path.join(inz_root(), *c)
    if c[0] == "dane" or os.path.exists(p):
        return p
    q = os.path.join(inz_root(), "dane", *c)
    if os.path.exists(q):
        return q
    return os.path.join(results(), "wyniki", *c)
