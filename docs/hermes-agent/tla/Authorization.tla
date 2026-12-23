-------------------------- MODULE Authorization --------------------------
EXTENDS Workflow

\* Proposed Renovate protocol. Each grant belongs to this PR and one snapshot.
VARIABLES evidence, grants, selected
vars == <<s, evidence, grants, selected>>
Basis == <<s.head, s.base, evidence>>
Start == /\ Init /\ s.kind # "issue"
         /\ evidence = 1 /\ grants = {} /\ selected = <<>>

\* A release notes edit reopens assessment without changing the commit.
EditNotes == /\ evidence = 1 /\ s.final
             /\ evidence' = 2
             /\ s' = [s EXCEPT !.review = "none", !.final = FALSE, !.active = 0]
             /\ UNCHANGED <<grants, selected>>

CanGrant == s.kind = "renovate" /\ s.final /\ s.review = "clean"
Grant == /\ CanGrant /\ Basis \notin grants
         /\ grants' = grants \cup {Basis}
         /\ UNCHANGED <<s, evidence, selected>>

\* The merger consults the durable grant, never the label or reaction.
Allowed == s.kind = "renovate" /\ s.ci = "success" /\ Basis \in grants
SelectGrant == /\ s.phase = "idle" /\ Allowed
               /\ selected' = Basis
               /\ s' = [s EXCEPT !.phase = "checked", !.pin = s.head,
                                 !.checkedBase = s.base]
Confirm == /\ s.phase = "checked"
           /\ IF Allowed /\ selected = Basis
                 THEN s' = [s EXCEPT !.phase = "ready"] ELSE Reset
Dispatch == /\ (SelectGrant \/ ((Confirm \/ Submit) /\ UNCHANGED selected))
            /\ UNCHANGED <<evidence, grants>>

Assess == Review /\ UNCHANGED <<evidence, grants, selected>>
Step == IF Open THEN
           \/ Assess \/ Grant \/ EditNotes \/ Dispatch
           \/ /\ Push \/ ChangeBase \/ CI \/ Rerun \/ Human \/ Crash
              /\ UNCHANGED <<evidence, grants, selected>>
        ELSE UNCHANGED vars

Proposed == /\ Start /\ [][Step]_vars
            /\ WF_vars(Open /\ Assess) /\ WF_vars(Open /\ Grant)
            /\ WF_vars(Open /\ Dispatch)
            /\ WF_vars(Open /\ CI /\ UNCHANGED <<evidence, grants, selected>>)

\* Each reviewer grant records the release evidence available at issuance.
EvidenceAtGrant ==
    /\ grants \subseteq grants'
    /\ (grants' # grants =>
          CanGrant /\ grants' = grants \cup {<<s.head, s.base, evidence>>})

\* The merger authorizes submission at Confirm. Check independently of Allowed.
\* Later CI reruns and external edits are outside this snapshot guarantee.
FinalVerification == (s.phase # "ready" /\ s'.phase = "ready") =>
    /\ s.phase = "checked" /\ s.kind = "renovate"
    /\ s.ci = "success" /\ s.pin = s.head
    /\ selected \in grants /\ selected = <<s.head, s.base, evidence>>
AuthorizationProtocol == [][EvidenceAtGrant /\ FinalVerification]_vars
AuthorizedMerge == s.done = "merged" =>
    /\ s.kind = "renovate" /\ selected \in grants
    /\ selected[1] = s.head /\ selected[2] = s.checkedBase
    /\ s.phase = "ready" /\ s.pin = s.head
AuthorizationProgress ==
    /\ (Open /\ CanGrant ~> ~Open \/ ~CanGrant \/ Basis \in grants)
    /\ (Open /\ Allowed ~> ~Open \/ ~Allowed)
    /\ (Open /\ ~s.final ~> ~Open \/ s.final)

\* Separate witnesses for informational labels and late changes to evidence.
NoLabeledSelection == ~(s.phase = "checked" /\ s.owner = "human" /\ selected = Basis)
NoReassessment == ~(evidence = 2 /\ s.final /\ s.review = "hold" /\
                    <<s.head, s.base, 1>> \in grants /\ Basis \notin grants)
CurrentEvidence == s.done = "merged" => selected[3] = evidence
=============================================================================
