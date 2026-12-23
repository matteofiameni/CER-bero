# Scala delle prove

Generato da `python3 -m cerarena.documenta` dal registro `registro/prove.jsonl`: non si modifica a mano. Punteggio = media sui mondi (obiettivo `robusto` se presente: 70% media, 30% peggior variante dei membri); Δ = variazione rispetto alla riga precedente della stessa tabella; «fuori» = quota di mondi fuori dall'intervallo plausibile.

Prove registrate: 1108. Versione `MAJOR.MINOR.PATCH`: MAJOR = regole del punteggio e catalogo di componenti, MINOR = generazione, PATCH = individuo.

## Versione 0.x.y — avvio: archetipi e prime ricerche, punteggio con tetto 2 per indicatore

Prove: 113.

| # | Versione | Strategia | Hash | Mondi | Punteggio | Δ | Vittorie | Insolv. | Fuori | Nota |
|---|---|---|---|---|---|---|---|---|---|---|
| 10 | 0.0.9 | casuale5 | 6a46fba | 60 | +0.826 |  | 48% | 0% | 0% | migliore della generazione 0, ricerca (train) |
| 22 | 0.1.5 | evo-4d4383ea32 | 4d4383e | 60 | +0.848 | +0.022 | 40% | 0% | 0% | migliore della generazione 1, ricerca (train) |
| 47 | 0.2.14 | casuale-g1-0 | 6d91082 | 60 | +0.867 | +0.019 | 35% | 0% | 0% | migliore della generazione 2, ricerca (train) |
| 49 | 0.3.0 | casuale-g1-0 | 6d91082 | 60 | +0.867 | +0.000 | 35% | 0% | 0% | migliore della generazione 3, ricerca (train) |
| 77 | 0.4.12 | evo-12183e7c7f | 12183e7 | 60 | +0.868 | +0.000 | 52% | 0% | 0% | migliore della generazione 4, ricerca (train) |
| 89 | 0.5.8 | evo-e1be0f620d | e1be0f6 | 60 | +0.888 | +0.020 | 48% | 0% | 0% | migliore della generazione 5, ricerca (train) |
| 97 | 0.6.0 | evo-e1be0f620d | e1be0f6 | 60 | +0.886 | -0.002 | 43% | 0% | 0% | validazione su mondi non usati nella ricerca |
| 98 | 0.6.1 | evo-12183e7c7f | 12183e7 | 60 | +0.851 | -0.035 | 28% | 0% | 0% | validazione su mondi non usati nella ricerca |
| 99 | 0.6.2 | casuale-g1-0 | 6d91082 | 60 | +0.803 | -0.048 | 28% | 3% | 0% | validazione su mondi non usati nella ricerca |
| 100 | 0.9.0 | ablazione: completo | e1be0f6 | 150 | +1.011 |  | 47% | 0% | 0% | ablazione del vincitore |
| 101 | 0.9.1 | ablazione: senza listino | 6460be4 | 150 | +0.784 | -0.227 | 7% | 0% | 0% | ablazione del vincitore |
| 102 | 0.9.2 | ablazione: senza permanenza | 8d3fdad | 150 | +0.968 | -0.043 | 35% | 0% | 0% | ablazione del vincitore |
| 103 | 0.9.3 | ablazione: senza reclutamento | c5cc3f3 | 150 | +0.961 | -0.050 | 33% | 0% | 0% | ablazione del vincitore |
| 104 | 0.9.4 | ablazione: senza sociale | cb0bd8e | 150 | +0.512 | -0.499 | 2% | 0% | 0% | ablazione del vincitore |
| 105 | 0.9.5 | ablazione: senza riserva | de40382 | 150 | +1.053 | +0.041 | 49% | 0% | 0% | ablazione del vincitore |
| 106 | 0.9.6 | ablazione: sociale proporzionale 10% | d6905d6 | 150 | +0.693 | -0.318 | 7% | 0% | 0% | ablazione del vincitore |
| 313 | 0.9.0 | ablazione: completo | b226a12 | 300 | +1.295 |  | 56% | 15% | 0% | ablazione del vincitore |
| 314 | 0.9.1 | ablazione: senza listino | 0a41e9b | 300 | +0.515 | -0.779 | 2% | 0% | 0% | ablazione del vincitore |
| 315 | 0.9.2 | ablazione: senza permanenza | a3f4d7f | 300 | +1.182 | -0.112 | 41% | 15% | 0% | ablazione del vincitore |
| 316 | 0.9.3 | ablazione: senza reclutamento | c8b006c | 300 | +0.670 | -0.625 | 7% | 18% | 0% | ablazione del vincitore |
| 317 | 0.9.4 | ablazione: senza sociale | a627841 | 300 | +0.688 | -0.606 | 5% | 1% | 0% | ablazione del vincitore |
| 318 | 0.9.5 | ablazione: senza riserva | 8fe61e1 | 300 | +0.970 | -0.324 | 28% | 15% | 0% | ablazione del vincitore |
| 319 | 0.9.6 | ablazione: sociale proporzionale 10% | 80442dc | 300 | +0.863 | -0.432 | 12% | 3% | 0% | ablazione del vincitore |

