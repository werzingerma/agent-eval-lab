# Was soll in einer Fehlermeldung stehen?

Beim [Vergleich der Strategien](../strategies/README.md) hat ein Modell beim Aufräumen eines Moduls zwei Funktionen gelöscht. Mit einem Hinweis auf die fehlenden Exporte hat es beide wieder eingebaut. Mich hat interessiert, ob dazu wirklich eine statische Codeprüfung nötig war. Hätte ein zweites Beispiel ausgereicht?

## Was ich beim nächsten Versuch verwenden würde

Ich würde dem Modell beim ersten Fehler die Eingabe, den erwarteten Wert und das tatsächliche Ergebnis zeigen. Wenn der Parser zum Beispiel einen fehlenden Export findet, würde ich genau diesen Hinweis dazuschreiben. Damit habe ich in diesem Durchgang vier von 21 Aufgaben gelöst. Mit drei Beispielen waren es genauso viele. Der Unterschied zeigt sich erst, wenn ich mir ansehe, was durch die Änderung an anderer Stelle kaputtging.

| Rückmeldung | Aufgaben gelöst | Verdeckte Fälle repariert | Zuvor bestandene Fälle verloren |
| --- | ---: | ---: | ---: |
| Nur die Fehlermeldung | 3/21 | 6 | 5 |
| Eingabe, Soll und Ist | 3/21 | 7 | 7 |
| Dazu die passende Anforderung | 3/21 | 9 | 10 |
| Alle drei Beispiele | 4/21 | 9 | 11 |
| Soll und Ist mit automatischer Diagnose | 4/21 | 10 | 3 |

Vor der Korrektur waren zwei der 21 Aufgaben gelöst. Die letzten beiden Spalten vergleichen jeweils dieselben 101 einzelnen Testausführungen mit dem ersten Entwurf. Das sind die verdeckten Fälle der 16 Entwürfe, für die alle Varianten vollständige Testwerte haben. Eine Änderung kann gleichzeitig mehrere Fälle reparieren und andere verschlechtern.

## Ein Refactoring, fünf Antworten

Die Aufgabe ist klein. Aus `anchor` und `path` soll die gemeinsame Formatierung in eine dritte Funktion namens `slug` wandern. Alle drei Funktionen sollen danach von außen aufrufbar sein.

Der erste Entwurf von Qwen2.5-Coder 3B war wieder derselbe wie beim Strategievergleich.

```js
export function slug(text) {
  return text.trim().toLowerCase().replaceAll(" ", "-")
}
```

Der Aufruf aus der Aufgabe funktioniert. Für `slug(" A B ")` kommt `"a-b"` zurück. Die zwei zusätzlichen Beispiele probieren jetzt auch `anchor` und `path` aus. Fehlt die Funktion, meldet der Prüfer bei dieser Übung `null`.

| Rückmeldung | Bestandene Fälle nach der Korrektur |
| --- | ---: |
| Ein Test ist fehlgeschlagen | 1/7 |
| Soll und Ist für den ersten Fehler bei `anchor` | 3/7 |
| Dazu der Hinweis, dass `anchor` exportiert werden muss | 3/7 |
| Ergebnisse aller drei Beispiele | 7/7 |
| Soll und Ist plus die beiden fehlenden Exporte aus der Codeprüfung | 7/7 |

Am interessantesten fand ich die Lösung mit drei bestandenen Fällen. Nach dem Soll-Ist-Vergleich waren `anchor` und `path` wieder da. Beide riefen sogar `slug` auf. Dafür fehlte jetzt das `export` vor `slug`. Wer nur die beiden alten Funktionen ausprobiert, merkt davon nichts.

Der Prüfer verlangt für die beiden Strukturtests alle drei exportierten Funktionsdeklarationen. Fehlt eine davon, fallen auch beide Strukturtests durch. Die vier fehlgeschlagenen Fälle gehen hier also auf dasselbe fehlende Schlüsselwort zurück.

Die drei Beispiele und die automatische Diagnose führten beide zu einer vollständigen Lösung. Ob zwei Beispiele gereicht hätten, habe ich nicht getrennt getestet.

## Wenn die Korrektur eine zweite Datei kaputt macht

