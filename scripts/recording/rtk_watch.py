import argparse
import base64
import datetime
import os
import socket
import statistics
import sys
import threading
import time
import urllib.parse

try:
    import serial
except ImportError:
    sys.exit("pyserial missing. Install: pip install pyserial --break-system-packages")

PORT = "/dev/serial0"
BAUD = 115200
GGA_INTERVAL = 10.0

QUALITY = {
    "0": "brak fixa",
    "1": "SPP (autonomiczny)",
    "2": "DGPS / SBAS",
    "3": "PPS",
    "4": "RTK FIXED",
    "5": "RTK FLOAT",
    "6": "dead reckoning",
}


def nmea_valid(line):
    try:
        s = line.decode("ascii")
    except UnicodeDecodeError:
        return False
    if not s.startswith("$") or "*" not in s:
        return False
    body, _, ck = s[1:].partition("*")
    calc = 0
    for ch in body:
        calc ^= ord(ch)
    try:
        return calc == int(ck[:2], 16)
    except ValueError:
        return False


def parse_gga(s):
    body = s[1:].partition("*")[0]
    f = body.split(",")
    if len(f) < 15 or not f[0].endswith("GGA"):
        return None
    return {
        "utc": f[1],
        "lat": f[2], "ns": f[3],
        "lon": f[4], "ew": f[5],
        "quality": f[6],
        "numsv": f[7],
        "hdop": f[8],
        "alt": f[9],
        "sep": f[11],
        "age": f[13],
        "statid": f[14],
    }


class NtripClient(threading.Thread):

    def __init__(self, url, ser, ser_lock, log):
        super().__init__(daemon=True)
        u = urllib.parse.urlparse(url)
        self.host = u.hostname
        self.port = u.port or 2101
        self.mount = u.path.lstrip("/")
        self.user = urllib.parse.unquote(u.username or "")
        self.password = urllib.parse.unquote(u.password or "")
        self.ser = ser
        self.ser_lock = ser_lock
        self.log = log

        self.stop_flag = threading.Event()
        self.bytes_in = 0
        self.reconnects = 0
        self.connected = False
        self.last_error = ""
        self.gga_to_send = None
        self.gga_sent = 0

    def _header(self):
        cred = base64.b64encode(
            "{}:{}".format(self.user, self.password).encode("ascii")).decode("ascii")
        return (
            "GET /{} HTTP/1.1\r\n"
            "Host: {}:{}\r\n"
            "Ntrip-Version: Ntrip/2.0\r\n"
            "User-Agent: NTRIP rtk_watch/2.0\r\n"
            "Authorization: Basic {}\r\n"
            "Connection: close\r\n"
            "\r\n"
        ).format(self.mount, self.host, self.port, cred).encode("ascii")

    def _connect(self):
        s = socket.create_connection((self.host, self.port), timeout=10)
        s.sendall(self._header())

        buf = b""
        s.settimeout(10)
        while b"\r\n\r\n" not in buf and b"\n\n" not in buf:
            chunk = s.recv(1024)
            if not chunk:
                raise IOError("caster zamknal polaczenie w trakcie naglowka")
            buf += chunk
            if len(buf) > 8192:
                raise IOError("naglowek nienaturalnie dlugi")

        head, _, reszta = buf.partition(b"\r\n\r\n")
        if not reszta:
            head, _, reszta = buf.partition(b"\n\n")
        first = head.split(b"\r\n")[0].decode("ascii", "replace")

        if "200" not in first:
            raise IOError("caster odrzucil: {}".format(first))

        s.settimeout(30)
        return s, reszta

    def run(self):
        backoff = 2.0
        while not self.stop_flag.is_set():
            try:
                sock, reszta = self._connect()
                self.connected = True
                self.last_error = ""
                backoff = 2.0
                self.log("NTRIP: connected to {}:{}/{}".format(
                    self.host, self.port, self.mount))

                if reszta:
                    self._to_serial(reszta)

                t_w = time.time() + 5.0
                while self.gga_to_send is None and time.time() < t_w:
                    time.sleep(0.1)
                if self.gga_to_send:
                    sock.sendall(self.gga_to_send)
                    self.gga_sent += 1

                t_next_gga = time.time() + 2.0
                while not self.stop_flag.is_set():
                    try:
                        data = sock.recv(4096)
                    except socket.timeout:
                        raise IOError("30 s without data from the caster")
                    if not data:
                        raise IOError("caster rozlaczyl")
                    self._to_serial(data)

                    if time.time() >= t_next_gga and self.gga_to_send:
                        try:
                            sock.sendall(self.gga_to_send)
                            self.gga_sent += 1
                        except OSError:
                            pass
                        t_next_gga = time.time() + GGA_INTERVAL

                sock.close()

            except Exception as e:
                self.connected = False
                self.last_error = str(e)
                if self.stop_flag.is_set():
                    break
                self.reconnects += 1
                self.log("NTRIP: {} - retrying in {:.0f} s".format(e, backoff))
                self.stop_flag.wait(backoff)
                backoff = min(backoff * 2, 30.0)

    def _to_serial(self, data):
        with self.ser_lock:
            self.ser.write(data)
        self.bytes_in += len(data)

    def stop(self):
        self.stop_flag.set()


