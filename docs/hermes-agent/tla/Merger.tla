------------------------------ MODULE Merger ------------------------------
EXTENDS GitHub

Clean == s.final /\ s.review = "clean" /\ s.ci = "success"
Eligible == s.kind = "renovate" /\ Clean /\ s.owner = "none"

Hold == /\ s.kind # "issue" /\ s.owner = "none"
        /\ s.kind = "untrusted" \/ s.ci = "failed"
        /\ s' = [s EXCEPT !.owner = "merger",
                          !.holdHead = IF s.kind = "untrusted" THEN 0 ELSE s.head]

ClearCI == /\ s.kind = "renovate" /\ Clean
           /\ s.owner = "merger" /\ s.holdHead = s.head
           /\ s' = [s EXCEPT !.owner = "none", !.holdHead = 0, !.recovered = TRUE]

First == /\ s.phase = "idle" /\ Eligible
         /\ s' = [s EXCEPT !.phase = "checked", !.pin = s.head, !.checkedBase = s.base]

Reset == s' = [s EXCEPT !.phase = "idle", !.pin = 0]
Second == /\ s.phase = "checked"
          /\ IF Eligible /\ s.pin = s.head /\ s.checkedBase = s.base
                THEN s' = [s EXCEPT !.phase = "ready"]
                ELSE Reset

\* GitHub receives the expected SHA. No label precondition goes on the wire.
Submit == /\ s.phase = "ready"
          /\ IF s.pin = s.head THEN s' = [s EXCEPT !.done = "merged"] ELSE Reset

Merge == Hold \/ ClearCI \/ First \/ Second \/ Submit
=============================================================================