Beim Speichern der Suchfilter hatte Qwen2.5 3B schon sieben von acht Fällen richtig. Im Querystring stand für ein Leerzeichen `%20`. Gefordert war `+`. Die Funktion zum Einlesen der Filter funktionierte.

Nach der Rückmeldung mit den drei Beispielen blieben drei von acht Fällen übrig. Dasselbe passierte mit der Diagnose. In beiden Entwürfen wurde auch der funktionierende Decoder geändert. Aus einem Eintrag wie `["tag", "AI"]` holt der ursprüngliche Code den Wert `"AI"`. Der neue Code liest den Schlüssel `"tag"` aus.

```js
// Vorher
.map(entry => entry[1])

// Nachher
.map(([tag]) => tag)
```

In diesem Versuch fordere ich bei jeder Korrektur beide Dateien neu an. Als Nächstes würde ich ausprobieren, ob sich solche Fehler vermeiden lassen, wenn das Modell nur die betroffene Datei neu schreibt.

## Wann ein kurzer Hinweis reicht

Beim Seitenzähler hat Qwen2.5-Coder 1.5B im ersten Entwurf drei von sieben Fällen bestanden. Alle fünf Rückmeldungen führten zu sieben von sieben. Selbst dieser kurze Text hat gereicht.

```text
A public test failed.
Fix the module.
```

Eine wichtige Information stand schon in der ursprünglichen Aufgabe. Bei 20 Treffern und zehn pro Seite zeigt die Suche eine leere dritte Seite. Das Modell musste den Fehler also nicht allein aus der Rückmeldung erschließen.

## Wann gar kein Hinweis ankommt

Bei der [Testaufgabe](../../tasks/workshop/tests/prompt.md) akzeptierte das kleine Modell eine korrekte Implementierung und erkannte beide absichtlich fehlerhaften Varianten aus der Vorschau. Damit war die Bearbeitung vorbei.