## Versione 1.x.y — round 1: riferimento sociale fisso al 25%, nessun tetto, limite sociale al 30% e 250 membri

Prove: 206.

| # | Versione | Strategia | Hash | Mondi | Punteggio | Δ | Vittorie | Insolv. | Fuori | Nota |
|---|---|---|---|---|---|---|---|---|---|---|
| 122 | 1.0.15 | casuale11 | 6bcaaa7 | 200 | +0.515 |  | 5% | 0% | 0% | migliore della generazione 0, ricerca (train) |
| 145 | 1.1.18 | casuale-g0-0 | 5346ded | 200 | +0.595 | +0.080 | 25% | 38% | 0% | migliore della generazione 1, ricerca (train) |
| 162 | 1.2.15 | evo-61a78383a0 | 61a7838 | 200 | +0.757 | +0.162 | 15% | 6% | 0% | migliore della generazione 2, ricerca (train) |
| 167 | 1.3.0 | evo-61a78383a0 | 61a7838 | 200 | +0.757 | +0.000 | 15% | 6% | 0% | migliore della generazione 3, ricerca (train) |
| 204 | 1.4.17 | evo-f3a5e1bbac | f3a5e1b | 200 | +0.865 | +0.108 | 34% | 8% | 0% | migliore della generazione 4, ricerca (train) |
| 207 | 1.5.0 | evo-f3a5e1bbac | f3a5e1b | 200 | +0.865 | +0.000 | 34% | 8% | 0% | migliore della generazione 5, ricerca (train) |
| 238 | 1.6.11 | evo-97c9522afd | 97c9522 | 200 | +0.873 | +0.008 | 30% | 9% | 0% | migliore della generazione 6, ricerca (train) |
| 255 | 1.7.8 | evo-d95adb5044 | d95adb5 | 200 | +1.030 | +0.156 | 42% | 10% | 0% | migliore della generazione 7, ricerca (train) |
| 267 | 1.8.0 | evo-d95adb5044 | d95adb5 | 200 | +1.030 | +0.000 | 42% | 10% | 0% | migliore della generazione 8, ricerca (train) |
| 287 | 1.9.0 | evo-d95adb5044 | d95adb5 | 200 | +1.030 | +0.000 | 42% | 10% | 0% | migliore della generazione 9, ricerca (train) |
| 307 | 1.10.0 | evo-d95adb5044 | d95adb5 | 2000 | +0.953 | -0.077 | 44% | 13% | 3% | finale su mondi più numerosi |
| 308 | 1.10.1 | evo-b226a124d8 | b226a12 | 2000 | +0.986 | +0.033 | 53% | 20% | 5% | finale su mondi più numerosi |
| 309 | 1.10.2 | evo-3dc28704bb | 3dc2870 | 2000 | +0.978 | -0.008 | 49% | 16% | 4% | finale su mondi più numerosi |
| 310 | 1.10.3 | evo-2a84d52376 | 2a84d52 | 2000 | +0.961 | -0.017 | 52% | 20% | 5% | finale su mondi più numerosi |
| 311 | 1.10.4 | evo-d75a372bf3 | d75a372 | 2000 | +0.965 | +0.004 | 47% | 15% | 3% | finale su mondi più numerosi |
| 312 | 1.11.0 | evo-b226a124d8 | b226a12 | 1000 | +0.944 | -0.021 | 52% | 21% | 5% | validazione su mondi non usati |

