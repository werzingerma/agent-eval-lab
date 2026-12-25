# Wie viel Code darf sich ändern?

| Variante | Gelöst | Abgelehnt oder Limit | Zurückgesetzt | Mit Regression | Neue Fehlerfälle | Ausgabetokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| full | 1/18 | 0 | 0 | 0 | 0 | 4074 |
| function | 1/18 | 0 | 0 | 0 | 0 | 675 |
| diff | 1/18 | 17 | 0 | 0 | 0 | 4093 |
| file | 1/18 | 0 | 0 | 0 | 0 | 2289 |
| rollback | 1/18 | 0 | 0 | 0 | 0 | 4074 |

Eine Regression ist ein zuvor bestandener Fall, der nach der Änderung fehlschlägt. Die Spalte „Mit Regression“ zählt betroffene Abgaben. Die Tokenzahlen enthalten gemeinsam genutzte Antworten und lassen sich daher nicht über alle Zeilen addieren.

## qwen2.5-coder:1.5b

| Funktion | Start | full | function | diff | file | rollback |
| --- | --- | --- | --- | --- | --- | --- |
| pageCount | 3 offen | 3 offen (+0 neu) | 3 offen (+0 neu) | **Gelöst** | 3 offen (+0 neu) | 3 offen (+0 neu) |
| encodeTags | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Abgelehnt | 2 offen (+0 neu) | 2 offen (+0 neu) |
| slug | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Abgelehnt | 2 offen (+0 neu) | 2 offen (+0 neu) |
| decodeTags | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Abgelehnt | 2 offen (+0 neu) | 2 offen (+0 neu) |
| uniqueTags | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Abgelehnt | 2 offen (+0 neu) | 2 offen (+0 neu) |
| lookup | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Abgelehnt | 2 offen (+0 neu) | 2 offen (+0 neu) |

## qwen2.5-coder:3b

| Funktion | Start | full | function | diff | file | rollback |
| --- | --- | --- | --- | --- | --- | --- |
| pageCount | 3 offen | **Gelöst** | **Gelöst** | Abgelehnt | **Gelöst** | **Gelöst** |
| encodeTags | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Abgelehnt | 2 offen (+0 neu) | 2 offen (+0 neu) |
| slug | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Abgelehnt | 2 offen (+0 neu) | 2 offen (+0 neu) |
| decodeTags | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Abgelehnt | 2 offen (+0 neu) | 2 offen (+0 neu) |
| uniqueTags | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Abgelehnt | 2 offen (+0 neu) | 2 offen (+0 neu) |
| lookup | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Abgelehnt | 2 offen (+0 neu) | 2 offen (+0 neu) |

## qwen2.5:3b

| Funktion | Start | full | function | diff | file | rollback |
| --- | --- | --- | --- | --- | --- | --- |
| pageCount | 3 offen | 3 offen (+0 neu) | 3 offen (+0 neu) | Abgelehnt | 3 offen (+0 neu) | 3 offen (+0 neu) |
| encodeTags | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Abgelehnt | 2 offen (+0 neu) | 2 offen (+0 neu) |
| slug | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Abgelehnt | 2 offen (+0 neu) | 2 offen (+0 neu) |
| decodeTags | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Tokenlimit | 2 offen (+0 neu) | 2 offen (+0 neu) |
| uniqueTags | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Abgelehnt | 2 offen (+0 neu) | 2 offen (+0 neu) |
| lookup | 2 offen | 2 offen (+0 neu) | 2 offen (+0 neu) | Abgelehnt | 2 offen (+0 neu) | 2 offen (+0 neu) |

Offen zählt alle fehlgeschlagenen Fälle. Die Zahl in Klammern gibt an, wie viele davon neu sind.