Im vollständigen Testlauf blieben zwei Fehler. Die Tests übersahen, wenn die Eingabeliste verändert wurde. Außerdem stellten sie Anforderungen an negative Limits, obwohl nur Werte ab null erlaubt waren. Dadurch lehnten sie eine andere korrekte Implementierung ab. Das ist derselbe [Grenzfall wie bei der ursprünglichen Testaufgabe](../workshop/README.md#ein-test-der-zu-viel-verlangt). Eine bessere Formulierung der Fehlermeldung kann hier wenig ändern, solange die Vorschau den Fehler gar nicht sieht.

## Wie die Zahlen zustande kommen

Im [GitHub-Lauf](https://github.com/werzingerma/agent-eval-lab/actions/runs/51489011357) haben drei lokale Ollama-Modelle jeweils dieselben sieben Aufgaben bearbeitet. Pro Kombination gab es einen ersten Versuch. Qwen2.5-Coder 3B erreichte bei der Testaufgabe das Limit von 1.536 Ausgabetokens. Dieser Versuch blieb ungelöst. Drei Entwürfe bestanden alle öffentlichen Beispiele, darunter die zwei vollständig richtigen Seitenzähler. Bei den übrigen 17 Entwürfen gab es je fünf Korrekturen, also 85 insgesamt.

Jede Korrektur startete mit einer Kopie desselben Chats inklusive des ersten Entwurfs. Nur der Hinweis wurde ausgetauscht. Pro Entwurf standen 600 Sekunden zur Verfügung. Die Temperatur war 0, der Seed 42. Für die Schlussprüfung habe ich die 51 Fälle aus den sieben Übungen beibehalten. Das Beispiel aus jeder Aufgabenstellung zählt zur Gesamtwertung. Für die Auswertung der verdeckten Fälle lasse ich diese sieben Beispiele weg. Die 14 zusätzlichen öffentlichen Beispiele gehören nur zur Vorschau.

Bei der Filteraufgabe von Qwen2.5-Coder 3B brach der Code nach dem Hinweis auf die Anforderung ab. Das zählt als ungelöste Aufgabe. Für den Vergleich einzelner verdeckter Fälle habe ich diese Kombination aus Modell und Aufgabe bei allen fünf Varianten weggelassen. Dadurch bleiben 16 statt 17 Entwürfe.

Ich habe die Prüfsummen der Archive und der vollständigen Entwürfe kontrolliert. Für alle 20 vollständigen Erstentwürfe ließ sich auch der ursprüngliche Chat mit derselben Prüfsumme rekonstruieren. Bei 38 von 85 Korrekturen kam bytegenau der erste Entwurf zurück.

Der Unterschied zwischen drei und vier gelösten Aufgaben hängt an einem einzigen Refactoring. Ich würde das Ergebnis deshalb mit weiteren Aufgaben überprüfen, bevor ich daraus eine allgemeine Empfehlung ableite.

Die [Einzeltabellen](comparison.md) zeigen jede Aufgabe. In den [Messwerten](comparison.json) stehen die Rückmeldungen, die fehlgeschlagenen Fälle und die Tokenzahlen. Die [Anleitung](#selbst-ausprobieren) beschreibt, wie ich den [Versuch](https://github.com/werzingerma/agent-eval-lab/tree/f81d5045944c4ecf74aa8b6def7f11fd52220dc5) wiederholen kann.

## Die fünf Varianten im Detail

Ich lasse jedes Modell pro Aufgabe genau einen ersten Entwurf schreiben. Dann prüfe ich das Beispiel aus der Aufgabenstellung und zwei weitere öffentliche Fälle. Sobald mindestens einer fehlschlägt, kopiere ich den bisherigen Chat fünfmal. Jeder Chat bekommt eine Rückmeldung und genau eine Gelegenheit, die Dateien zu überarbeiten.

| Variante | Was im Chat ankommt |
| --- | --- |
| `basic` | Nur die Meldung, dass ein Test fehlgeschlagen ist |
| `values` | Eingabe, Soll und Ist des ersten fehlgeschlagenen Beispiels |
| `rule` | Dieselben Werte und ein passender Satz aus den Anforderungen, den ich pro Beispiel vorbereitet habe |
| `examples` | Eingaben, Soll und Ist aller drei Beispiele, auch der bestandenen |
| `diagnosis` | Dieselben Werte wie bei `values` und eine automatisch ermittelte Diagnose, etwa ein fehlender Export oder die erste abweichende Zeichenposition |

Bestehen alle drei Beispiele, bleibt der Entwurf in allen Varianten stehen. Die zusätzlichen Beispiele fließen nicht in die Wertung ein. Nach der letzten Korrektur prüft der Runner die ursprünglichen 51 Fälle. Sieben davon kennt das Modell aus den Aufgabenstellungen. Für die anderen 44 kann ich separat nachsehen, ob eine Korrektur auch bei unbekannten Eingaben hilft.

## Selbst ausprobieren

[Python-Umgebung, Docker und Ollama einrichten](../../docs/setup.md#mit-einem-lokalen-modell)

Mit Docker und lokal installiertem Ollama kann ich den Vergleich erst einmal auf den Seitenzähler und das Refactoring beschränken.

```sh
docker build -t agentlab-node:local .
agentlab feedback-lab --model qwen2.5-coder:1.5b --tasks page,format
```

Ohne `--tasks` läuft der ganze Workshop. Der [GitHub-Workflow](https://github.com/werzingerma/agent-eval-lab/actions/workflows/model.yml) verteilt bei `workshop-feedback` die sieben Aufgaben pro Modell auf vier Jobs. Die fünf Korrekturen einer Aufgabe bleiben zusammen. In den Laufordnern stehen die Entwürfe als JSON, die Protokolle der Modellaufrufe und das Ergebnis.

Für den Gesamtbericht übergebe ich `agentlab feedback-report` die Laufordner oder ZIP-Archive. Pro Modell brauche ich alle sieben Aufgaben genau einmal. Das folgende Beispiel liest die heruntergeladenen Archive in PowerShell.

```powershell
$archives = (Get-ChildItem -File -Filter 'workshop-feedback-*.zip').FullName
agentlab feedback-report @archives
```

Der Befehl prüft die Entwürfe und Protokolle, führt dabei keinen Modellcode aus und legt die Ergebnisse in einem neuen Ordner unter `runs` ab.

[Alle Versuche](../../README.md#versuche) · [Umgebung einrichten](../../docs/setup.md)
