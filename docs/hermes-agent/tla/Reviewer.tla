----------------------------- MODULE Reviewer -----------------------------
EXTENDS GitHub

\* Deliveries may repeat in any order. Ignore stale and completed rounds.
Deliver(h) ==
    /\ h \in s.events
    /\ IF h = s.head /\ ~s.final /\ s.active = 0
          THEN s' = [s EXCEPT !.active = h]
          ELSE UNCHANGED s

AbortStale == /\ s.active # 0 /\ s.active # s.head
              /\ s' = [s EXCEPT !.active = 0]

Publish ==
    /\ s.active = s.head /\ s.active # 0
    /\ s.review = "none"
    /\ \E result \in IF s.kind = "issue" THEN {"clean", "findings"}
                    ELSE {"clean", "findings", "hold"} :
          s' = [s EXCEPT !.review = result, !.receipts = @ \cup {s.active},
                         !.posts[s.active] = IF s.active \in s.receipts THEN @ ELSE @ + 1]

\* A redelivery after a lost response resumes from the existing receipt.
Finalize ==
    /\ s.active # 0 /\ s.active = s.head /\ s.review # "none"
    /\ LET hold == IF s.kind = "issue" THEN s.review = "clean"
                   ELSE s.review # "clean"
           owner == IF hold /\ s.owner = "none" THEN "reviewer"
                    ELSE IF s.kind # "issue" /\ ~hold /\ s.owner = "reviewer"
                         THEN "none" ELSE s.owner
       IN s' = [s EXCEPT !.final = TRUE, !.active = 0, !.owner = owner]

Review == (\E h \in Heads : Deliver(h)) \/ AbortStale \/ Publish \/ Finalize
=============================================================================
