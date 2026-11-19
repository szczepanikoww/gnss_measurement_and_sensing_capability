import argparse
import csv
import datetime as dt
import os
import random
import sys
import time

LEAP = 18
G = dt.timedelta(seconds=LEAP)


def blok(etap, stan, czas, n, przerwa=None, p=0, rytm=None):
    return {"typ": "blok", "etap": etap, "stan": stan, "czas": czas, "n": n,
            "przerwa": przerwa, "p": p, "rytm": rytm}


def sekw(etap, kroki, n):
    return {"typ": "sekw", "etap": etap, "kroki": kroki, "n": n}


def krok(etap, powt, stan, czas, rytm=None):
    return {"typ": "krok", "etap": etap, "powt": powt, "stan": stan, "czas": czas,
            "rytm": rytm}


def losuj_kolejnosc(liczby, rng, maks=3):
    for _ in range(10000):
        zostalo = dict(liczby)
        seq = []
        ok = True
        while sum(zostalo.values()) > 0:
            kand = [k for k, v in zostalo.items() if v > 0 and not (
                len(seq) >= maks and all(s == k for s in seq[-maks:]))]
            if not kand:
                ok = False
                break
            k = rng.choices(kand, weights=[zostalo[x] for x in kand])[0]
            seq.append(k)
            zostalo[k] -= 1
        if ok:
            return seq
    sys.exit("Could not draw an order (too few classes for the run limit?)")


ODDECH = ["WDECH", "WYDECH"]

PROTOKOLY = {
    "pelny": [
        blok("tlo_start", "PUSTKA", 300, 1),
        blok("kontrola", "PRZED", 30, 10, "SPOCZYNEK", 30),
        blok("linia", "LINIA", 30, 10, "SPOCZYNEK", 30),
        blok("tlo_koniec", "PUSTKA", 300, 1),
    ],
    "krotki": [
        blok("tlo_start", "PUSTKA", 120, 1),
        blok("kontrola", "PRZED", 30, 8, "SPOCZYNEK", 30),
        blok("linia", "LINIA", 30, 2, "SPOCZYNEK", 30),
        blok("tlo_koniec", "PUSTKA", 120, 1),
    ],
    "a": [
        blok("tlo_start", "PUSTKA", 300, 1),
        blok("kontrola", "PRZED", 30, 8, "SPOCZYNEK", 30),
        blok("negatyw", "BOK10", 30, 6, "SPOCZYNEK", 30),
        blok("odl10", "O10", 30, 6, "BOK10", 30),
        blok("odl15", "O15", 30, 6, "BOK15", 30),
        blok("czas10", "O10", 10, 6, "BOK10", 20),
        blok("czas5", "O10", 5, 6, "BOK10", 20),
        blok("czas3", "O10", 3, 6, "BOK10", 20),
        blok("czas1", "O10", 1, 6, "BOK10", 20),
        blok("tlo_koniec", "PUSTKA", 180, 1),
    ],
    "a_zam1": [
        blok("tlo_start", "PUSTKA", 180, 1),
        blok("kontrola", "PRZED", 30, 8, "SPOCZYNEK", 30),
        blok("odl10", "O10", 30, 8, "BOK10", 30),
        blok("tlo_koniec", "PUSTKA", 180, 1),
    ],
    "d": [
        blok("tlo_start", "PUSTKA", 90, 1),
        blok("ustaw", "STOJ_OD", 30, 1),
        blok("oddech", "OD8S", 896, 1, None, 0, (8, ODDECH)),
        blok("tlo_koniec", "PUSTKA", 90, 1),
    ],
}
PROTOKOLY["a_zam2"] = PROTOKOLY["a_zam1"]


ETAPY_D = {
    "d8":  ("oddech8", "OD8S", 8),
    "d10": ("oddech10", "OD10S", 10),
    "d0":  ("obecnosc", "OD_SWOB", None),
}


