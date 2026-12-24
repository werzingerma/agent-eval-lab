# Fehlende Tests für eine Trefferliste

Schreibe in `src/tests.js` die Tests für eine Funktion, die du als Argument erhältst. `verify(take)` soll genau dann true zurückgeben, wenn alle deine Tests bestehen. Die getestete Funktion `take(ids, limit)` liefert die ersten limit Elemente in der ursprünglichen Reihenfolge. ids ist ein Array ganzer Zahlen. Das Array muss unverändert bleiben. limit ist eine nicht negative ganze Zahl und darf größer als die Liste sein. Prüfe auch den Fall limit = 0. Vergleiche die Ergebnisse, ohne die Implementierung zu inspizieren.

Beispiel: `verify(ids => ids.slice())` ergibt `false`, weil diese Funktion das Limit ignoriert.