## Versione 2.x.y — round 2: limite sociale al 20%, insolvenza penalizzata a −0,5, partenza dal campione del round 1

Prove: 206.

| # | Versione | Strategia | Hash | Mondi | Punteggio | Δ | Vittorie | Insolv. | Fuori | Nota |
|---|---|---|---|---|---|---|---|---|---|---|
| 334 | 2.0.14 | casuale11 | 6bcaaa7 | 200 | +0.515 |  | 5% | 0% | 0% | migliore della generazione 0, ricerca (train) |
| 340 | 2.1.0 | casuale11 | 6bcaaa7 | 200 | +0.515 | +0.000 | 5% | 0% | 0% | migliore della generazione 1, ricerca (train) |
| 368 | 2.2.8 | evo-f81994c1bf | f81994c | 200 | +0.590 | +0.075 | 3% | 0% | 0% | migliore della generazione 2, ricerca (train) |
| 395 | 2.3.15 | evo-75c0061951 | 75c0061 | 200 | +0.748 | +0.159 | 8% | 0% | 0% | migliore della generazione 3, ricerca (train) |
| 400 | 2.4.0 | evo-75c0061951 | 75c0061 | 200 | +0.748 | +0.000 | 8% | 0% | 0% | migliore della generazione 4, ricerca (train) |
| 431 | 2.5.9 | evo-2eed4b5485 | 2eed4b5 | 200 | +0.849 | +0.101 | 16% | 0% | 0% | migliore della generazione 5, ricerca (train) |
| 455 | 2.6.10 | evo-3e0e1c1946 | 3e0e1c1 | 200 | +0.992 | +0.143 | 36% | 0% | 0% | migliore della generazione 6, ricerca (train) |
| 473 | 2.7.8 | evo-7bbb356451 | 7bbb356 | 200 | +1.017 | +0.025 | 54% | 4% | 0% | migliore della generazione 7, ricerca (train) |
| 492 | 2.8.7 | evo-2290eb3005 | 2290eb3 | 200 | +1.047 | +0.029 | 41% | 0% | 0% | migliore della generazione 8, ricerca (train) |
| 512 | 2.9.7 | evo-baf004dec7 | baf004d | 200 | +1.087 | +0.040 | 58% | 0% | 0% | migliore della generazione 9, ricerca (train) |
| 525 | 2.10.0 | evo-baf004dec7 | baf004d | 2000 | +0.996 | -0.091 | 53% | 2% | 16% | finale su mondi più numerosi |
| 526 | 2.10.1 | evo-2290eb3005 | 2290eb3 | 2000 | +0.991 | -0.004 | 35% | 1% | 9% | finale su mondi più numerosi |
| 527 | 2.10.2 | evo-bdcccbe650 | bdcccbe | 2000 | +1.056 | +0.064 | 48% | 5% | 7% | finale su mondi più numerosi |
| 528 | 2.10.3 | evo-c616e26f8a | c616e26 | 2000 | +1.054 | -0.002 | 37% | 2% | 3% | finale su mondi più numerosi |
| 529 | 2.10.4 | evo-8fb822c2cd | 8fb822c | 2000 | +1.021 | -0.032 | 42% | 2% | 8% | finale su mondi più numerosi |
| 530 | 2.11.0 | evo-bdcccbe650 | bdcccbe | 1000 | +0.969 | -0.052 | 48% | 4% | 9% | validazione su mondi non usati |

## Versione 3.x.y — round 3 (interrotto alla generazione 5): tetto premi alle imprese estratto per mondo (30–50%), limite sociale 20%, confronti con la strategia a manopole (3.99.k)

Prove: 152.

