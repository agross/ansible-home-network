------------------------------ MODULE GitHub ------------------------------
EXTENDS Naturals, FiniteSets
VARIABLE s

Heads == 1..2
Workers == {"A", "B"}
Kinds == {"issue", "renovate", "untrusted"}

NewPR(r, h) ==
    [r EXCEPT !.head = h, !.ci = "pending", !.review = "none",
              !.final = FALSE, !.events = @ \cup {h}]

Init ==
    \E k \in Kinds :
        LET initial == [kind |-> k, claims |-> {}, opened |-> 0,
                        head |-> 0, base |-> 1, checkedBase |-> 0, ci |-> "absent", review |-> "none",
                        events |-> {}, active |-> 0, final |-> FALSE,
                        receipts |-> {}, posts |-> [h \in Heads |-> 0], owner |-> "none",
                        holdHead |-> 0, phase |-> "idle", pin |-> 0,
                        repaired |-> FALSE, recovered |-> FALSE,
                        crashed |-> FALSE, done |-> "open"]
        IN s = IF k = "issue" THEN initial ELSE NewPR(initial, 1)

\* A push can race review publication or either merger evaluation.
Push == /\ s.head = 1
        /\ s' = NewPR(s, 2)

\* One same-head comparison change. Reassess the existing review in place.
ChangeBase == /\ s.head > 0 /\ s.base = 1
              /\ s' = [s EXCEPT !.base = 2, !.active = 0,
                                !.review = "none", !.final = FALSE]

CI == /\ s.head > 0
      /\ s.ci = "pending"
      /\ \E result \in {"success", "failed"} : s' = [s EXCEPT !.ci = result]

Rerun == /\ s.ci \in {"failed", "success"}
         /\ s' = [s EXCEPT !.ci = "pending"]

Human == /\ s.head > 0
         /\ s' = [s EXCEPT !.owner = IF @ = "none" THEN "human" ELSE "none",
                           !.holdHead = 0]

\* One process loss. Durable claims, receipts and pending deliveries survive.
Crash == /\ ~s.crashed
         /\ s' = [s EXCEPT !.crashed = TRUE, !.active = 0,
                           !.phase = "idle", !.pin = 0]
=============================================================================
