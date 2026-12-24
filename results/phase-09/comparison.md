# Feedback im Vergleich

21 Erstentwürfe, 2 gelöst, 1 am Tokenlimit. 17 Entwürfe bekamen je fünf unabhängige Korrekturversuche.

| Rückmeldung | Gelöst gesamt | Gewonnen | Verloren | Code identisch | Verdeckte Fälle repariert | Neu kaputt | Ausgabetokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| basic | 3/21 | 1 | 0 | 8 | 6 | 5 | 1881 |
| values | 3/21 | 1 | 0 | 11 | 7 | 7 | 1127 |
| rule | 3/21 | 1 | 0 | 5 | 9 | 10 | 1226 |
| examples | 4/21 | 2 | 0 | 6 | 9 | 11 | 1254 |
| diagnosis | 4/21 | 2 | 0 | 8 | 10 | 3 | 1304 |

Die Ausgabetokens zählen nur die Korrekturen. Der Vergleich der verdeckten Fälle umfasst die 16 korrigierten Entwürfe mit vollständigen Testergebnissen in allen Varianten. Das Beispiel aus dem Prompt ist dabei ausgenommen.

## qwen2.5-coder:1.5b

| Aufgabe | Start | basic | values | rule | examples | diagnosis |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| filters | 3/8 | 3/8 | 3/8 | 4/8 | 3/8 | 3/8 |
| format | 2/7 | 2/7 | 2/7 | 4/7 | 3/7 | 3/7 |
| lookup | 4/7 | 6/7 | 4/7 | 0/7 | 0/7 | 4/7 |
| merge | 4/8 | 4/8 | 4/8 | 3/8 | 4/8 | 4/8 |
| page | 3/7 | **7/7** | **7/7** | **7/7** | **7/7** | **7/7** |
| tags | 2/7 | 2/7 | 2/7 | 2/7 | 2/7 | 2/7 |
| tests | 5/7 | – | – | – | – | – |

## qwen2.5-coder:3b

| Aufgabe | Start | basic | values | rule | examples | diagnosis |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| filters | 3/8 | 3/8 | 3/8 | Codefehler | 3/8 | 3/8 |
| format | 2/7 | 1/7 | 3/7 | 3/7 | **7/7** | **7/7** |
| lookup | 6/7 | 6/7 | 6/7 | 6/7 | 6/7 | 6/7 |
| merge | 3/8 | 4/8 | 4/8 | 4/8 | 3/8 | 4/8 |
| page | **7/7** | – | – | – | – | – |
| tags | 2/7 | 2/7 | 2/7 | 2/7 | 2/7 | 2/7 |
| tests | Tokenlimit | – | – | – | – | – |

## qwen2.5:3b

| Aufgabe | Start | basic | values | rule | examples | diagnosis |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| filters | 7/8 | 4/8 | 3/8 | 4/8 | 3/8 | 3/8 |
| format | 3/7 | 3/7 | 3/7 | 3/7 | 2/7 | 3/7 |
| lookup | 3/7 | 3/7 | 0/7 | 3/7 | 0/7 | 3/7 |
| merge | 4/8 | 4/8 | 4/8 | 4/8 | 4/8 | 4/8 |
| page | **7/7** | – | – | – | – | – |
| tags | 5/7 | 5/7 | 5/7 | 5/7 | 5/7 | 5/7 |
| tests | 5/7 | 5/7 | 5/7 | 5/7 | 5/7 | 5/7 |

Ein Strich bedeutet, dass es keine Korrekturrunde gab. Für die Gesamtzahl bleibt in diesem Fall das Ergebnis des Erstentwurfs stehen.