| # | Versione | Strategia | Hash | Mondi | Punteggio | Δ | Vittorie | Insolv. | Fuori | Nota |
|---|---|---|---|---|---|---|---|---|---|---|
| 552 | 3.0.18 | campione-prec | bdcccbe | 200 | +1.268 |  | 24% | 0% | 0% | migliore della generazione 0, ricerca (train) |
| 554 | 3.1.0 | campione-prec | bdcccbe | 200 | +1.268 | +0.000 | 24% | 0% | 0% | migliore della generazione 1, ricerca (train) |
| 590 | 3.2.16 | evo-adeee83a45 | adeee83 | 200 | +1.312 | +0.044 | 30% | 1% | 0% | migliore della generazione 2, ricerca (train) |
| 594 | 3.3.0 | evo-adeee83a45 | adeee83 | 200 | +1.312 | +0.000 | 30% | 1% | 0% | migliore della generazione 3, ricerca (train) |
| 614 | 3.4.0 | evo-adeee83a45 | adeee83 | 200 | +1.312 | +0.000 | 30% | 1% | 0% | migliore della generazione 4, ricerca (train) |
| 634 | 3.5.0 | evo-adeee83a45 | adeee83 | 200 | +1.312 | +0.000 | 30% | 1% | 0% | migliore della generazione 5, ricerca (train) |
| 654 | 3.6.0 | evo-adeee83a45 | adeee83 | 200 | +1.312 | +0.000 | 30% | 1% | 0% | migliore della generazione 6, ricerca (train) |
| 422 | 3.0.0 | manopole | 1adbbb2 | 300 | +0.265 | -1.047 | 40% | 43% | 66% | confronto sugli stessi mondi (seed da 60000): manopole |
| 428 | 3.0.1 | campione1 | b226a12 | 300 | -0.209 | -0.474 | 41% | 27% | 100% | confronto sugli stessi mondi (seed da 60000): registro/migliori/campione_round1.json |
| 433 | 3.0.2 | reclutatrice | c009f26 | 300 | +0.007 | +0.216 | 18% | 2% | 96% | confronto sugli stessi mondi (seed da 60000): reclutatrice |
| 437 | 3.0.3 | sociale | 8be693d | 300 | -0.002 | -0.009 | 8% | 0% | 100% | confronto sugli stessi mondi (seed da 60000): sociale |
| 442 | 3.0.4 | prudente | fdd2f6e | 300 | +0.050 | +0.052 | 0% | 0% | 0% | confronto sugli stessi mondi (seed da 60000): prudente |
| 531 | 3.99.0 | manopole | 1adbbb2 | 300 | +0.473 | +0.423 | 65% | 4% | 66% | confronto sugli stessi mondi (seed da 60000): manopole |
| 532 | 3.99.1 | campione2 | bdcccbe | 300 | +1.198 | +0.725 | 23% | 1% | 7% | confronto sugli stessi mondi (seed da 60000): registro/migliori/campione_round2.json |
| 533 | 3.99.2 | campione1 | b226a12 | 300 | -0.066 | -1.265 | 34% | 7% | 100% | confronto sugli stessi mondi (seed da 60000): registro/migliori/campione_round1.json |
| 878 | 3.99.0 | manopole | 1adbbb2 | 300 | +1.063 | +1.129 | 65% | 4% | 45% | confronto sugli stessi mondi (seed da 60000): manopole |
| 879 | 3.99.1 | campione4 | cee6c1c | 300 | +1.780 | +0.716 | 47% | 0% | 12% | confronto sugli stessi mondi (seed da 60000): registro/migliori/campione_round4.json |
| 880 | 3.99.2 | campione2 | bdcccbe | 300 | +1.198 | -0.581 | 23% | 1% | 7% | confronto sugli stessi mondi (seed da 60000): registro/migliori/campione_round2.json |
| 1106 | 3.99.0 | manopole | 1adbbb2 | 300 | +2.725 | +1.526 | 69% | 3% | 2% | confronto sugli stessi mondi (seed da 60000): manopole |
| 1107 | 3.99.1 | campione5 | 0280804 | 300 | +3.074 | +0.349 | 81% | 2% | 2% | confronto sugli stessi mondi (seed da 60000): registro/migliori/campione_round5.json |
| 1108 | 3.99.2 | campione4 | cee6c1c | 300 | +2.198 | -0.876 | 48% | 0% | 0% | confronto sugli stessi mondi (seed da 60000): registro/migliori/campione_round4.json |

## Versione 4.x.y — round 4: limite sociale al 30% (in una CER conta la comunità; la strategia a manopole versa ~32%), partenza dalla strategia a manopole, campione round 2 e migliore parziale del round 3

