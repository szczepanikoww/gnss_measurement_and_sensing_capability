#!/bin/bash
set -e
CODE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(dirname "$(dirname "$CODE")")"
cd "${INZ_ROOT:-$REPO}/dane/malina_0211"
R=${RNX2RTKP:-rnx2rtkp}
command -v "$R" >/dev/null || { echo "Brak rnx2rtkp ($R) - ustaw RNX2RTKP"; exit 1; }
CONF="$REPO/measurement_accuracy/config"
OUT="${GNSS_RESULTS:-$REPO/results/script_outputs}/rtklib_0310"; mkdir -p "$OUT"
S=sesje/20261003_185554_rown-vrs-pixel-statyw
B=order_7/V114276S.26o

echo "$(date +%T) PPK LC29H 03.10 ..."
$R -k $CONF/ppk_lc29h.conf -f 3 -sys G,R,E,C -o $OUT/ppk_f9p_251.pos $S/raw_f3_251.obs $B $(echo order_7/*.26[nglc]) 2>/dev/null
for m in 35 40; do
  echo "$(date +%T) SPP Pixel maska $m ..."
  $R -k $CONF/spp_snr$m.conf -p 0 -sys G,R,E,C -o $OUT/spp${m}_0310.pos $S/pixel/pixel_0310.obs $(echo order_7/*.26[cgjln]) 2>/dev/null
done
rm -f $OUT/ppk_f9p_251_events.pos $OUT/spp35_0310_events.pos $OUT/spp40_0310_events.pos

for f in $OUT/ppk_f9p_251.pos $OUT/spp35_0310.pos $OUT/spp40_0310.pos; do
  grep -m1 "program" $f
  awk -v f=$f '!/^%/{n++; q[$6]++} END{printf "%s: %d epok", f, n; for(k in q) printf ", Q%s %.1f%%", k, 100*q[k]/n; print ""}' $f
done