class Monitor:
    def __init__(self):
        self.buf = b""
        self.rows = []
        self.quality_hist = {}
        self.age_seen = False
        self.ages = []
        self.gga_count = 0
        self.bad_checksum = 0
        self.last_gga_raw = None
        self.t0 = time.time()

    def feed(self, chunk):
        self.buf += chunk
        while b"\r\n" in self.buf:
            line, _, self.buf = self.buf.partition(b"\r\n")
            cut = line.rfind(b"$")
            if cut < 0:
                continue
            line = line[cut:]
            if b"GGA" not in line:
                continue
            if not nmea_valid(line):
                self.bad_checksum += 1
                continue
            g = parse_gga(line.decode("ascii"))
            if not g:
                continue
            self.last_gga_raw = line + b"\r\n"
            self.gga_count += 1
            self.quality_hist[g["quality"]] = self.quality_hist.get(g["quality"], 0) + 1
            if g["age"]:
                self.age_seen = True
                try:
                    self.ages.append(float(g["age"]))
                except ValueError:
                    pass
            self.rows.append((time.time() - self.t0, g))
        if len(self.buf) > 65536:
            self.buf = self.buf[-8192:]

    def status(self):
        if not self.rows:
            return "brak GGA"
        _, g = self.rows[-1]
        return "q={} ({})  SV={}  HDOP={}  age={}  stacja={}".format(
            g["quality"], QUALITY.get(g["quality"], "?"),
            g["numsv"], g["hdop"],
            g["age"] if g["age"] else "-",
            g["statid"] if g["statid"] else "-")

    def czas_do(self, kod):
        for t, g in self.rows:
            if g["quality"] == kod:
                return t
        return None


