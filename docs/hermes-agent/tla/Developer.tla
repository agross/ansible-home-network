---------------------------- MODULE Developer ----------------------------
EXTENDS GitHub

Claim == /\ s.kind = "issue"
         /\ s.claims = {}
         /\ \E worker \in Workers : s' = [s EXCEPT !.claims = @ \cup {worker}]

OpenPR == /\ s.claims # {}
          /\ s.head = 0
          /\ s' = NewPR([s EXCEPT !.opened = @ + 1], 1)

Repair == /\ s.kind = "issue"
          /\ s.final /\ s.review = "findings"
          /\ s.head = 1
          /\ s.owner = "none"
          /\ s' = NewPR([s EXCEPT !.repaired = TRUE], 2)

AssignAuthor == /\ s.kind = "issue"
                /\ s.final /\ s.review = "clean"
                /\ s.ci = "success" /\ s.owner # "none"
                /\ s' = [s EXCEPT !.done = "assigned"]

Develop == Claim \/ OpenPR \/ Repair \/ AssignAuthor
=============================================================================