Prove: 215.

| # | Versione | Strategia | Hash | Mondi | Punteggio | Δ | Vittorie | Insolv. | Fuori | Nota |
|---|---|---|---|---|---|---|---|---|---|---|
| 690 | 4.0.18 | campione-prec | bdcccbe | 200 | +1.268 |  | 24% | 0% | 0% | migliore della generazione 0, ricerca (train) |
| 692 | 4.1.0 | campione-prec | bdcccbe | 200 | +1.268 | +0.000 | 24% | 0% | 0% | migliore della generazione 1, ricerca (train) |
| 725 | 4.2.13 | evo-174392aefb | 174392a | 200 | +1.628 | +0.361 | 44% | 0% | 0% | migliore della generazione 2, ricerca (train) |
| 732 | 4.3.0 | evo-174392aefb | 174392a | 200 | +1.628 | +0.000 | 44% | 0% | 0% | migliore della generazione 3, ricerca (train) |
| 766 | 4.4.14 | evo-a128cd614c | a128cd6 | 200 | +1.855 | +0.226 | 49% | 0% | 0% | migliore della generazione 4, ricerca (train) |
| 772 | 4.5.0 | evo-a128cd614c | a128cd6 | 200 | +1.855 | +0.000 | 49% | 0% | 0% | migliore della generazione 5, ricerca (train) |
| 792 | 4.6.0 | evo-a128cd614c | a128cd6 | 200 | +1.855 | +0.000 | 49% | 0% | 0% | migliore della generazione 6, ricerca (train) |
| 818 | 4.7.6 | evo-fd5b346e6e | fd5b346 | 200 | +1.861 | +0.006 | 48% | 0% | 0% | migliore della generazione 7, ricerca (train) |
| 832 | 4.8.0 | evo-fd5b346e6e | fd5b346 | 200 | +1.861 | +0.000 | 48% | 0% | 0% | migliore della generazione 8, ricerca (train) |
| 852 | 4.9.0 | evo-fd5b346e6e | fd5b346 | 200 | +1.861 | +0.000 | 48% | 0% | 0% | migliore della generazione 9, ricerca (train) |
| 872 | 4.10.0 | evo-fd5b346e6e | fd5b346 | 2000 | +1.730 | -0.131 | 51% | 0% | 18% | finale su mondi più numerosi |
| 873 | 4.10.1 | evo-a128cd614c | a128cd6 | 2000 | +1.650 | -0.080 | 46% | 0% | 16% | finale su mondi più numerosi |
| 874 | 4.10.2 | evo-cee6c1cf28 | cee6c1c | 2000 | +1.935 | +0.285 | 47% | 0% | 11% | finale su mondi più numerosi |
| 875 | 4.10.3 | evo-6fc63d6d96 | 6fc63d6 | 2000 | +1.632 | -0.302 | 47% | 0% | 20% | finale su mondi più numerosi |
| 876 | 4.10.4 | evo-ce651a74d1 | ce651a7 | 2000 | +1.624 | -0.008 | 48% | 0% | 18% | finale su mondi più numerosi |
| 877 | 4.11.0 | evo-cee6c1cf28 | cee6c1c | 1000 | +1.776 | +0.152 | 48% | 0% | 10% | validazione su mondi non usati |
| 881 | 4.9.0 | ablazione: completo | cee6c1c | 300 | +1.856 |  | 46% | 0% | 10% | ablazione del campione round 4 |
| 882 | 4.9.1 | ablazione: senza offerte | 7c9bc45 | 300 | +1.094 | -0.762 | 22% | 0% | 16% | ablazione del campione round 4 |
| 883 | 4.9.2 | ablazione: senza campagne | 16e7c78 | 300 | +1.907 | +0.050 | 48% | 0% | 6% | ablazione del campione round 4 |
| 884 | 4.9.3 | ablazione: sociale solo al minimo | d6659ce | 300 | +1.283 | -0.573 | 21% | 0% | 2% | ablazione del campione round 4 |
| 885 | 4.9.4 | ablazione: listino: valori di partenza | cbc922c | 300 | +1.266 | -0.590 | 64% | 4% | 42% | ablazione del campione round 4 |
| 886 | 4.9.5 | ablazione: permanenza: valori di partenza | 6c5a6af | 300 | +1.905 | +0.049 | 49% | 0% | 9% | ablazione del campione round 4 |
| 887 | 4.9.6 | ablazione: offerte: valori di partenza | 74e96e4 | 300 | +1.832 | -0.024 | 48% | 0% | 10% | ablazione del campione round 4 |
| 888 | 4.9.7 | ablazione: campagne: valori di partenza | 1e810f7 | 300 | +1.900 | +0.044 | 46% | 0% | 9% | ablazione del campione round 4 |
| 889 | 4.9.8 | ablazione: sociale: valori di partenza | 2202a95 | 300 | +1.767 | -0.090 | 48% | 0% | 16% | ablazione del campione round 4 |

