#!/bin/bash
CODE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(dirname "$(dirname "$CODE")")"
INZ_ROOT="${INZ_ROOT:-$REPO}"
S="$INZ_ROOT/dane/malina_0211/sesje"
NAV=$(ls "$INZ_ROOT"/dane/malina_0211/order_8/*.26[ngclj])
CONF="$REPO/indoor_measurements/config"
OUT="${GNSS_RESULTS:-$REPO/results/script_outputs}/wyniki/cel2_wewnatrz/cel2_spp"; mkdir -p "$OUT"
D=2026/10/03
ODC="ref|20261003_185554_rown-vrs-pixel-statyw|gnss_log_2026_10_03_20_49_05.26o|19:01:13|19:54:25
pok_zamk|20261003_204656_b1_pokoj_zamk-otw|gnss_log_2026_10_03_22_46_41.26o|20:52:15|21:01:58
pok_otw|20261003_204656_b1_pokoj_zamk-otw|gnss_log_2026_10_03_22_46_41.26o|21:02:31|21:12:13
pok_kontr|20261003_204656_b1_pokoj_zamk-otw|gnss_log_2026_10_03_22_46_41.26o|21:12:44|21:17:15
glab|20261003_212346_b1_glab_domu|gnss_log_2026_10_03_23_23_22.26o|21:29:06|21:39:06
piw|20261003_214803_b1_piwnica|gnss_log_2026_10_03_23_45_09.26o|21:53:23|22:03:23"
echo "$ODC" | while IFS='|' read n kat pix t0 t1; do
  for dev in lc29h pixel; do
    if [ $dev = lc29h ]; then obs=$S/$kat/raw_f3_251.obs; snr=$CONF/spp_snr40.conf
    else obs=$S/$kat/pixel/$pix; snr=$CONF/spp_snr35.conf; fi
    for m in 10 20 30; do
      for w in bez snr; do
        if [ $w = bez ]; then k=$CONF/spp_bez.conf; else k=$snr; fi
        f=$OUT/${n}_${dev}_m${m}_${w}.pos
        rnx2rtkp -k $k -p 0 -m $m -sys G,R,E,C -ts $D $t0 -te $D $t1 -o $f $obs $NAV < /dev/null
        echo "$(date +%T) $(basename $f) $(grep -vc '^%' $f)"
      done
    done
  done
done
rm -f $OUT/*_events.pos
echo KONIEC
