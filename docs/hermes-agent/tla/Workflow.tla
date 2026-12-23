----------------------------- MODULE Workflow -----------------------------
EXTENDS Developer, Reviewer, Merger

Open == s.done = "open"
Next == IF Open THEN Develop \/ Review \/ Merge \/ CI \/ Rerun \/ Human \/ Push \/ ChangeBase \/ Crash
                ELSE UNCHANGED s

Spec == /\ Init /\ [][Next]_s
        /\ WF_s(Open /\ Develop)
        /\ WF_s(Open /\ Review)
        /\ WF_s(Open /\ Merge)
        /\ WF_s(Open /\ CI)

SingleWork == /\ Cardinality(s.claims) <= 1 /\ s.opened <= 1
              /\ \A h \in Heads : s.posts[h] <= 1

Handoff == s.done = "assigned" =>
    s.kind = "issue" /\ s.opened = 1 /\ Clean /\ s.owner # "none"

PinnedMerge == s.done = "merged" =>
    /\ s.kind = "renovate" /\ s.pin = s.head /\ s.phase = "ready"
    /\ s.posts[s.head] = 1 /\ s.checkedBase \in {1, 2}
    /\ (s.checkedBase = s.base => s.final /\ s.review = "clean")

\* Check the transition into readiness separately from the later API write.
Checked == (s.phase # "ready" /\ s'.phase = "ready") =>
    s.phase = "checked" /\ Eligible /\ s.pin = s.head /\ s.checkedBase = s.base
Ownership == (s.owner # "none" /\ s'.owner = "none" /\ (Develop \/ Review \/ Merge)) =>
    \/ (s.owner = "merger" /\ s.holdHead = s.head /\ Clean /\ ClearCI)
    \/ (s.owner = "reviewer" /\ s.kind # "issue" /\ s.review = "clean" /\ Finalize)
CurrentPost == \A h \in Heads : s'.posts[h] > s.posts[h] => h = s.head
Protocol == [][Checked /\ Ownership /\ CurrentPost]_s

Progress == /\ (s.head = 0 ~> s.head > 0)
            /\ (Open /\ s.head > 0 ~> s.final \/ ~Open)
            /\ (Open /\ s.ci = "pending" ~> s.ci # "pending" \/ ~Open)
            /\ (Open /\ Eligible ~> ~Open \/ ~Eligible)
            /\ (Open /\ s.kind = "renovate" /\ Clean /\ s.owner = "merger"
                /\ s.holdHead = s.head ~> ~Open \/ ~Clean \/ s.owner # "merger")
            /\ (Open /\ s.kind = "issue" /\ Clean /\ s.owner # "none"
                ~> ~Open \/ ~Clean \/ s.owner = "none")
            /\ (Open /\ s.kind = "issue" /\ s.final /\ s.review = "findings"
                /\ s.head = 1 ~> s.head = 2 \/ s.owner # "none")

\* Reachability probes prevent vacuous success if a handoff becomes unreachable.
NoRepairHandoff == ~(s.done = "assigned" /\ s.repaired /\ s.crashed)
NoRecoveredMerge == ~(s.done = "merged" /\ s.recovered /\ s.crashed /\ Eligible)

\* Stronger conjectures checked separately to demonstrate the last-write races.
CurrentBasis == s.done = "merged" => s.checkedBase = s.base
NoLateVeto == s.done = "merged" => s.owner # "human"
GreenAtMerge == s.done = "merged" => s.ci = "success"
=============================================================================
