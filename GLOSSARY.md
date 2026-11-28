# Job Application Tracker

A personal, single-user tracker for a job search: the opportunities pursued, where each one stands, and the material needed to prepare for interviews.

## Language

### Pipeline

**Application**:
One job opportunity being pursued at one Organization, from first being saved through to its outcome.
_Avoid_: Job, vacancy, opportunity, posting

**Organization**:
A company, recruiter, recruiting firm, or job portal that an Application is with.
_Avoid_: Company (when the kind is not known), employer

**Application Event**:
A dated entry in an Application's timeline (applied, screening, interview, follow-up, rejection, note, …).
_Avoid_: Activity, log entry, history item

**Pipeline Status**:
The stage an Application is currently in. It is derived from the most recent status-bearing Application Event unless a Status Override is in effect.
_Avoid_: State, stage

**Status Override**:
A Pipeline Status set by hand that events no longer replace until the override is cleared.

**Archived**:
An Application set aside from the active pipeline. It keeps the Pipeline Status it had, is left out of status counts and due-soon reminders, and can be restored. Being Archived is not a Pipeline Status: an Application can be Archived while still in `interview`, and a `rejected` one need not be Archived.
_Avoid_: Closed, deleted, inactive

**Active**:
An Application or Organization that is not Archived. It says nothing about the Pipeline Status: a `rejected` Application is still Active until it is Archived. An Archived Organization has no Active Applications, so an Application cannot be restored while its Organization is Archived.
_Avoid_: Open, in progress, current

**Bulk Action**:
One action applied to several selected Applications at once: a status change, archiving, or restoring. It applies to all of them or to none.
_Avoid_: Batch update, mass edit

**Application Notes**:
General remarks about an Application that are not interview preparation, such as referrals, salary hints and logistics.
_Avoid_: Notes (unqualified), comments

### Interview preparation

**Job Description**:
The posting text as it was captured for an Application, kept because the original posting often disappears. Each Application has at most one. It holds only the posting itself, not Application metadata such as status or URL.
_Avoid_: JD file, posting, vacancy text

**Interview Notes**:
The candidate's own preparation material for an Application, such as questions to ask, talking points and interviewer names. It is kept apart from the Job Description and from Application Notes.
_Avoid_: Prep notes, notes (unqualified)
