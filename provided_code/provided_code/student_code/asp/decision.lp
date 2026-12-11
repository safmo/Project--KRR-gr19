% =============================================================================
% Task 6: knowledge-based production-job assignment (Clingo).
%
% Input facts are exported from the OWL-expanded knowledge graph by
% provided/kg_to_asp.py:
%   machine(M)  machine_state(M,S)  capable(M,O)  operation(O)
%   job(J)  job_state(J,S)  route_step(J,I,O)  completed_operation(J,O)
%   next_operation(J,O)  assigned(J,M)
% capable/2 and machine/1 are OWL-inferred: they are never asserted on M1-M6.
%
% Output: assign(Job,Machine), turned into simulator actions by asp_reasoner.py.
% =============================================================================

% -----------------------------------------------------------------------------
% Derive available machines.
% A machine is available if the twin reports it Idle and no job is currently
% assigned to it. A machine that is Processing, Unavailable, or whose state is
% unknown is not available (missing knowledge never makes a machine usable).
% -----------------------------------------------------------------------------
busy(M)      :- assigned(_,M).
available(M) :- machine(M), machine_state(M,idle), not busy(M).

% -----------------------------------------------------------------------------
% Derive ready production jobs.
% Operations are processed in route order. Step I of a job is done when its
% operation has been completed; the required operation is the first open step,
% i.e. the one whose preceding operations have all been completed.
% -----------------------------------------------------------------------------
step_done(J,I)    :- route_step(J,I,O), completed_operation(J,O).
step_open(J,I)    :- route_step(J,I,_), not step_done(J,I).
earlier_open(J,I) :- step_open(J,I), step_open(J,K), K < I.
requires(J,O)     :- step_open(J,I), not earlier_open(J,I), route_step(J,I,O).

% A job is ready if it is Waiting, is not currently on a machine, and still has
% a required operation. Completed or Processing jobs are never ready, and a job
% without a known state is not ready either.
ready_job(J) :- job(J), job_state(J,waiting), requires(J,_), not assigned(J,_).

% Diagnostic cross-check: the route-derived requirement should agree with the
% nextOperation stored in the knowledge graph. Shown only if they disagree.
inconsistent_progress(J) :- requires(J,O), next_operation(J,O2), O != O2.

% -----------------------------------------------------------------------------
% Derive suitable job-machine pairs using capable/2.
% A pair is suitable if the job is ready, the machine is available, and the
% machine can (by OWL inference) perform the job's required operation.
% -----------------------------------------------------------------------------
suitable(J,M) :- ready_job(J), requires(J,O), capable(M,O), available(M).

% -----------------------------------------------------------------------------
% Choice rule (guess): each ready job may be assigned to any machine, or to
% none. The integrity constraints below (check) remove the invalid guesses.
% -----------------------------------------------------------------------------
{ assign(J,M) : machine(M) } :- ready_job(J).

% -----------------------------------------------------------------------------
% Integrity constraints (operational constraints from the assignment).
% -----------------------------------------------------------------------------
% (C1) A job cannot be assigned to more than one machine at a time.
:- assign(J,M1), assign(J,M2), M1 != M2.

% (C2) A machine cannot process more than one job at a time.
:- assign(J1,M), assign(J2,M), J1 != J2.

% (C3) A job can only be assigned to a machine capable of its required operation.
:- assign(J,M), requires(J,O), not capable(M,O).

% (C4) Unavailable machines (not Idle, or already busy) cannot get new jobs.
:- assign(J,M), not available(M).

% Together, C3 and C4 mean that every selected pair is suitable/2.

% -----------------------------------------------------------------------------
% Optimization.
% Priority 2 (most important): make progress, i.e. assign as many ready jobs
%   as possible. Without this, the empty assignment would also be an answer set.
% Priority 1: among equally many assignments, prefer specialised machines
%   (fewer capabilities), keeping flexible machines such as the
%   MultiPurposeMachine free for jobs that only they can serve.
% -----------------------------------------------------------------------------
capability_count(M,N) :- machine(M), N = #count { O : capable(M,O) }.

#maximize { 1@2,J,M : assign(J,M) }.
#minimize { N@1,J,M : assign(J,M), capability_count(M,N) }.

#show available/1.
#show ready_job/1.
#show suitable/2.
#show assign/2.
#show inconsistent_progress/1.