def protokol_d(kolejnosc, czas=400, tlo=300, przerwa=60):
    out = [blok("tlo_start", "PUSTKA", tlo, 1)]
    for i, nazwa in enumerate(kolejnosc):
        etap, stan, okres = ETAPY_D[nazwa]
        if i > 0:
            out.append(blok("przerwa{}".format(i), "PUSTKA", przerwa, 1))
        out.append(blok("ustaw_" + etap, "STOJ_OD", 30, 1))
        out.append(blok(etap, stan, czas, 1, None, 0, (okres, ODDECH) if okres else None))
    out.append(blok("tlo_koniec", "PUSTKA", tlo, 1))
    return out


def protokol_d90(losowo=False, rng=None, czas=90, powt=2, tlo=300):
    out = [blok("tlo_start", "PUSTKA", tlo, 1), blok("ustaw", "STOJ_OD", 30, 1)]
    if losowo:
        seq = losuj_kolejnosc({n: powt for n in ("d8", "d10", "d0")}, rng, maks=1)
    else:
        seq = ["d8", "d10", "d0"] * powt
    licz = {}
    for nazwa in seq:
        etap, stan, okres = ETAPY_D[nazwa]
        licz[nazwa] = licz.get(nazwa, 0) + 1
        out.append(krok(etap, licz[nazwa], stan, czas,
                        (okres, ODDECH) if okres else None))
    out.append(blok("tlo_koniec", "PUSTKA", tlo, 1))
    return out


def protokol_a2(cykle, pelne=False, sp=20):
    out = [blok("tlo_start", "PUSTKA", 300, 1)]
    ost = ["PUSTKA"]

    def dodaj(etap, c, stan, czas):
        out.append(krok(etap, c, stan, czas))
        ost[0] = stan

    def przed(etap, c, stan):
        if MIEJSCE.get(ost[0], ost[0]) != MIEJSCE.get(stan, stan):
            dodaj(etap, c, stan, sp)

    for c in range(1, cykle + 1):
        if cykle >= 8 and c == cykle // 2 + 1:
            out.append(blok("tlo_srodek", "PUSTKA", 180, 1))
            ost[0] = "PUSTKA"
        przed("odl10", c, "BOK10")
        dodaj("odl10", c, "O10", 30)
        dodaj("odl10", c, "BOK10", sp)
        if pelne:
            przed("odl15", c, "BOK15")
            dodaj("odl15", c, "O15", 30)
            dodaj("odl15", c, "BOK15", sp)
            przed("czas10", c, "BOK10")
            dodaj("czas10", c, "O10", 10)
            dodaj("czas10", c, "BOK10", sp)
        for etap, czas in (("czas5", 5), ("czas3", 3), ("czas1", 1)):
            przed(etap, c, "BOK10")
            dodaj(etap, c, "O10", czas)
            dodaj(etap, c, "BOK10", sp)
        dodaj("negatyw", c, "BOK10", 30)
        dodaj("negatyw", c, "SPOCZYNEK", sp)
        dodaj("kontrola", c, "PRZED", 30)
        dodaj("kontrola", c, "SPOCZYNEK", sp)
    out.append(blok("tlo_koniec", "PUSTKA", 180, 1))
    return out


def protokol_b(osob, losowo=False, rng=None):
    out = [blok("tlo_start", "PUSTY_POKOJ", 300, 1)]
    if losowo and osob >= 2:
        klasy = {"osoby{}".format(i): 5 for i in range(1, osob + 1)}
        seq = losuj_kolejnosc(klasy, rng)
        licz = {k: 0 for k in klasy}
        out.append(krok(seq[0], 0, "SPOCZYNEK", 30))
        for e in seq:
            licz[e] += 1
            out.append(krok(e, licz[e], "N" + e[-1], 30))
            out.append(krok(e, licz[e], "SPOCZYNEK", 30))
        out.append(blok("tlo_koniec", "PUSTY_POKOJ", 300, 1))
        return out
    out.append(blok("osoby1", "N1", 30, 5, "SPOCZYNEK", 30))
    if osob >= 2:
        out.append(blok("osoby2", "N2", 30, 5, "SPOCZYNEK", 30))
    if osob >= 3:
        out.append(blok("osoby3", "N3", 30, 5, "SPOCZYNEK", 30))
    out.append(blok("tlo_koniec", "PUSTY_POKOJ", 300, 1))
    return out