## Versione 5.x.y — round 5: limiti di plausibilità dai log del team esterno (400 membri, 40% sociale), modello dei membri ritarato su 5 traiettorie reali, partenza dal campione del round 4

Prove: 216.

| # | Versione | Strategia | Hash | Mondi | Punteggio | Δ | Vittorie | Insolv. | Fuori | Nota |
|---|---|---|---|---|---|---|---|---|---|---|
| 919 | 5.0.19 | manopole | db71d83 | 200 | +2.858 |  | 64% | 3% | 0% | migliore della generazione 0, ricerca (train) |
| 928 | 5.1.8 | evo-f1204566bb | f120456 | 200 | +3.030 | +0.172 | 72% | 2% | 0% | migliore della generazione 1, ricerca (train) |
| 940 | 5.2.0 | evo-f1204566bb | f120456 | 200 | +3.030 | +0.000 | 72% | 2% | 0% | migliore della generazione 2, ricerca (train) |
| 960 | 5.3.0 | evo-f1204566bb | f120456 | 200 | +3.030 | +0.000 | 72% | 2% | 0% | migliore della generazione 3, ricerca (train) |
| 980 | 5.4.0 | evo-f1204566bb | f120456 | 200 | +3.030 | +0.000 | 72% | 2% | 0% | migliore della generazione 4, ricerca (train) |
| 1012 | 5.5.12 | evo-44fdfc1166 | 44fdfc1 | 200 | +3.096 | +0.066 | 74% | 2% | 0% | migliore della generazione 5, ricerca (train) |
| 1028 | 5.6.8 | evo-e3e73583fc | e3e7358 | 200 | +3.100 | +0.004 | 70% | 1% | 0% | migliore della generazione 6, ricerca (train) |
| 1048 | 5.7.8 | evo-40a7de1fec | 40a7de1 | 200 | +3.190 | +0.090 | 71% | 2% | 0% | migliore della generazione 7, ricerca (train) |
| 1060 | 5.8.0 | evo-40a7de1fec | 40a7de1 | 200 | +3.190 | +0.000 | 71% | 2% | 0% | migliore della generazione 8, ricerca (train) |
| 1097 | 5.9.17 | evo-f70e0f3134 | f70e0f3 | 200 | +3.209 | +0.019 | 75% | 4% | 0% | migliore della generazione 9, ricerca (train) |
| 1100 | 5.10.0 | evo-f70e0f3134 | f70e0f3 | 2000 | +2.841 | -0.367 | 74% | 5% | 3% | finale su mondi più numerosi |
| 1101 | 5.10.1 | evo-728138161d | 7281381 | 2000 | +2.931 | +0.090 | 71% | 3% | 1% | finale su mondi più numerosi |
| 1102 | 5.10.2 | evo-40a7de1fec | 40a7de1 | 2000 | +2.947 | +0.016 | 73% | 1% | 2% | finale su mondi più numerosi |
| 1103 | 5.10.3 | evo-0280804405 | 0280804 | 2000 | +3.030 | +0.083 | 75% | 2% | 1% | finale su mondi più numerosi |
| 1104 | 5.10.4 | evo-56afae3d75 | 56afae3 | 2000 | +2.914 | -0.116 | 73% | 8% | 2% | finale su mondi più numerosi |
| 1105 | 5.11.0 | evo-0280804405 | 0280804 | 1000 | +3.099 | +0.184 | 78% | 2% | 2% | validazione su mondi non usati |

