"""python test_synthetic.py  -- 80 утгыг зохиомол зураг дээр шалгана."""
from neural import E12
from resistor_codes import value_to_colors
from resistor_vision import analyse
import synth

values = [round(b * d, 4) for d in (.1, 1, 10, 100, 1e3, 1e4, 1e5) for b in E12][:80]
for L in (260, 130):
    ok = wrong = unknown = 0
    for seed in range(3):
        for i in range(0, 80, 16):
            chunk = values[i:i + 16]
            img = synth.scene([value_to_colors(v) for v in chunk], seed=seed * 100 + i, L=L)
            _, res = analyse(img)
            got = [r["value"] for r in res if r["status"] == "ok"]
            pool = list(chunk)
            for v in got:
                if v in pool:
                    pool.remove(v)
                    ok += 1
                else:
                    wrong += 1
            unknown += len(res) - len(got)
    print(f"биеийн урт {L}px: зөв {ok}/240, буруу {wrong}, танигдаагүй {unknown}")
