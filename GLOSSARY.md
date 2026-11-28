# Job Application Tracker

A personal, single-user tracker for a job search: the opportunities pursued, where each one stands, and the material needed to prepare for interviews.

## Language

### Pipeline

**Application**:
One job opportunity being pursued at one Organization, from first being saved through to its outcome.
_Avoid_: Job, vacancy, opportunity, posting

**Organization**:
A company, recruiting firm, or job portal that an Application is with. Always an organization, never a single person: an individual recruiter is a Contact.
_Avoid_: Company (when the kind is not known), employer, recruiter (for a person)

**Contact**:
A person the candidate deals with in a job search, such as a recruiter, a hiring manager, an interviewer, or an employee who referred them. A Contact usually works at an Organization but need not (an independent recruiter). That Organization is where they work now: when they move, it changes for every Application they took part in. A Contact takes part in Applications through Involvements, and can exist before taking part in any.
_Avoid_: Person, lead, connection, networking contact

**Involvement**:
How a Contact takes part in one Application: as its recruiter, its hiring manager, an interviewer, a Referral, an Outreach, or otherwise. A Contact can have several Involvements on the same Application (a Referral who later interviews). It describes their part in that Application, not their job, which is the Contact's title. The Contact's Organization need not be the Application's: a recruiter at a recruiting firm, or a friend at another company, can be involved in an Application with Acme.
_Avoid_: Role (that is the Application's job title), relationship, link

**Referral**:
An Involvement in which the Contact recommended the candidate for the Application's role.
_Avoid_: Recommendation, reference

**Outreach**:
An Involvement in which the candidate approached the Contact about the Application's role. It says nothing about whether they answered; if they went on to refer the candidate, that is a Referral as well.
_Avoid_: Cold message, networking

**Application Event**:
A dated entry in an Application's timeline (applied, screening, interview, follow-up, rejection, note, …).
_Avoid_: Activity, log entry, history item

**Pipeline Status**:
The stage an Application is currently in. It is derived from the most recent status-bearing Application Event unless a Status Override is in effect.
_Avoid_: State, stage

**Status Override**:
A Pipeline Status set by hand that events no longer replace until the override is cleared.

**Archived**:
An Application set aside from the active pipeline. It keeps the Pipeline Status and Next Action it had, is left out of status counts and Due Soon, and can be restored. Analytics still counts it: Archiving tidies the active pipeline, it does not erase history. Being Archived is not a Pipeline Status: an Application can be Archived while still in `interview`, and a `rejected` one need not be Archived.
_Avoid_: Closed, deleted, inactive

**Active**:
An Application or Organization that is not Archived. It says nothing about the Pipeline Status: a `rejected` Application is still Active until it is Archived. An Archived Organization has no Active Applications, so an Application cannot be restored while its Organization is Archived.
_Avoid_: Open, in progress, current

**Bulk Action**:
One action applied to several selected Applications at once: a status change, archiving, or restoring. It applies to all of them or to none.
_Avoid_: Batch update, mass edit

**Follow-up**:
An Application Event recording that the candidate chased the Organization for an update. It is something already done, and it leaves the Pipeline Status unchanged.
_Avoid_: Using it for something still to be done (that is a Next Action)

**Application Notes**:
General remarks about an Application that are not interview preparation, such as referrals, salary hints and logistics.
_Avoid_: Notes (unqualified), comments

### Next Actions

**Next Action**:
The one thing to do next on an Application, and the date it should be done by. An Application has at most one, and it always has both a date and a description: something to do with no date belongs in Application Notes. It is an intention, not an Application Event: it does not appear in the timeline. Acting on it is recorded by logging an Application Event, which is when the Next Action is cleared or replaced by the next one.
_Avoid_: Reminder, to-do, task, follow-up date

**Overdue**:
A Next Action whose date is before today.

**Due Soon**:
An Active Application whose Next Action is Overdue, due today, or due within the next 7 days. The Pipeline Status plays no part: a `rejected` Application with an Overdue Next Action is Due Soon until its Next Action is cleared or it is Archived.
_Avoid_: Upcoming, pending

### Analytics

**Furthest Stage**:
The furthest pipeline stage an Application ever reached (applied, screening, interview, technical interview, final interview, or offer), taken from its status-bearing Application Events, its current Pipeline Status, and its applied date (an Application with an applied date reached at least applied). An Application `rejected` after a final interview has a Furthest Stage of final interview. It is never set by hand: logging the missing Application Events corrects it.
_Avoid_: Highest status, progress

**Channel**:
Where the candidate applied for an Application, from a fixed list: LinkedIn, company website, job portal, recruiting firm, or other. It is what analytics groups by; the free-text vacancy source keeps the detail. Being referred is not a Channel: it is a Referral Involvement, and an Application applied for on LinkedIn can also have one.
_Avoid_: Source (that is the free-text vacancy source), origin

**Response Rate**, **Interview Rate**, **Offer Rate**:
Of the Applications whose Furthest Stage is at least applied, the share whose Furthest Stage is at least screening, at least interview, or offer. An Application still in `saved` was never sent, so it counts towards none of them.
_Avoid_: Success rate, conversion (unqualified)

### Interview preparation

**Job Description**:
The posting text as it was captured for an Application, kept because the original posting often disappears. Each Application has at most one. It holds only the posting itself, not Application metadata such as status or URL.
_Avoid_: JD file, posting, vacancy text

**Interview Notes**:
The candidate's own preparation material for an Application, such as questions to ask, talking points and interviewer names. It is kept apart from the Job Description and from Application Notes.
_Avoid_: Prep notes, notes (unqualified)
