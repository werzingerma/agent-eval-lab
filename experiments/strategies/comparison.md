# Workshop · Strategievergleich

| Modell | Strategie | Gelöst | Gewonnen | Verloren | Korrekturen | Ausgabetokens | Tokenlimit | Lauffehler |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| qwen2.5-coder:1.5b | direct | 0/7 | 0 | 0 | 0 | 471 | 0 | 0 |
| qwen2.5-coder:1.5b | feedback | 1/7 | 1 | 0 | 6 | 1203 | 0 | 0 |
| qwen2.5-coder:1.5b | iterate | 1/7 | 1 | 0 | 16 | 1822 | 0 | 0 |
| qwen2.5-coder:1.5b | plan | 1/7 | 0 | 0 | 15 | 1481 | 0 | 0 |
| qwen2.5-coder:1.5b | tools | 0/7 | 0 | 0 | 13 | 1064 | 0 | 0 |
| qwen2.5-coder:3b | direct | 1/7 | 0 | 0 | 0 | 1804 | 1 | 0 |
| qwen2.5-coder:3b | feedback | 1/7 | 0 | 0 | 3 | 2024 | 1 | 0 |
| qwen2.5-coder:3b | iterate | 1/7 | 0 | 0 | 9 | 2468 | 1 | 0 |
| qwen2.5-coder:3b | plan | 2/7 | 0 | 0 | 12 | 2334 | 0 | 0 |
| qwen2.5-coder:3b | tools | 2/7 | 1 | 0 | 7 | 2202 | 1 | 0 |
| qwen2.5:3b | direct | 1/7 | 0 | 0 | 0 | 496 | 0 | 0 |
| qwen2.5:3b | feedback | 1/7 | 0 | 0 | 4 | 756 | 0 | 0 |
| qwen2.5:3b | iterate | 1/7 | 0 | 0 | 12 | 1284 | 0 | 0 |
| qwen2.5:3b | plan | 1/7 | 1 | 0 | 14 | 2879 | 0 | 0 |
| qwen2.5:3b | tools | 1/7 | 0 | 0 | 12 | 1341 | 0 | 0 |

Gewonnen und verloren beziehen sich auf den ersten vollständigen Entwurf desselben Versuchs. Ein erreichtes Tokenlimit zählt als ungelöst. Ohne vollständigen Erstentwurf entfällt der Vorher-Nachher-Vergleich. Die Tokenzahlen summieren alle Modellantworten einer Variante. Bei fehlenden Angaben steht ein Strich.

## qwen2.5-coder:3b

| Aufgabe | direct | feedback | iterate | plan | tools |
| --- | ---: | ---: | ---: | ---: | ---: |
| filters | 3/8 | 3/8 | 3/8 | 3/8 | 3/8 |
| format | 2/7 | 2/7 | 2/7 | **7/7** | 2/7 → **7/7** |
| lookup | 6/7 | 6/7 | 6/7 | 6/7 | 6/7 |
| merge | 3/8 | 3/8 → 4/8 | 3/8 → 4/8 | 3/8 | 3/8 |
| page | **7/7** | **7/7** | **7/7** | **7/7** | **7/7** |
| tags | 2/7 | 2/7 | 2/7 | 0/7 | 2/7 |
| tests | Tokenlimit | Tokenlimit | Tokenlimit | Codefehler | Tokenlimit |

Die Zahlen zeigen bestandene Fälle. Ein Pfeil markiert eine Änderung zwischen Erstentwurf und Abgabe.

## qwen2.5-coder:1.5b

| Aufgabe | direct | feedback | iterate | plan | tools |
| --- | ---: | ---: | ---: | ---: | ---: |
| filters | 3/8 | 3/8 | 3/8 | 3/8 | 3/8 |
| format | 2/7 | 2/7 → 1/7 | 2/7 → 1/7 | 0/7 | 2/7 |
| lookup | 4/7 | 4/7 → Codefehler | 4/7 → 2/7 | 4/7 | 4/7 |
| merge | 4/8 | 4/8 | 4/8 | 4/8 | 4/8 |
| page | 3/7 | 3/7 → **7/7** | 3/7 → **7/7** | **7/7** | 3/7 |
| tags | 2/7 | 2/7 | 2/7 | 2/7 | 2/7 |
| tests | 5/7 | 5/7 | 5/7 | 5/7 | 5/7 |

Die Zahlen zeigen bestandene Fälle. Ein Pfeil markiert eine Änderung zwischen Erstentwurf und Abgabe.

## qwen2.5:3b

| Aufgabe | direct | feedback | iterate | plan | tools |
| --- | ---: | ---: | ---: | ---: | ---: |
| filters | 7/8 | 7/8 | 7/8 | 5/8 | 7/8 |
| format | 2/7 | 2/7 | 3/7 | 5/7 | 3/7 → 5/7 |
| lookup | 4/7 | 4/7 | 4/7 | 5/7 | 4/7 |
| merge | 4/8 | 4/8 | 4/8 | Codefehler | 4/8 |
| page | **7/7** | **7/7** | **7/7** | 4/7 → **7/7** | **7/7** |
| tags | 5/7 | 5/7 | 5/7 | 2/7 | 5/7 |
| tests | 5/7 | 5/7 | 5/7 | Codefehler | 5/7 |

Die Zahlen zeigen bestandene Fälle. Ein Pfeil markiert eine Änderung zwischen Erstentwurf und Abgabe.