def protokol_p():
    return [
        blok("tlo_start", "PUSTKA", 180, 1),
        blok("prz_wolno30", "PRZ", 150, 1, "PRZ_CZEKA", 30, (30, ["PRZEJDZ"])),
        blok("prz_norm30", "PRZ_N", 150, 1, "PRZ_CZEKA", 30, (30, ["PRZEJDZ"])),
        blok("prz_norm15", "PRZ_N", 75, 1, "PRZ_CZEKA", 30, (15, ["PRZEJDZ"])),
        blok("prz_norm5", "PRZ_N", 25, 1, "PRZ_CZEKA", 30, (5, ["PRZEJDZ"])),
        blok("prz_wolno10", "PRZ", 50, 1, "PRZ_CZEKA", 30, (10, ["PRZEJDZ"])),
        blok("ruch_za", "CHODZI_ZA", 60, 3, "PUSTKA", 30),
        blok("tlo_koniec", "PUSTKA", 180, 1),
    ]

AKTYWNOSCI_G = [
    ("g_lewa",   "GA_LEWA",    6, ["MACHNIJ_LEWA"]),
    ("g_prawa",  "GA_PRAWA",   6, ["MACHNIJ_PRAWA"]),
    ("g_reka",   "GA_REKA",    6, ["PODNIES_REKE"]),
    ("g_noga",   "GA_NOGA",    6, ["PODNIES_NOGE"]),
    ("g_przysiad", "GA_PRZYSIAD", 12, ["KUCNIJ", "WSTAN"]),
    ("g_obrot",  "GA_OBROT",  12, ["OBROT_W_LEWO", "OBROT_W_PRAWO"]),
    ("g_chodz",  "GA_CHODZ",   8, ["IDZ"]),
]


SESJE_G = {
    "g1": ["g_lewa", "g_prawa"],
    "g2": ["g_reka", "g_noga"],
    "g3": ["g_przysiad"],
    "g4": ["g_obrot", "g_chodz"],
}