def main():
    ap = argparse.ArgumentParser(description=(__doc__ or ""),
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("nazwa", help="session label, e.g. rtk-kra1 / control")
    ap.add_argument("-t", "--czas", type=int, default=1800,
                    help="recording time in seconds (default 1800)")
    ap.add_argument("-o", "--katalog", default=os.path.expanduser("~/sesje"),
                    help="parent directory for the results")
    ap.add_argument("--ntrip", default="",
                    help="ntrip://LOGIN:HASLO@host:port/MOUNTPOINT")
    ap.add_argument("--bez-korekt", action="store_true",
                    help="control run: does not connect to the caster")
    ap.add_argument("--port", default=PORT)
    ap.add_argument("--baud", type=int, default=BAUD)
    ap.add_argument("--uwaga", default="", help="note for session.log")
    args = ap.parse_args()

    if not args.bez_korekt and not args.ntrip:
        sys.exit("Give --ntrip or --bez-korekt.")

    t0_utc = datetime.datetime.now(datetime.timezone.utc)
    stamp = t0_utc.strftime("%Y%m%d_%H%M%S")
    outdir = os.path.join(args.katalog, "{}_{}".format(stamp, args.nazwa))
    os.makedirs(outdir, exist_ok=True)
    raw_path = os.path.join(outdir, "raw.bin")
    csv_path = os.path.join(outdir, "gga.csv")
    log_path = os.path.join(outdir, "session.log")

    logfile = open(log_path, "w", encoding="utf-8")

    def log(msg):
        print(msg)
        logfile.write(msg + "\n")
        logfile.flush()

    if args.ntrip:
        u = urllib.parse.urlparse(args.ntrip)
        zrodlo = "{}:{}{}  (uzytkownik {})".format(
            u.hostname, u.port or 2101, u.path, u.username or "?")
    else:
        zrodlo = "NONE - control run"

    log("=" * 62)
    log("RTK WATCH v2: {}".format(args.nazwa))
    log("start UTC : {}".format(t0_utc.strftime("%Y-%m-%d %H:%M:%S")))
    log("duration  : {} s".format(args.czas))
    log("port      : {} @ {} baud".format(args.port, args.baud))
    log("corrections: {}".format(zrodlo))
    log("directory : {}".format(outdir))
    if args.uwaga:
        log("note      : {}".format(args.uwaga))
    log("=" * 62)

    try:
        ser = serial.Serial(args.port, args.baud, timeout=0.2)
    except serial.SerialException as e:
        log("ERROR: cannot open the port: {}".format(e))
        log("Check whether str2str or another session is still running.")
        logfile.close()
        sys.exit(1)

    ser_lock = threading.Lock()
    klient = None
    if not args.bez_korekt:
        klient = NtripClient(args.ntrip, ser, ser_lock, log)
        klient.start()

    log("\nRecording... Ctrl+C stops and closes the files.\n")
    mon = Monitor()
    progi = [
        ("korekty docieraja", lambda: mon.age_seen),
        ("RTK Float (q=5)", lambda: "5" in mon.quality_hist),
        ("RTK Fixed (q=4)", lambda: "4" in mon.quality_hist),
    ]
    osiagniete = {}
    total = 0
    t_start = time.time()
    t_next_status = t_start + 5.0
    przerwane = False

    try:
        with open(raw_path, "wb") as raw:
            while time.time() - t_start < args.czas:
                with ser_lock:
                    try:
                        chunk = ser.read(4096)
                    except serial.SerialException as e:
                        log("READ ERROR: {}".format(e))
                        break
                if chunk:
                    raw.write(chunk)
                    total += len(chunk)
                    mon.feed(chunk)
                    if klient and mon.last_gga_raw:
                        klient.gga_to_send = mon.last_gga_raw

                now = time.time()
                for nazwa, warunek in progi:
                    if nazwa not in osiagniete and warunek():
                        osiagniete[nazwa] = now - t_start
                        print("  >>> {} after {:.0f} s".format(nazwa, osiagniete[nazwa]))

                if now >= t_next_status:
                    el = int(now - t_start)
                    if klient:
                        ntrip_txt = "  |  NTRIP {:.0f} kB{}".format(
                            klient.bytes_in / 1024.0,
                            "" if klient.connected else " [ROZLACZONY]")
                    else:
                        ntrip_txt = ""
                    print("  [{:>5}s / {}s]  {:>7.1f} kB  {}{}".format(
                        el, args.czas, total / 1024.0, mon.status(), ntrip_txt))
                    t_next_status = now + 5.0
                    raw.flush()
    except KeyboardInterrupt:
        przerwane = True
        print("\n  ^C - closing the files...")
    finally:
        if klient:
            klient.stop()
            klient.join(timeout=3)
        ser.close()

    trwanie = time.time() - t_start

    with open(csv_path, "w", encoding="utf-8") as f:
        f.write("t_rel_s,utc,quality,numsv,hdop,age_s,stacja,lat,ns,lon,ew,alt_m\n")
        for t, g in mon.rows:
            f.write("{:.1f},{},{},{},{},{},{},{},{},{},{},{}\n".format(
                t, g["utc"], g["quality"], g["numsv"], g["hdop"],
                g["age"], g["statid"], g["lat"], g["ns"], g["lon"], g["ew"], g["alt"]))

    t_end_utc = datetime.datetime.now(datetime.timezone.utc)

    log("\n" + "=" * 62)
    log("END {}".format("(interrupted manually)" if przerwane else "(auto-stop)"))
    log("end UTC       : {}".format(t_end_utc.strftime("%Y-%m-%d %H:%M:%S")))
    log("duration       : {:.1f} s".format(trwanie))
    log("from module    : {} B ({:.2f} MB)".format(total, total / 1048576.0))
    if klient:
        log("corrections    : {} B ({:.1f} kB), {:.0f} B/s".format(
            klient.bytes_in, klient.bytes_in / 1024.0,
            klient.bytes_in / trwanie if trwanie else 0))
        log("disconnects    : {}".format(klient.reconnects))
        log("GGA to caster  : {}".format(klient.gga_sent))
        if klient.last_error:
            log("last error     : {}".format(klient.last_error))
    log("GGA sentences : {}".format(mon.gga_count))
    log("bad checksum  : {}".format(mon.bad_checksum))

    if mon.quality_hist:
        log("\nquality distribution:")
        for k in sorted(mon.quality_hist):
            log("   {:<22} {:>6}  ({:.1f}%)".format(
                QUALITY.get(k, "kod " + k),
                mon.quality_hist[k],
                100.0 * mon.quality_hist[k] / mon.gga_count))

    if mon.ages:
        log("\nage of differential:")
        log("   median {:.1f} s, min {:.1f} s, max {:.1f} s, samples {}".format(
            statistics.median(mon.ages), min(mon.ages), max(mon.ages), len(mon.ages)))
    else:
        log("\nage of differential: EMPTY in all sentences")
        if klient and klient.bytes_in > 0:
            log("   Corrections arrived from the caster, but the module did not use them.")
            log("   Suspicion: RTCM format or no common satellites.")
        else:
            log("   Corrections never reached the module.")

    log("\nGATE B METRICS:")
    for nazwa, _ in progi:
        if nazwa in osiagniete:
            log("   [OK]  {:<22} after {:.0f} s".format(nazwa, osiagniete[nazwa]))
        else:
            log("   [ -]  {:<22} not reached".format(nazwa))

    t_float = mon.czas_do("5")
    t_fixed = mon.czas_do("4")
    if t_float is not None:
        log("\n   time to first Float : {:.0f} s".format(t_float))
    if t_fixed is not None:
        log("   time to first Fixed : {:.0f} s".format(t_fixed))
        log("   share of Fixed epochs   : {:.1f}%".format(
            100.0 * mon.quality_hist.get("4", 0) / mon.gga_count))

    log("=" * 62)
    logfile.close()
    print("\nResult: {}".format(outdir))


if __name__ == "__main__":
    main()
