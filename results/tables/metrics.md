# Metrics (mean [95 % bootstrap CI] over 200 test windows)

### geom / T1  (best baseline on validation: MaxElev(D=5))

| Policy | Reward | HO/h | forced HO/h | Outage s/h | Mean Mbit/s | p5 Mbit/s | SNR dB | Doppler jump kHz |
|---|---|---|---|---|---|---|---|---|
| Optimum | 509.0 [508.4, 509.7] | 75.1 [74.1, 76.1] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 128.8 [128.7, 129.0] | 122.4 [122.1, 122.7] | 15.7 | 30.8 |
| MaxElev(D=5) | 504.2 [503.7, 504.8] | 109.1 [107.2, 111.1] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 128.3 [128.2, 128.5] | 121.7 [121.3, 122.0] | 15.7 | 21.7 |
| A3(off=1,TTT=2) | 497.2 [496.5, 497.8] | 117.1 [114.5, 120.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 126.7 [126.6, 126.9] | 118.0 [117.7, 118.3] | 15.5 | 21.1 |
| MaxRemTime(thr=3) | 432.8 [431.9, 433.8] | 23.7 [23.5, 23.9] | 23.7 [23.5, 23.9] | 0.0 [0.0, 0.0] | 108.7 [108.5, 108.9] | 78.2 [78.1, 78.4] | 13.5 | 56.6 |
| StayUntilLost | 423.3 [422.4, 424.2] | 27.2 [26.8, 27.6] | 27.2 [26.8, 27.6] | 0.0 [0.0, 0.0] | 106.4 [106.2, 106.6] | 78.0 [77.9, 78.1] | 13.3 | 40.4 |
| RL (MaskablePPO, 5 seeds) | 506.4 [505.8, 507.0] | 87.1 [86.1, 88.1] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 128.4 [128.3, 128.6] | 121.7 [121.4, 122.0] | 15.7 | 27.4 |

RL − best baseline reward per episode: +2.21 [+2.04, +2.37] (paired bootstrap); gap closed 46 % [43, 48]; RL seed rewards 506.4 ± 0.3 (sd over seeds)


### geom / T2_Baltimore  (best baseline on validation: MaxElev(D=5))

| Policy | Reward | HO/h | forced HO/h | Outage s/h | Mean Mbit/s | p5 Mbit/s | SNR dB | Doppler jump kHz |
|---|---|---|---|---|---|---|---|---|
| Optimum | 511.5 [511.1, 511.8] | 83.7 [82.8, 84.5] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 129.6 [129.5, 129.7] | 124.4 [124.3, 124.5] | 15.8 | 28.3 |
| MaxElev(D=5) | 503.1 [502.8, 503.4] | 149.6 [147.3, 151.8] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 128.9 [128.8, 129.0] | 123.6 [123.4, 123.8] | 15.7 | 16.1 |
| A3(off=1,TTT=2) | 497.1 [496.6, 497.5] | 148.7 [146.1, 151.2] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 127.4 [127.3, 127.4] | 120.4 [120.3, 120.6] | 15.6 | 17.4 |
| MaxRemTime(thr=3) | 431.2 [430.5, 432.0] | 23.9 [23.9, 24.0] | 23.9 [23.9, 24.0] | 0.0 [0.0, 0.0] | 108.3 [108.1, 108.5] | 77.3 [77.1, 77.4] | 13.5 | 53.6 |
| StayUntilLost | 421.8 [420.9, 422.7] | 26.4 [26.0, 26.9] | 26.4 [26.0, 26.9] | 0.0 [0.0, 0.0] | 106.0 [105.8, 106.2] | 77.5 [77.4, 77.6] | 13.2 | 40.3 |
| RL (MaskablePPO, 5 seeds) | 507.2 [506.8, 507.5] | 105.3 [104.4, 106.1] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 129.0 [128.9, 129.1] | 123.5 [123.3, 123.6] | 15.7 | 23.0 |

RL − best baseline reward per episode: +4.06 [+3.88, +4.23] (paired bootstrap); gap closed 49 % [47, 50]; RL seed rewards 507.2 ± 0.3 (sd over seeds)


### geom / T2_Chattogram  (best baseline on validation: MaxElev(D=5))

| Policy | Reward | HO/h | forced HO/h | Outage s/h | Mean Mbit/s | p5 Mbit/s | SNR dB | Doppler jump kHz |
|---|---|---|---|---|---|---|---|---|
| Optimum | 508.2 [507.5, 508.8] | 75.9 [75.0, 76.8] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 128.6 [128.5, 128.8] | 121.7 [121.3, 122.0] | 15.7 | 30.4 |
| MaxElev(D=5) | 503.4 [502.9, 503.9] | 106.0 [104.2, 107.8] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 128.1 [127.9, 128.2] | 120.5 [120.2, 120.8] | 15.6 | 22.2 |
| A3(off=1,TTT=2) | 496.0 [495.3, 496.7] | 119.7 [117.0, 122.3] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 126.5 [126.3, 126.7] | 117.3 [117.0, 117.7] | 15.5 | 20.8 |
| MaxRemTime(thr=3) | 431.4 [430.5, 432.3] | 23.5 [23.3, 23.7] | 23.5 [23.3, 23.7] | 0.0 [0.0, 0.0] | 108.3 [108.1, 108.6] | 78.1 [77.9, 78.2] | 13.5 | 56.7 |
| StayUntilLost | 422.7 [421.7, 423.7] | 27.3 [26.9, 27.7] | 27.3 [26.9, 27.7] | 0.0 [0.0, 0.0] | 106.3 [106.0, 106.5] | 78.0 [77.8, 78.1] | 13.2 | 40.2 |
| RL (MaskablePPO, 5 seeds) | 505.0 [504.4, 505.6] | 88.4 [87.3, 89.4] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 128.1 [127.9, 128.3] | 120.6 [120.3, 120.9] | 15.6 | 26.9 |

RL − best baseline reward per episode: +1.65 [+1.48, +1.83] (paired bootstrap); gap closed 34 % [32, 37]; RL seed rewards 505.0 ± 0.3 (sd over seeds)


### geom / T3  (best baseline on validation: MaxElev(D=5))

| Policy | Reward | HO/h | forced HO/h | Outage s/h | Mean Mbit/s | p5 Mbit/s | SNR dB | Doppler jump kHz |
|---|---|---|---|---|---|---|---|---|
| Optimum | 510.0 [509.5, 510.5] | 75.7 [74.7, 76.7] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 129.1 [128.9, 129.2] | 122.8 [122.5, 123.0] | 15.7 | 30.6 |
| MaxElev(D=5) | 504.6 [504.2, 505.1] | 111.5 [109.6, 113.5] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 128.5 [128.3, 128.6] | 121.8 [121.5, 122.1] | 15.7 | 21.3 |
| A3(off=1,TTT=2) | 497.5 [497.0, 498.1] | 120.1 [117.5, 122.7] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 126.9 [126.7, 127.0] | 118.5 [118.2, 118.7] | 15.5 | 20.9 |
| MaxRemTime(thr=3) | 432.7 [431.8, 433.7] | 23.5 [23.2, 23.7] | 23.5 [23.2, 23.7] | 0.0 [0.0, 0.0] | 108.7 [108.4, 108.9] | 78.1 [77.9, 78.2] | 13.5 | 57.2 |
| StayUntilLost | 422.4 [421.5, 423.4] | 27.0 [26.6, 27.4] | 27.0 [26.6, 27.4] | 0.0 [0.0, 0.0] | 106.2 [105.9, 106.4] | 77.8 [77.7, 78.0] | 13.2 | 39.7 |
| RL (MaskablePPO, 5 seeds) | 506.8 [506.3, 507.3] | 87.6 [86.6, 88.6] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 128.5 [128.4, 128.7] | 121.7 [121.5, 122.0] | 15.7 | 27.2 |

RL − best baseline reward per episode: +2.17 [+1.99, +2.34] (paired bootstrap); gap closed 41 % [38, 43]; RL seed rewards 506.8 ± 0.2 (sd over seeds)


### load / T1  (best baseline on validation: MaxEffThr(m=0.3))

| Policy | Reward | HO/h | forced HO/h | Outage s/h | Mean Mbit/s | p5 Mbit/s | SNR dB | Doppler jump kHz |
|---|---|---|---|---|---|---|---|---|
| Optimum | 373.6 [371.2, 376.0] | 56.5 [55.2, 57.9] | 0.1 [0.0, 0.2] | 0.0 [0.0, 0.0] | 94.6 [94.0, 95.2] | 78.9 [78.2, 79.5] | 14.4 | 34.5 |
| MaxEffThr(m=0.3) | 353.6 [350.8, 356.4] | 126.7 [122.0, 131.6] | 0.2 [0.1, 0.4] | 0.0 [0.0, 0.0] | 91.0 [90.4, 91.7] | 70.7 [69.9, 71.5] | 14.8 | 23.2 |
| MaxElev(D=10) | 249.5 [246.2, 252.7] | 92.5 [90.7, 94.3] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 64.3 [63.5, 65.1] | 25.3 [23.9, 26.6] | 15.6 | 24.9 |
| A3(off=1,TTT=2) | 242.9 [239.7, 246.2] | 118.8 [116.3, 121.4] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 63.2 [62.4, 64.0] | 24.9 [23.6, 26.2] | 15.5 | 21.0 |
| MaxRemTime(thr=0) | 214.9 [210.1, 219.8] | 23.7 [23.5, 23.9] | 23.7 [23.5, 23.9] | 0.0 [0.0, 0.0] | 54.2 [53.0, 55.5] | 24.4 [23.0, 25.7] | 13.5 | 56.6 |
| StayUntilLost | 212.1 [207.8, 216.8] | 27.2 [26.8, 27.6] | 27.2 [26.8, 27.6] | 0.0 [0.0, 0.0] | 53.6 [52.5, 54.8] | 23.2 [21.9, 24.5] | 13.3 | 40.4 |
| RL (MaskablePPO, 5 seeds) | 353.1 [350.1, 355.9] | 91.6 [87.7, 97.0] | 0.1 [0.1, 0.2] | 0.0 [0.0, 0.0] | 90.2 [89.5, 90.8] | 68.8 [68.0, 69.6] | 14.8 | 26.7 |

RL − best baseline reward per episode: -0.52 [-1.32, +0.18] (paired bootstrap); gap closed -3 % [-7, 1]; RL seed rewards 353.1 ± 1.0 (sd over seeds)


### load / T2_Baltimore  (best baseline on validation: MaxEffThr(m=0.3))

| Policy | Reward | HO/h | forced HO/h | Outage s/h | Mean Mbit/s | p5 Mbit/s | SNR dB | Doppler jump kHz |
|---|---|---|---|---|---|---|---|---|
| Optimum | 393.9 [392.3, 395.5] | 63.5 [62.2, 64.8] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 99.8 [99.4, 100.2] | 86.1 [85.6, 86.5] | 14.6 | 31.6 |
| MaxEffThr(m=0.3) | 366.5 [364.2, 368.9] | 129.1 [124.8, 133.3] | 0.0 [0.0, 0.1] | 0.0 [0.0, 0.0] | 94.3 [93.8, 94.9] | 73.7 [72.9, 74.4] | 15.0 | 20.5 |
| MaxElev(D=10) | 248.1 [245.1, 251.0] | 118.0 [116.7, 119.2] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 64.5 [63.7, 65.2] | 24.3 [23.2, 25.5] | 15.7 | 19.8 |
| A3(off=1,TTT=2) | 240.8 [237.4, 244.3] | 149.2 [146.5, 151.9] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 63.3 [62.5, 64.2] | 24.4 [23.2, 25.6] | 15.6 | 17.1 |
| MaxRemTime(thr=0) | 213.6 [208.5, 218.8] | 23.9 [23.9, 24.0] | 23.9 [23.9, 24.0] | 0.0 [0.0, 0.0] | 53.9 [52.6, 55.2] | 24.1 [22.7, 25.5] | 13.5 | 53.6 |
| StayUntilLost | 212.3 [208.0, 216.9] | 26.4 [26.0, 26.9] | 26.4 [26.0, 26.9] | 0.0 [0.0, 0.0] | 53.6 [52.6, 54.8] | 23.7 [22.3, 25.0] | 13.2 | 40.3 |
| RL (MaskablePPO, 5 seeds) | 365.5 [363.2, 367.8] | 95.5 [93.6, 97.5] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 93.4 [92.8, 93.9] | 71.6 [70.8, 72.3] | 15.1 | 24.3 |

RL − best baseline reward per episode: -0.99 [-1.54, -0.45] (paired bootstrap); gap closed -4 % [-6, -2]; RL seed rewards 365.5 ± 1.0 (sd over seeds)


### load / T2_Chattogram  (best baseline on validation: MaxEffThr(m=0.3))

| Policy | Reward | HO/h | forced HO/h | Outage s/h | Mean Mbit/s | p5 Mbit/s | SNR dB | Doppler jump kHz |
|---|---|---|---|---|---|---|---|---|
| Optimum | 372.4 [370.0, 374.8] | 57.7 [56.3, 59.0] | 0.1 [0.0, 0.2] | 0.0 [0.0, 0.0] | 94.3 [93.7, 94.9] | 78.5 [77.8, 79.2] | 14.4 | 33.8 |
| MaxEffThr(m=0.3) | 352.3 [349.4, 355.3] | 128.9 [124.5, 133.4] | 0.2 [0.1, 0.4] | 0.0 [0.0, 0.0] | 90.8 [90.1, 91.4] | 69.7 [68.8, 70.6] | 14.8 | 23.1 |
| MaxElev(D=10) | 248.8 [245.4, 252.4] | 90.3 [89.1, 91.6] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 64.1 [63.2, 65.0] | 25.5 [24.2, 26.9] | 15.6 | 25.3 |
| A3(off=1,TTT=2) | 243.7 [240.5, 247.0] | 120.9 [118.3, 123.6] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 63.5 [62.6, 64.3] | 25.9 [24.6, 27.2] | 15.5 | 20.6 |
| MaxRemTime(thr=0) | 213.9 [208.7, 219.0] | 23.5 [23.3, 23.7] | 23.5 [23.3, 23.7] | 0.0 [0.0, 0.0] | 54.0 [52.7, 55.2] | 24.8 [23.4, 26.2] | 13.5 | 56.7 |
| StayUntilLost | 212.1 [207.5, 217.0] | 27.3 [26.9, 27.7] | 27.3 [26.9, 27.7] | 0.0 [0.0, 0.0] | 53.6 [52.5, 54.8] | 23.8 [22.3, 25.3] | 13.2 | 40.2 |
| RL (MaskablePPO, 5 seeds) | 351.8 [349.1, 354.6] | 90.1 [88.1, 92.1] | 0.2 [0.1, 0.3] | 0.0 [0.0, 0.0] | 89.8 [89.2, 90.5] | 67.6 [66.7, 68.5] | 14.8 | 26.7 |

RL − best baseline reward per episode: -0.49 [-0.97, -0.03] (paired bootstrap); gap closed -2 % [-5, -0]; RL seed rewards 351.8 ± 0.7 (sd over seeds)


### load / T3  (best baseline on validation: MaxEffThr(m=0.3))

| Policy | Reward | HO/h | forced HO/h | Outage s/h | Mean Mbit/s | p5 Mbit/s | SNR dB | Doppler jump kHz |
|---|---|---|---|---|---|---|---|---|
| Optimum | 374.3 [372.1, 376.4] | 57.7 [56.4, 59.0] | 0.1 [0.0, 0.1] | 0.0 [0.0, 0.0] | 94.8 [94.2, 95.3] | 79.0 [78.4, 79.6] | 14.4 | 33.8 |
| MaxEffThr(m=0.3) | 355.0 [352.4, 357.5] | 124.5 [120.2, 128.8] | 0.2 [0.1, 0.4] | 0.0 [0.0, 0.0] | 91.3 [90.7, 91.9] | 70.7 [69.9, 71.4] | 14.8 | 23.0 |
| MaxElev(D=10) | 248.6 [245.1, 252.2] | 94.2 [92.7, 95.7] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 64.1 [63.2, 65.0] | 25.2 [23.9, 26.4] | 15.6 | 24.4 |
| A3(off=1,TTT=2) | 245.4 [241.9, 248.8] | 120.8 [118.5, 123.2] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 63.9 [63.0, 64.7] | 25.0 [23.9, 26.3] | 15.5 | 20.6 |
| MaxRemTime(thr=0) | 219.3 [214.2, 224.5] | 23.5 [23.2, 23.7] | 23.5 [23.2, 23.7] | 0.0 [0.0, 0.0] | 55.3 [54.0, 56.6] | 24.4 [23.0, 25.8] | 13.5 | 57.2 |
| StayUntilLost | 212.0 [207.1, 216.9] | 27.0 [26.6, 27.4] | 27.0 [26.6, 27.4] | 0.0 [0.0, 0.0] | 53.6 [52.3, 54.8] | 23.3 [21.9, 24.6] | 13.2 | 39.7 |
| RL (MaskablePPO, 5 seeds) | 353.8 [351.2, 356.4] | 91.1 [89.1, 93.3] | 0.1 [0.1, 0.2] | 0.0 [0.0, 0.0] | 90.4 [89.7, 91.0] | 68.5 [67.7, 69.4] | 14.8 | 26.4 |

RL − best baseline reward per episode: -1.14 [-1.73, -0.55] (paired bootstrap); gap closed -6 % [-9, -3]; RL seed rewards 353.8 ± 0.6 (sd over seeds)


### load_eirp-3dB / T1  (best baseline on validation: MaxEffThr(m=0.3))

| Policy | Reward | HO/h | forced HO/h | Outage s/h | Mean Mbit/s | p5 Mbit/s | SNR dB | Doppler jump kHz |
|---|---|---|---|---|---|---|---|---|
| Optimum | 286.3 [284.3, 288.4] | 56.5 [55.3, 57.7] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 72.8 [72.3, 73.3] | 59.6 [59.1, 60.2] | 11.6 | 34.8 |
| MaxEffThr(m=0.3) | 267.7 [265.2, 270.1] | 168.0 [161.8, 174.3] | 0.1 [0.0, 0.1] | 0.0 [0.0, 0.0] | 70.4 [69.9, 71.0] | 54.0 [53.4, 54.6] | 11.9 | 21.4 |
| MaxElev(D=10) | 193.8 [191.2, 196.4] | 92.5 [90.7, 94.3] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 50.4 [49.7, 51.0] | 19.8 [18.7, 20.8] | 12.6 | 24.9 |
| A3(off=1,TTT=2) | 187.8 [185.3, 190.4] | 118.8 [116.3, 121.4] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 49.4 [48.8, 50.1] | 19.4 [18.4, 20.5] | 12.5 | 21.0 |
| MaxRemTime(thr=0) | 162.5 [158.9, 166.3] | 23.7 [23.5, 23.9] | 23.7 [23.5, 23.9] | 0.0 [0.0, 0.0] | 41.1 [40.2, 42.1] | 17.7 [16.7, 18.6] | 10.5 | 56.6 |
| StayUntilLost | 159.5 [156.3, 163.0] | 27.2 [26.8, 27.6] | 27.2 [26.8, 27.6] | 0.0 [0.0, 0.0] | 40.4 [39.6, 41.3] | 16.9 [16.0, 17.8] | 10.3 | 40.4 |
| RL (MaskablePPO, 5 seeds) | 271.5 [269.2, 273.7] | 93.6 [91.3, 96.0] | 0.1 [0.1, 0.2] | 0.0 [0.0, 0.0] | 69.8 [69.3, 70.3] | 52.8 [52.2, 53.4] | 11.8 | 26.2 |

RL − best baseline reward per episode: +3.74 [+3.20, +4.32] (paired bootstrap); gap closed 20 % [17, 23]; RL seed rewards 271.5 ± 0.7 (sd over seeds)


### load_eirp-3dB / T2_Baltimore  (best baseline on validation: MaxEffThr(m=0.3))

| Policy | Reward | HO/h | forced HO/h | Outage s/h | Mean Mbit/s | p5 Mbit/s | SNR dB | Doppler jump kHz |
|---|---|---|---|---|---|---|---|---|
| Optimum | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| MaxEffThr(m=0.3) | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| MaxElev(D=10) | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| A3(off=1,TTT=2) | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| MaxRemTime(thr=0) | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| StayUntilLost | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |

### load_eirp-3dB / T2_Chattogram  (best baseline on validation: MaxEffThr(m=0.3))

| Policy | Reward | HO/h | forced HO/h | Outage s/h | Mean Mbit/s | p5 Mbit/s | SNR dB | Doppler jump kHz |
|---|---|---|---|---|---|---|---|---|
| Optimum | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| MaxEffThr(m=0.3) | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| MaxElev(D=10) | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| A3(off=1,TTT=2) | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| MaxRemTime(thr=0) | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| StayUntilLost | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |

### load_eirp-3dB / T3  (best baseline on validation: MaxEffThr(m=0.3))

| Policy | Reward | HO/h | forced HO/h | Outage s/h | Mean Mbit/s | p5 Mbit/s | SNR dB | Doppler jump kHz |
|---|---|---|---|---|---|---|---|---|
| Optimum | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| MaxEffThr(m=0.3) | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| MaxElev(D=10) | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| A3(off=1,TTT=2) | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| MaxRemTime(thr=0) | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |
| StayUntilLost | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan [nan, nan] | nan | nan |