def protokol_g(powt, tylko=None, przerwa_s=120, losowo=False, rng=None, rundy=2):
    n = max(1, powt // rundy)
    akt = [x for x in AKTYWNOSCI_G if tylko is None or x[0] in tylko]
    mix = [x for x in akt if x[1] != "GA_PRZYSIAD"]
    out = [blok("tlo_start", "PUSTKA", 120, 1)]

    if losowo and len(mix) >= 2:
        info = {x[0]: x for x in mix}
        przysiad = [x for x in akt if x[1] == "GA_PRZYSIAD"]
        for r in range(1, rundy + 1):
            if r > 1 and przerwa_s > 0:
                out.append(blok("przerwa", "PUSTKA", przerwa_s, 1))
            out.append(krok("r{}_stoj".format(r), 0, "STOJ_G", 30))
            seq = losuj_kolejnosc({x[0]: n for x in mix}, rng)
            licz = {x[0]: 0 for x in mix}
            obrot_i = 0
            for e in seq:
                _, stan, okres, fazy = info[e]
                licz[e] += 1
                if len(fazy) == 2:
                    slot = okres // 2
                    faza = fazy[obrot_i % 2]
                    obrot_i += 1
                else:
                    slot = okres
                    faza = fazy[0]
                out.append(krok("r{}_{}".format(r, e[2:]), 1, stan, slot,
                                (slot, [faza], licz[e], True)))
            out.append(krok("r{}_stoj".format(r), 1, "STOJ_G", 30))
            for etap, stan, okres, fazy in przysiad:
                out.append(blok("r{}_{}".format(r, etap[2:]), stan, n * okres, 1, "STOJ_G", 30,
                                (okres, fazy)))
        out.append(blok("tlo_koniec", "PUSTKA", 120, 1))
        return out

    for r in range(1, rundy + 1):
        kolejnosc = akt if r % 2 == 1 else list(reversed(akt))
        if r > 1 and przerwa_s > 0:
            out.append(blok("przerwa", "PUSTKA", przerwa_s, 1))
        for etap, stan, okres, fazy in kolejnosc:
            if len(fazy) == 2:
                czas = n * okres
                if stan == "GA_OBROT":
                    czas = n * okres // 2
            else:
                czas = n * okres
            out.append(blok("r{}_{}".format(r, etap[2:]), stan, czas, 1, "STOJ_G", 30,
                            (okres, fazy)))
    out.append(blok("tlo_koniec", "PUSTKA", 120, 1))
    return out

OPIS_PROT = {
    "pelny": "version 1 (Krakow): background, PRZED x10, LINIA x10, background",
    "krotki": "version 1 (Krakow): background, PRZED x8, LINIA x2, background",
    "a": "alone: background, PRZED x8, BOK negative control, distance 1.0/1.5 m, time 10/5/3/1 s",
    "a2": "alone: a INTERLEAVED - in each cycle odl10, czas5/3/1, BOK10 negative, PRZED "
          "control (--pelne: + odl15, czas10); background 5 min, 3 min in the middle, 3 min at the end",
    "a_zam1": "alone: SWAPPED POSITIONS, session 1 - STANDARD SETUP (LC29H and Pixel as "
              "always); background 3 min, PRZED x8, O10 x8, background 3 min",
    "a_zam2": "alone: SWAPPED POSITIONS, session 2 - LC29H and Pixel SWAPPED, the rest "
              "unchanged; background 3 min, PRZED x8, O10 x8, background 3 min",
    "b": "with helpers: empty room 5 min, 1/2/3 people 5 x 30 s each, empty room 5 min "
         "(--losowo: N1/N2/N3 interleaved)",
    "p": "with a helper (option): crossings (counting), movement behind the tripod",
    "g": "alone: 8 activities as in GPSense 5.2 (--powt per activity, 2 rounds), on the axis at 1.0 m",
    "g1": "alone: GPSense part 1 - left and right hand wave (2 rounds)",
    "g2": "alone: GPSense part 2 - raising the arm and the leg (2 rounds)",
    "g3": "alone: GPSense part 3 - squat / stand up (2 rounds)",
    "g4": "alone: GPSense part 4 - turn and walking (2 rounds)",
    "d": "alone, nobody else in the room: standing 40 cm from the antennas, 15 min of breathing 4 s / 4 s",
    "d8": "alone, nobody else in the room: background 5 min, breathing 4 s / 4 s 400 s (50 cycles), background 5 min",
    "d10": "alone, nobody else in the room: background 5 min, breathing 5 s / 5 s 400 s (40 cycles), background 5 min",
    "d0": "alone, nobody else in the room: background 5 min, standing 40 cm WITHOUT rhythm 400 s, background 5 min",
    "dseria": "alone, nobody else in the room: background 5 min, breathing 4/4 s, pause, standing without rhythm, "
              "pause, breathing 5/5 s (400 s each), background 5 min",
    "dseria90": "alone, nobody else in the room: background 5 min, get in position 30 s, 2 x [breathing 7.5/min (4/4 s), "
                "breathing 6/min (5/5 s), standing without rhythm] 90 s each without pauses (--losowo: "
                "random order), background 5 min",
}

OPIS = {
    "PUSTKA":     "STAND 1 m BEHIND the tripod, motionless (everyone)",
    "SPOCZYNEK":  "RETURN 1-2 m BEHIND the tripod, motionless",
    "PUSTY_POKOJ": "EVERYONE LEAVES the room (door in the same position for the whole session)",
    "PRZED":      "STAND 20-30 cm IN FRONT of the antennas, on the axis (window side)",
    "LINIA":      "STAND 1 m in front of the antenna, in line with the satellite",
    "BOK10":      "STAND at the side: 1.0 m from the tripod, 80 cm to the LEFT of the axis",
    "BOK15":      "STAND at the side: 1.5 m from the tripod, 80 cm to the LEFT of the axis",
    "O10":        "STEP onto the axis, 1.0 m marker, facing the window",
    "O15":        "STEP onto the axis, 1.5 m marker, facing the window",
    "N1":         "1 PERSON: A on the axis at 1.0 m; the rest BEHIND the tripod",
    "N2":         "2 PEOPLE: A on the axis at 1.0 m + B 1.0 m from the tripod, 80 cm to the LEFT",
    "N3":         "3 PEOPLE: A + B + C 1.0 m from the tripod, 80 cm to the RIGHT",
    "PRZ_CZEKA":  "WALKER waits at the end of the route (1.0 m from the tripod, 1 m to the side of the axis)",
    "PRZ":        "WALKER: on the signal WALK SLOWLY (about 4 s) to the other side, line at 1.0 m",
    "PRZ_N":      "WALKER: on the signal WALK at a normal pace to the other side, line at 1.0 m",
    "CHODZI_ZA":  "ONE person walks back and forth 1-2 m BEHIND the tripod, the rest stand",
    "STOJ_OD":    "STAND on the tape 40 cm in front of the antennas, on the axis, facing them, arms along the body",
    "OD8S":       "STAND still, breathe calmly and shallowly: INHALE 4 s / EXHALE 4 s",
    "OD10S":      "STAND still, breathe calmly and shallowly: INHALE 5 s / EXHALE 5 s",
    "OD_SWOB":    "STAND still 40 cm in front of the antennas, breathe NATURALLY, do not count and do not "
                  "listen to the signals (no rhythm)",
    "STOJ_G":     "STAND on the axis at 1.0 m FACING the antennas, arms along the body, motionless",
    "GA_LEWA":    "On the signal: WAVE once with the LEFT arm (straight, front-back), then stay still",
    "GA_PRAWA":   "On the signal: WAVE once with the RIGHT arm (straight, front-back), then stay still",
    "GA_REKA":    "On the signal: RAISE the right arm sideways above the head and lower it",
    "GA_NOGA":    "On the signal: RAISE the right knee to the waist and lower it",
    "GA_PRZYSIAD": "KUCNIJ = go down into a squat and stay; WSTAN = stand up and stay",
    "GA_OBROT":   "On the signal: TURN 360 deg on the spot (direction as on the screen)",
    "GA_CHODZ":   "On the signal: 2 steps LEFT along the window and 2 steps back to the marker",
}


def opisy_ogrod(odl):
    x = ("{:.1f}".format(odl))
    OPIS["PUSTKA"] = "STAND {} m from the tripod, on the side OPPOSITE to the axis, motionless (everyone)".format(x)
    OPIS["SPOCZYNEK"] = "RETURN {} m from the tripod, on the side OPPOSITE to the axis, motionless".format(x)
    OPIS["PUSTY_POKOJ"] = "EVERYONE {} m from the tripod, on the side OPPOSITE to the axis".format(x)
    OPIS["N1"] = "1 PERSON: A on the axis at 1.0 m; B {} m behind the tripod".format(x)
    OPIS["O10"] = "STEP onto the axis, 1.0 m marker, facing the antennas"
    OPIS["O15"] = "STEP onto the axis, 1.5 m marker, facing the antennas"
    OPIS["PRZED"] = "STAND 20-30 cm IN FRONT of the antennas, on the axis, facing the antennas"
    OPIS["GA_CHODZ"] = "On the signal: 2 steps LEFT (perpendicular to the axis) and 2 steps back to the marker"


OPIS_ETAP = {
    ("czas1", "O10"):   "STEP onto the axis at 1.0 m and straight BACK",
    ("negatyw", "BOK10"): "STAND at the side (BOK10) - negative control, motionless",
}

MIEJSCE = {"PUSTKA": "ZA", "SPOCZYNEK": "ZA"}

PROTOKOLY_D = {"d8": ["d8"], "d10": ["d10"], "d0": ["d0"], "dseria": ["d8", "d0", "d10"]}
NAZWY = ["pelny", "krotki", "a", "a2", "a_zam1", "a_zam2", "b", "p", "d", "d8", "d10", "d0",
         "dseria", "dseria90", "g", "g1", "g2", "g3", "g4"]
Z_LOSOWANIEM = ("b", "g", "g1", "g2", "g4", "dseria90")


def opis(etap, stan):
    return OPIS_ETAP.get((etap, stan), OPIS.get(stan, stan))


def cichy(k):
    r = k[4]
    return bool(r and len(r) > 3 and r[3])


def rozwin(protokol):
    kroki = []
    for b in protokol:
        if b["typ"] == "blok":
            prz = b["przerwa"]
            if prz and kroki and MIEJSCE.get(kroki[-1][2], kroki[-1][2]) != MIEJSCE.get(prz, prz):
                kroki.append((b["etap"], 0, prz, b["p"], None))
            for i in range(1, b["n"] + 1):
                kroki.append((b["etap"], i, b["stan"], b["czas"], b["rytm"]))
                if prz:
                    kroki.append((b["etap"], i, prz, b["p"], None))
        elif b["typ"] == "krok":
            kroki.append((b["etap"], b["powt"], b["stan"], b["czas"], b["rytm"]))
        else:
            for i in range(1, b["n"] + 1):
                for k in b["kroki"]:
                    kroki.append((b["etap"], i, k[0], k[1], k[2] if len(k) > 2 else None))
    return kroki


def pobierz(nazwa, osob, powt=100, cykle=10, pelne=False, losowo=False, rng=None, rundy=2):
    if nazwa == "b":
        return protokol_b(osob, losowo, rng)
    if nazwa == "g":
        return protokol_g(powt, losowo=losowo, rng=rng, rundy=rundy)
    if nazwa in SESJE_G:
        return protokol_g(powt, SESJE_G[nazwa], przerwa_s=0, losowo=losowo, rng=rng, rundy=rundy)
    if nazwa == "p":
        return protokol_p()
    if nazwa == "a2":
        return protokol_a2(cykle, pelne)
    if nazwa == "dseria90":
        return protokol_d90(losowo, rng)
    if nazwa in PROTOKOLY_D:
        return protokol_d(PROTOKOLY_D[nazwa])
    return PROTOKOLY[nazwa]


def teraz():
    return dt.datetime.now(dt.timezone.utc)


def fmt(t):
    return t.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def pliki(katalog, test):
    if test:
        s = "_TEST"
        return [os.path.join(katalog, n.format(s)) for n in
                ("zdarzenia{}.csv", "fazy{}.csv", "protokol{}.txt")]
    n = 1
    while True:
        s = "" if n == 1 else "_{}".format(n)
        z = os.path.join(katalog, "zdarzenia{}.csv".format(s))
        if not os.path.exists(z):
            return [z, os.path.join(katalog, "fazy{}.csv".format(s)),
                    os.path.join(katalog, "protokol{}.txt".format(s))]
        n += 1


def lista(osob, powt, cykle, pelne, losowo, rundy=2):
    for nazwa in ["a", "a2", "a_zam1", "a_zam2", "b", "p", "d", "d8", "d10", "d0", "dseria",
                  "dseria90", "g1", "g2", "g3", "g4", "g", "pelny", "krotki"]:
        kroki = rozwin(pobierz(nazwa, osob, powt, cykle, pelne, losowo, random.Random(0), rundy))
        cal = sum(k[3] for k in kroki)
        print("\n{:<8} {:5.1f} min  {}".format(nazwa, cal / 60, OPIS_PROT[nazwa]))
        etapy = []
        for k in kroki:
            if not etapy or etapy[-1][0] != k[0]:
                etapy.append([k[0], 0])
            etapy[-1][1] += k[3]
        if nazwa == "a2" or (losowo and nazwa in Z_LOSOWANIEM):
            suma = {}
            for e, s in etapy:
                suma[e] = suma.get(e, 0) + s
            print("        stages (total): " + ", ".join(
                "{} {:.1f}".format(e, s / 60) for e, s in suma.items()))
            continue
        print("        stages: " + ", ".join("{} {:.1f}".format(e, s / 60) for e, s in etapy))
    print("\n(b for --osob {}, g for --powt {}, a2 for --cykle {}{}{}; make the LC29H session longer by "
          "approx. 5 min)".format(osob, powt, cykle, " --pelne" if pelne else "",
                                      " --losowo" if losowo else ""))


def main():
    ap = argparse.ArgumentParser(description="Event protocol + ground truth")
    ap.add_argument("katalog", nargs="?", help="session directory from session_lc29h.py")
    ap.add_argument("--protokol", default="pelny", choices=NAZWY)
    ap.add_argument("--krotki", action="store_true", help="= --protokol short (version 1)")
    ap.add_argument("--osob", type=int, default=3, choices=[1, 2, 3],
                    help="protocol b: how many people in total including you (3)")
    ap.add_argument("--powt", type=int, default=100,
                    help="protocol g: repetitions of each activity in total, 2 rounds (100)")
    ap.add_argument("--rundy", type=int, default=2, choices=[1, 2],
                    help="protocol g / g1-g4: number of rounds (2); 1 = one continuous series, --powt = "
                         "executions of each activity in total")
    ap.add_argument("--cykle", type=int, default=10,
                    help="protocol a2: number of interleaved cycles (10 = approx. 56 min; 12 = approx. 65 min)")
    ap.add_argument("--pelne", action="store_true",
                    help="protocol a2: add odl15 and czas10 (cycle longer by approx. 2 min)")
    ap.add_argument("--losowo", action="store_true",
                    help="g / g1 / g2 / g4 / b / dseria90: classes in random order")
    ap.add_argument("--ziarno", type=int, default=None,
                    help="random seed (default random; saved in protokol.txt)")
    ap.add_argument("--ogrod", type=float, default=None, metavar="X",
                    help="outdoors: background / rest X m from the tripod on the side opposite to the axis")
    ap.add_argument("--od", help="start from the stage with this name (resume)")
    ap.add_argument("--szybko", type=float, default=1.0,
                    help="speed-up (dry-run test only)")
    ap.add_argument("--zapowiedz", type=int, default=5,
                    help="how many seconds before a state change to give a warning")
    ap.add_argument("--lista", action="store_true", help="show protocols and durations")
    a = ap.parse_args()

    if a.ogrod is not None:
        opisy_ogrod(a.ogrod)
    if a.lista:
        lista(a.osob, a.powt, a.cykle, a.pelne, a.losowo, a.rundy)
        return
    if not a.katalog:
        sys.exit("Give the session directory (or --lista).")
    if a.krotki:
        a.protokol = "krotki"
    if not os.path.isdir(a.katalog):
        sys.exit("Directory not found: " + a.katalog)
    if a.losowo and a.protokol == "g3":
        print("Note: g3 - KUCNIJ/WSTAN alternate anyway, --losowo changes nothing.")
    elif a.losowo and a.protokol not in Z_LOSOWANIEM:
        print("Note: --losowo works only for {} - ignored here.".format(", ".join(Z_LOSOWANIEM)))
    if a.losowo and a.protokol == "b" and a.osob < 2:
        print("Note: b with --osob 1 has nothing to interleave.")

    ziarno = a.ziarno if a.ziarno is not None else random.randrange(100000)
    rng = random.Random(ziarno)
    kroki = rozwin(pobierz(a.protokol, a.osob, a.powt, a.cykle, a.pelne, a.losowo, rng, a.rundy))
    if a.od:
        idx = [i for i, k in enumerate(kroki) if k[0] == a.od]
        if not idx:
            etapy = []
            for k in kroki:
                if k[0] not in etapy:
                    etapy.append(k[0])
            sys.exit("No stage '{}'. Stages: {}".format(a.od, ", ".join(etapy)))
        kroki = kroki[idx[0]:]

    test = a.szybko != 1
    p_zd, p_fz, p_pr = pliki(a.katalog, test)
    z_rytmem = any(k[4] for k in kroki)
    calosc = sum(k[3] for k in kroki)

    with open(p_pr, "w") as fh:
        fh.write("protocol: {}  ({})\n".format(a.protokol, OPIS_PROT[a.protokol]))
        fh.write("parameters: osob={} powt={} rundy={} cykle={} pelne={} losowo={} ziarno={} ogrod={} "
                 "od={} szybko={} zapowiedz={}\n"
                 .format(a.osob, a.powt, a.rundy, a.cykle, a.pelne, a.losowo, ziarno, a.ogrod,
                         a.od, a.szybko, a.zapowiedz))
        fh.write("pilot.py version: 2.5\n")
        fh.write("start (UTC): {}\n".format(fmt(teraz())))
        fh.write("protocol duration: {:.1f} min\n\nsteps (stage, rep, state, s, rhythm):\n".format(calosc / 60))
        for k in kroki:
            fh.write("  {} {} {} {} {}\n".format(*k))
        fh.write("\nstate descriptions:\n")
        for st in sorted(set((k[0], k[2]) for k in kroki)):
            fh.write("  {:<12} {:<14} {}\n".format(st[0], st[1], opis(*st)))

    print("Protocol {}: {:.1f} min. Saved: {}".format(a.protokol, calosc / 60, p_zd))
    if a.losowo:
        print("SEED = {}  (resume: same command + --ziarno {} --od <stage>)".format(ziarno, ziarno))
    if a.ogrod is not None:
        print("GARDEN: background / rest {} m from the tripod, on the side opposite to the axis".format(a.ogrod))
    if a.protokol in ("a_zam1", "a_zam2"):
        print("!!! " + OPIS_PROT[a.protokol])
    if z_rytmem:
        print("Rhythm phases: {}".format(p_fz))
    print("First state: {}".format(opis(kroki[0][0], kroki[0][2])))
    print("Start in 10 s.\a")
    time.sleep(10 / a.szybko)

    fz = open(p_fz, "w", newline="") if z_rytmem else None
    wf = csv.writer(fz) if fz else None
    if wf:
        wf.writerow(["etap", "powt", "stan", "faza", "nr", "t_utc", "t_gps"])

    with open(p_zd, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["etap", "powt", "stan", "start_utc", "koniec_utc",
                    "start_gps", "koniec_gps"])

        def stan(krok_, nastepny):
            etap, powt, nazwa, sek, rytm = krok_
            print("\a\n>>> [{} {}] {}".format(etap, powt, opis(etap, nazwa)))
            t0 = teraz()
            plan = []
            if rytm:
                okres, fazy = rytm[0], rytm[1]
                nr0 = rytm[2] if len(rytm) > 2 else 1
                dl = float(okres) / len(fazy)
                k = 0
                while k * dl < sek - 1e-6:
                    plan.append((k * dl, "faza", (fazy[k % len(fazy)], k // len(fazy) + nr0)))
                    k += 1
            pre = min(a.zapowiedz, sek)
            if nastepny and not (cichy(krok_) and cichy(nastepny)):
                plan.append((sek - pre, "zapowiedz", None))
            plan.sort(key=lambda x: x[0])
            start = time.time()
            i = 0
            biez = nazwa
            while True:
                el = (time.time() - start) * a.szybko
                while i < len(plan) and plan[i][0] <= el:
                    _, typ, dane = plan[i]
                    if typ == "faza":
                        f, nr = dane
                        biez = "{} ({})".format(f, nr)
                        print("\a\n      ### {}".format(biez))
                        tf = teraz()
                        wf.writerow([etap, powt, nazwa, f, nr, fmt(tf), fmt(tf + G)])
                        fz.flush()
                    else:
                        print("\a\n   in {:.0f} s: {}".format(pre, opis(nastepny[0], nastepny[2])))
                    i += 1
                if el >= sek:
                    break
                print("\r   {:<30} remaining {:>4.0f} s ".format(biez, sek - el),
                      end="", flush=True)
                nast = plan[i][0] if i < len(plan) else sek
                time.sleep(max(0.0, min(0.1, (nast - el) / a.szybko)))
            print()
            t1 = teraz()
            w.writerow([etap, powt, nazwa, fmt(t0), fmt(t1), fmt(t0 + G), fmt(t1 + G)])
            fh.flush()

        try:
            for k, krok_ in enumerate(kroki):
                stan(krok_, kroki[k + 1] if k + 1 < len(kroki) else None)
        except KeyboardInterrupt:
            print("\nInterrupted - saved steps remain in the file. Resume: --od <stage>"
                  + (" --ziarno {}".format(ziarno) if a.losowo else ""))
        finally:
            if fz:
                fz.close()

    print("\a\nEND of protocol. File: {}".format(p_zd))


if __name__ == "__main__":
    main()